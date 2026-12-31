"""Cài đặt cổng ``LlmClient`` bằng OpenAI (HTA-62; DEC-02; SDS 5.1).

Truy vết: HTA-62 → REQ-CHAT-02, REQ-INT-01, REQ-FUNC-01, NFR-04, NFR-14 → SDS 5.1, 9.1 → T-CHAT-02.

Tầng adapters (DEC-14): nơi duy nhất import SDK ``openai`` (import tại chỗ, khi có lời gọi thật,
nên test thuần Python và CI không cần cài gói). ``llm_factory.py`` khai lớp này vào ``_PROVIDERS``;
tệp này không import ngược ``llm_factory`` để tránh vòng import.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Iterable

from ..ports.llm import (
    CLASSIFY_PROMPT,
    LlmAuthError,
    LlmBadResponse,
    LlmClient,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)

# Mô hình theo DEC-02. Đổi bằng biến môi trường mà không sửa mã, ví dụ khi OpenAI ngừng một mô hình.
OPENAI_MODEL_ENV = {
    "generate": ("OPENAI_MODEL_GENERATE", "gpt-6.2-sol"),   # trả lời và gọi công cụ
    "classify": ("OPENAI_MODEL_CLASSIFY", "gpt-6-luna"),    # phân loại ý định
    "embed": ("OPENAI_MODEL_EMBED", "text-embedding-3-small"),
}
# Trần token đầu ra. Với mô hình suy luận, phần suy luận cũng tính vào trần này, nên để rộng
# hơn độ dài câu trả lời thật; đặt sát quá thì mô hình hết lượt trước khi viết xong JSON.
# 2048 cho phân loại dù chỉ cần vài chục token: mô hình suy luận tính cả token suy luận vào hạn mức
# này; Đô đo DeepSeek bật suy luận dùng tới 109 token (PR #36). thu_openai_that.py in số thật để chốt.
OPENAI_MAX_OUTPUT_TOKENS = {"classify": 2048, "generate": 2048}


class OpenAIClient(LlmClient):
    """Gọi OpenAI theo SDS 5.1: Responses API, công cụ khai báo ``strict=True``,
    ``parallel_tool_calls=False``; embedding qua Embeddings API. SDK ``openai`` ghim 3.66.0 (Dockerfile).

    - SDK chỉ được import khi có lời gọi thật, nên test thuần Python và CI không cần cài gói này.
    - ``max_retries=0`` cho SDK: lớp cha đã thử lại đúng 1 lần khi quá thời gian chờ (SDS 5.1, NFR-04).
      Để mặc định, SDK tự thử lại thêm 2 lần, mỗi lần chờ tới ``TIMEOUT`` giây.
    - ``store=False``: không để OpenAI lưu nội dung hội thoại nhân sự phía họ. Hệ thống không dùng
      ``previous_response_id``, lịch sử đã nằm trong Odoo (SDS 4.3), nên tắt không mất gì.
    - Lỗi của SDK được đổi sang ``LlmError`` có mã (SDS 9.1). Câu lỗi gốc KHÔNG được giữ lại vì
      lỗi sai khóa của OpenAI có kèm một phần khóa; chỉ giữ tên lỗi và mã HTTP.
    """

    def __init__(self, *, api_key: str, sdk_client: Any = None, models: dict | None = None,
                 timeout: float | None = None, max_output_tokens: int | None = None):
        if not api_key and sdk_client is None:
            raise LlmNotConfigured("Chưa cấu hình khóa API.")
        self._api_key = api_key
        self._sdk_client = sdk_client  # test truyền bản giả; chạy thật thì tạo lúc cần
        self._timeout = timeout or self.TIMEOUT
        self.models = {role: os.environ.get(env) or default for role, (env, default) in OPENAI_MODEL_ENV.items()}
        self.models.update(models or {})
        self.max_output_tokens = max_output_tokens or OPENAI_MAX_OUTPUT_TOKENS["generate"]  # HTA-78
        # Số token của lần phân loại gần nhất, để tools/thu_openai_that.py in ra khi chốt hạn mức.
        self.last_classify_usage: tuple[int, int] | None = None

    # --- ba phương thức của LlmClient ------------------------------------------

    def _classify(self, text: str, labels: tuple[str, ...]) -> str:
        response = self._call(lambda sdk: sdk.responses.create(
            model=self.models["classify"],
            instructions=CLASSIFY_PROMPT,
            input=text,
            # Không dùng json_object: chế độ đó đòi chữ "JSON" trong input, mà chữ này chỉ nằm ở
            # instructions, nên có thể lỗi 400 ở mọi câu hỏi (góp ý của Đô, PR #36).
            text={"format": classify_format(labels)},
            max_output_tokens=OPENAI_MAX_OUTPUT_TOKENS["classify"],
            store=False,
        ))
        usage = getattr(response, "usage", None)
        self.last_classify_usage = (getattr(usage, "input_tokens", 0) or 0, getattr(usage, "output_tokens", 0) or 0)
        # Bị cắt giữa chừng thì JSON dở dang ({"intent":"data_ac) sẽ thành out_of_scope và từ chối nhầm
        # câu hỏi đúng (Đô thử ở PR #36), nên kiểm trạng thái chứ không chỉ kiểm rỗng.
        ensure_complete(response, "Phân loại")
        raw = response_text(response)
        if not raw.strip():
            raise LlmBadResponse("Phân loại trả kết quả rỗng.")
        return raw

    def _generate(self, system: str, messages: list[dict], tools: list[dict] | None) -> dict:
        request: dict[str, Any] = {
            "model": self.models["generate"],
            "instructions": system,
            "input": [item for message in messages for item in to_openai_input(message)],
            "max_output_tokens": self.max_output_tokens,
            "store": False,
        }
        if tools:
            request["tools"] = [to_openai_tool(t) for t in tools]
            # ToolLoop chạy từng công cụ một, tuần tự (SDS 5.4.3).
            request["parallel_tool_calls"] = False
        response = self._call(lambda sdk: sdk.responses.create(**request))
        # Câu trả lời hay tham số công cụ bị cắt thì không được dùng như bản hoàn chỉnh.
        ensure_complete(response, "Sinh câu trả lời")
        calls = [item for item in (getattr(response, "output", None) or [])
                 if getattr(item, "type", None) == "function_call"]
        tool_call = None
        if calls:
            tool_call = {"name": calls[0].name, "arguments": calls[0].arguments, "call_id": calls[0].call_id}
        usage = getattr(response, "usage", None)
        return {
            "text": response_text(response),
            "tool_call": tool_call,
            "token_in": getattr(usage, "input_tokens", 0) or 0,
            "token_out": getattr(usage, "output_tokens", 0) or 0,
        }

    def _embed(self, texts: list[str]) -> list[list[float]]:
        response = self._call(lambda sdk: sdk.embeddings.create(model=self.models["embed"], input=texts))
        return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]

    # --- gọi SDK ---------------------------------------------------------------

    def _sdk(self) -> Any:
        if self._sdk_client is None:
            try:
                import openai
            except ImportError as exc:
                raise LlmNotConfigured("Chưa cài thư viện openai (Dockerfile ghim openai 3.66.0).") from exc
            self._sdk_client = openai.OpenAI(api_key=self._api_key, timeout=self._timeout, max_retries=0)
        return self._sdk_client

    def _call(self, request: Callable[[Any], Any]) -> Any:
        sdk = self._sdk()
        try:
            return request(sdk)
        except Exception as exc:
            error = translate_openai_error(exc)
            if error is None:
                raise
            raise error from None  # from None: không mang theo câu lỗi gốc có thể chứa khóa


def translate_openai_error(exc: BaseException, vendor: str = "OpenAI") -> LlmError | None:
    """Đổi lỗi của SDK openai sang ``LlmError``; None nếu không phải lỗi của SDK.

    ``vendor`` chỉ để ghi log: ``deepseek_llm.py`` dùng chung SDK này (DEC-15).

    So theo tên lớp trong cây kế thừa thay vì ``isinstance`` để không phải import SDK
    (CI test thuần Python không cài openai). Thứ tự quan trọng: ``APITimeoutError`` là
    lớp con của ``APIConnectionError``."""
    names = [cls.__name__ for cls in type(exc).__mro__ if cls.__module__.split(".")[0] == "openai"]
    if not names:
        return None
    status = getattr(exc, "status_code", None)
    where = f"{names[0]}" + (f" (HTTP {status})" if status else "")
    if "APITimeoutError" in names:
        return LlmTimeout(f"{vendor} quá thời gian chờ: {where}.")
    # 402 là hết số dư (DeepSeek): thử lại vô ích như khóa sai, nên dùng chung câu dự phòng (SDS 9.1).
    if "AuthenticationError" in names or "PermissionDeniedError" in names or status == 402:
        return LlmAuthError(f"{vendor} từ chối khóa API hoặc hết số dư: {where}.")
    if "RateLimitError" in names:
        return LlmRateLimited(f"{vendor} giới hạn tần suất: {where}.")
    return LlmError(f"Lỗi khi gọi {vendor}: {where}.")


def to_openai_input(message: dict) -> list[dict]:
    """Đổi một tin nhắn trung lập (của ``ToolLoop``) sang các phần tử ``input`` của Responses API.

    Lời gọi công cụ và kết quả công cụ là phần tử riêng (``function_call``, ``function_call_output``)
    nối với nhau bằng ``call_id``, không nằm trong tin nhắn assistant như Chat Completions."""
    role, content = message["role"], message["content"]
    if role == "tool":
        return [{"type": "function_call_output", "call_id": str(message.get("call_id") or ""), "output": content}]
    if role == "assistant" and message.get("tool_call"):
        call = message["tool_call"]
        items = [{"role": "assistant", "content": content}] if content else []
        items.append({
            "type": "function_call",
            "call_id": str(call.get("call_id") or ""),
            "name": call["name"],
            # OpenAI nhận arguments là chuỗi JSON.
            "arguments": json.dumps(call.get("arguments") or {}, ensure_ascii=False),
        })
        return items
    return [{"role": role, "content": content}]


def to_openai_tool(declaration: dict) -> dict:
    """``ToolRegistry.declarations()`` trả dạng trung lập ``{name, description, parameters}``.

    ``strict=True`` buộc mọi tham số nằm trong ``required`` và ``additionalProperties: false``.
    Tham số tùy chọn được khai thành "kiểu đó hoặc null"; ``ToolRegistry.prepare`` bỏ các
    tham số không bắt buộc mà mô hình điền null, nên công cụ nhận đúng như khi không truyền."""
    params = declaration.get("parameters") or {"type": "object", "properties": {}}
    properties = params.get("properties", {})
    required = set(params.get("required", []))
    strict_properties = {}
    for key, prop in properties.items():
        prop = dict(prop)
        if key not in required:
            prop["type"] = [prop["type"], "null"]
            if "enum" in prop:
                prop["enum"] = [*prop["enum"], None]
        strict_properties[key] = prop
    return {
        "type": "function",
        "name": declaration["name"],
        "description": declaration.get("description", ""),
        "parameters": {"type": "object", "properties": strict_properties,
                       "required": list(properties), "additionalProperties": False},
        "strict": True,
    }


def classify_format(labels: Iterable[str]) -> dict:
    """Định dạng Structured Outputs cho bước phân loại: đúng ba khóa của CLASSIFY_PROMPT.

    Chế độ strict đòi mọi thuộc tính nằm trong ``required`` và ``additionalProperties: false``.
    Không đặt ``minimum``/``maximum`` cho confidence; ``coerce_intent`` đã kẹp về 0–1.
    """
    return {
        "type": "json_schema",
        "name": "intent_classification",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "intent": {"type": "string", "enum": list(labels)},
                "confidence": {"type": "number"},
                "question": {"type": "string"},
            },
            "required": ["intent", "confidence", "question"],
            "additionalProperties": False,
        },
    }


def ensure_complete(response: Any, step: str) -> None:
    """Ném ``LlmBadResponse`` khi Responses API báo ``status == "incomplete"``.

    Lý do (``incomplete_details.reason``, ví dụ ``max_output_tokens``) đưa vào câu lỗi để ghi log;
    câu này không tới người dùng (``services/application/fallback.py`` chọn câu tiếng Việt riêng).
    """
    if getattr(response, "status", None) != "incomplete":
        return
    details = getattr(response, "incomplete_details", None)
    reason = getattr(details, "reason", None) or "không rõ lý do"
    raise LlmBadResponse(f"{step} bị cắt giữa chừng ({reason}).")


def response_text(response: Any) -> str:
    """Ghép chữ trong các phần tử ``message`` của kết quả. Mô hình từ chối thì lấy câu từ chối."""
    texts = []
    for item in getattr(response, "output", None) or []:
        if getattr(item, "type", None) != "message":
            continue
        for part in getattr(item, "content", None) or []:
            kind = getattr(part, "type", None)
            if kind == "output_text" and part.text:
                texts.append(part.text)
            elif kind == "refusal" and part.refusal:
                texts.append(part.refusal)
    return "".join(texts)
