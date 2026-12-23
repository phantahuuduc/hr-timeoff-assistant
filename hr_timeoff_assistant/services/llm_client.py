"""HTA-9: lớp trừu tượng gọi mô hình ngôn ngữ (SDS mục 5.1).

Toàn module chỉ nói chuyện với mô hình qua ``LlmClient``. Đổi nhà cung cấp là
viết thêm một lớp con rồi ``register_provider()``; phần còn lại không đổi.

Phần trong tệp này KHÔNG phụ thuộc nhà cung cấp:
- giao diện ``LlmClient`` (classify, generate, embed) và định dạng kết quả;
- các lỗi có mã (dùng cho câu dự phòng, SDS mục 9.1 và phụ lục mã lỗi);
- quy tắc thử lại: chỉ thử lại 1 lần khi quá thời gian chờ (MAX_RETRY = 1);
- ``FakeLlmClient`` cho toàn bộ bộ kiểm thử (NFR-16: không cần internet, không tốn token).

Cài đặt cho nhà cung cấp thật nằm cuối tệp: ``OpenAIClient`` (HTA-62, DEC-02).
SDK của nhà cung cấp chỉ được import trong lớp cài đặt đó, và chỉ khi gọi thật,
không import ở nơi khác (AGENTS.md mục 3).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from abc import ABC, abstractmethod
from typing import Any, Callable, Iterable

INTENT_LABELS = ("policy_query", "data_action", "out_of_scope")
FALLBACK_INTENT = "out_of_scope"
MESSAGE_ROLES = ("user", "assistant", "tool")


# ------------------------------------------------------------------ lỗi


class LlmError(Exception):
    """Lỗi chung khi gọi nhà cung cấp. ``code`` khớp phụ lục mã lỗi của SDS."""

    code = "PROVIDER_ERROR"
    retryable = False


class LlmNotConfigured(LlmError):
    """Chưa cấu hình khóa API hoặc nhà cung cấp. Không gọi mạng."""

    code = "PROVIDER_NOT_CONFIGURED"


class LlmAuthError(LlmError):
    """Nhà cung cấp từ chối khóa (401/403). Không thử lại."""

    code = "PROVIDER_ERROR"


class LlmRateLimited(LlmError):
    """Nhà cung cấp trả 429. Không thử lại ngay; nơi gọi tạm dừng (SDS 9.1)."""

    code = "PROVIDER_RATE_LIMITED"


class LlmTimeout(LlmError):
    """Quá TIMEOUT giây (NFR-04). Được thử lại đúng 1 lần."""

    code = "PROVIDER_TIMEOUT"
    retryable = True


class LlmBadResponse(LlmError):
    """Nhà cung cấp trả dữ liệu không đọc được (ví dụ arguments không phải JSON)."""

    code = "PROVIDER_ERROR"


# ------------------------------------------------------------------ giao diện


class LlmClient(ABC):
    """Giao diện duy nhất để gọi mô hình. Lớp con cài ba phương thức ``_classify``,
    ``_generate``, ``_embed``; lớp cha lo kiểm tra đầu vào, thử lại và chuẩn hóa đầu ra."""

    TIMEOUT = 20  # giây, NFR-04
    MAX_RETRY = 1  # chỉ thử lại khi quá thời gian chờ

    # --- API công khai -------------------------------------------------

    def classify(self, text: str, labels: Iterable[str] = INTENT_LABELS) -> dict:
        """Trả ``{'intent': str, 'confidence': float}``. Nhãn lạ hoặc JSON hỏng
        thì trả ``out_of_scope`` (SDS 5.2: chọn phương án an toàn thay vì đoán)."""
        labels = tuple(labels)
        raw = self._with_retry(lambda: self._classify(text, labels))
        return coerce_intent(raw, labels)

    def generate(self, system: str, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """Trả ``{'text': str, 'tool_call': dict | None, 'token_in': int, 'token_out': int}``.

        ``tool_call`` (nếu có) là ``{'name': str, 'arguments': dict, 'call_id': str}``;
        ``arguments`` luôn là dict, đã parse từ chuỗi JSON nếu nhà cung cấp trả chuỗi.
        Tham số này vẫn là dữ liệu KHÔNG tin cậy: ToolRegistry phải kiểm JSON Schema."""
        check_messages(messages)
        raw = self._with_retry(lambda: self._generate(system, messages, tools or None))
        return normalize_generate_result(raw)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Trả một vector cho mỗi đoạn văn, cùng thứ tự đầu vào."""
        texts = list(texts)
        if not texts:
            return []
        vectors = self._with_retry(lambda: self._embed(texts))
        if len(vectors) != len(texts):
            raise LlmBadResponse(f"Nhận {len(vectors)} vector cho {len(texts)} đoạn văn.")
        return [list(map(float, v)) for v in vectors]

    # --- lớp con cài đặt ------------------------------------------------

    @abstractmethod
    def _classify(self, text: str, labels: tuple[str, ...]) -> str | dict:
        """Trả JSON thô (chuỗi hoặc dict) có ``intent`` và ``confidence``."""

    @abstractmethod
    def _generate(self, system: str, messages: list[dict], tools: list[dict] | None) -> dict:
        """Trả dict có ``text``, ``tool_call`` (arguments có thể là chuỗi JSON), ``token_in``, ``token_out``."""

    @abstractmethod
    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Trả danh sách vector."""

    # --- thử lại ----------------------------------------------------------

    def _with_retry(self, fn: Callable[[], Any]) -> Any:
        attempt = 0
        while True:
            try:
                return fn()
            except LlmError as exc:
                if not exc.retryable or attempt >= self.MAX_RETRY:
                    raise
                attempt += 1


# ------------------------------------------------------------------ tiện ích dùng chung


def coerce_intent(raw: str | dict | None, labels: Iterable[str] = INTENT_LABELS) -> dict:
    """Đọc kết quả phân loại một cách phòng thủ (REQ-INT-01)."""
    labels = tuple(labels)
    fallback = FALLBACK_INTENT if FALLBACK_INTENT in labels else (labels[-1] if labels else FALLBACK_INTENT)
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except ValueError:
            return {"intent": fallback, "confidence": 0.0}
    if not isinstance(data, dict) or data.get("intent") not in labels:
        return {"intent": fallback, "confidence": 0.0}
    try:
        conf = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    if math.isnan(conf):
        conf = 0.0
    return {"intent": data["intent"], "confidence": min(max(conf, 0.0), 1.0)}


def parse_tool_arguments(raw: str | dict | None) -> dict:
    """``arguments`` của OpenAI là chuỗi JSON, của Claude là object: đưa về dict."""
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise LlmBadResponse(f"Tham số công cụ không phải JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise LlmBadResponse("Tham số công cụ phải là object JSON.")
    return data


def normalize_generate_result(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise LlmBadResponse("Kết quả generate phải là dict.")
    call = raw.get("tool_call")
    tool_call = None
    if call:
        name = call.get("name")
        if not isinstance(name, str) or not name:
            raise LlmBadResponse("Lời gọi công cụ thiếu tên.")
        tool_call = {
            "name": name,
            "arguments": parse_tool_arguments(call.get("arguments")),
            "call_id": str(call.get("call_id") or ""),
        }
    return {
        "text": str(raw.get("text") or ""),
        "tool_call": tool_call,
        "token_in": int(raw.get("token_in") or 0),
        "token_out": int(raw.get("token_out") or 0),
    }


def check_messages(messages: list[dict]) -> None:
    """Lịch sử hội thoại gửi cho mô hình: mỗi phần tử có ``role`` hợp lệ và ``content`` là chuỗi."""
    if not isinstance(messages, list):
        raise ValueError("messages phải là list.")
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict) or msg.get("role") not in MESSAGE_ROLES:
            raise ValueError(f"messages[{i}] có role không hợp lệ.")
        if not isinstance(msg.get("content"), str):
            raise ValueError(f"messages[{i}].content phải là chuỗi.")


# ------------------------------------------------------------------ chọn nhà cung cấp

_PROVIDERS: dict[str, type[LlmClient]] = {}


def register_provider(name: str, cls: type[LlmClient]) -> None:
    """Lớp cài đặt nhà cung cấp tự đăng ký, ví dụ ``register_provider('openai', OpenAIClient)``."""
    _PROVIDERS[name.strip().lower()] = cls


def create_llm_client(provider: str | None, *, api_key: str | None = None, **options: Any) -> LlmClient:
    """Tạo client theo cấu hình (biến ``AI_PROVIDER`` hoặc Settings).

    Không gọi mạng. Thiếu khóa hoặc nhà cung cấp chưa có cài đặt thì ném
    ``LlmNotConfigured`` để trả câu "Trợ lý chưa được cấu hình" (SDS 9.1)."""
    name = (provider or "").strip().lower()
    if name == "fake":
        return FakeLlmClient(**options)
    if not name:
        raise LlmNotConfigured("Chưa chọn nhà cung cấp AI.")
    if not api_key:
        raise LlmNotConfigured("Chưa cấu hình khóa API.")
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise LlmNotConfigured(f"Chưa có cài đặt cho nhà cung cấp '{name}' (chờ chốt DEC-02).")
    return cls(api_key=api_key, **options)


# ------------------------------------------------------------------ bản giả cho test


class FakeLlmClient(LlmClient):
    """Trả kịch bản dựng sẵn, không gọi mạng (SDS 11.1, Testing Strategy).

    - ``intents``: dict câu hỏi → nhãn (hoặc ``(nhãn, độ tin cậy)``), hoặc hàm ``text -> nhãn``.
      Câu không có trong kịch bản: ``out_of_scope``.
    - ``replies``: danh sách phản hồi lần lượt cho ``generate``. Mỗi phần tử là chuỗi
      (câu trả lời), dict ``{'tool_call': {...}}`` hoặc ``{'text': ...}``, một ngoại lệ
      ``LlmError`` (để giả lập sự cố), hoặc hàm ``(system, messages, tools) -> phản hồi``.
      Hết kịch bản thì trả ``default_text``.
    - ``fail_with``: ngoại lệ ném ra ở MỌI lần gọi (timeout, 429, khóa sai...).
    - ``calls``: ghi lại mọi lần gọi để test khẳng định.
    """

    def __init__(
        self,
        *,
        intents: dict | Callable[[str], Any] | None = None,
        replies: Iterable[Any] = (),
        default_text: str = "",
        embed_dim: int = 8,
        fail_with: LlmError | None = None,
        api_key: str | None = None,  # nhận để create_llm_client gọi giống lớp thật
    ):
        self.intents = intents if intents is not None else {}
        self.replies = list(replies)
        self.default_text = default_text
        self.embed_dim = embed_dim
        self.fail_with = fail_with
        self.calls: list[tuple[str, dict]] = []

    def _fail(self) -> None:
        if self.fail_with is not None:
            raise self.fail_with

    def _classify(self, text, labels):
        self.calls.append(("classify", {"text": text, "labels": labels}))
        self._fail()
        found = self.intents(text) if callable(self.intents) else self.intents.get(text, FALLBACK_INTENT)
        intent, conf = found if isinstance(found, tuple) else (found, 1.0)
        return {"intent": intent, "confidence": conf}

    def _generate(self, system, messages, tools):
        self.calls.append(("generate", {"system": system, "messages": messages, "tools": tools}))
        self._fail()
        reply = self.replies.pop(0) if self.replies else self.default_text
        if callable(reply) and not isinstance(reply, LlmError):
            reply = reply(system, messages, tools)
        if isinstance(reply, LlmError):
            raise reply
        if isinstance(reply, str):
            reply = {"text": reply}
        token_in = sum(len(m["content"].split()) for m in messages) + len((system or "").split())
        out = dict(reply)
        out.setdefault("text", "")
        out.setdefault("tool_call", None)
        out.setdefault("token_in", token_in)
        out.setdefault("token_out", len(out["text"].split()))
        return out

    def _embed(self, texts):
        self.calls.append(("embed", {"texts": texts}))
        self._fail()
        return [_hash_vector(t, self.embed_dim) for t in texts]


def _hash_vector(text: str, dim: int) -> list[float]:
    """Vector cố định theo nội dung, chuẩn hóa độ dài 1: cùng câu → cùng vector."""
    digest = b""
    counter = 0
    while len(digest) < dim * 4:
        digest += hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
        counter += 1
    raw = [int.from_bytes(digest[i * 4:(i + 1) * 4], "big") / 2**32 - 0.5 for i in range(dim)]
    norm = math.sqrt(sum(x * x for x in raw)) or 1.0
    return [x / norm for x in raw]


# ------------------------------------------------------------------ OpenAI (HTA-62, DEC-02)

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
                 timeout: float | None = None):
        if not api_key and sdk_client is None:
            raise LlmNotConfigured("Chưa cấu hình khóa API.")
        self._api_key = api_key
        self._sdk_client = sdk_client  # test truyền bản giả; chạy thật thì tạo lúc cần
        self._timeout = timeout or self.TIMEOUT
        self.models = {role: os.environ.get(env) or default for role, (env, default) in OPENAI_MODEL_ENV.items()}
        self.models.update(models or {})
        # Số token của lần phân loại gần nhất, để tools/thu_openai_that.py in ra khi chốt hạn mức.
        self.last_classify_usage: tuple[int, int] | None = None

    # --- ba phương thức của LlmClient ------------------------------------------

    def _classify(self, text: str, labels: tuple[str, ...]) -> str:
        # Import tại chỗ: intent_router import llm_client, import ở đầu tệp sẽ thành vòng.
        from .intent_router import CLASSIFY_PROMPT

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
            "max_output_tokens": OPENAI_MAX_OUTPUT_TOKENS["generate"],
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


def translate_openai_error(exc: BaseException) -> LlmError | None:
    """Đổi lỗi của SDK openai sang ``LlmError``; None nếu không phải lỗi của SDK.

    So theo tên lớp trong cây kế thừa thay vì ``isinstance`` để không phải import SDK
    (CI test thuần Python không cài openai). Thứ tự quan trọng: ``APITimeoutError`` là
    lớp con của ``APIConnectionError``."""
    names = [cls.__name__ for cls in type(exc).__mro__ if cls.__module__.split(".")[0] == "openai"]
    if not names:
        return None
    status = getattr(exc, "status_code", None)
    where = f"{names[0]}" + (f" (HTTP {status})" if status else "")
    if "APITimeoutError" in names:
        return LlmTimeout(f"OpenAI quá thời gian chờ: {where}.")
    if "AuthenticationError" in names or "PermissionDeniedError" in names:
        return LlmAuthError(f"OpenAI từ chối khóa API: {where}.")
    if "RateLimitError" in names:
        return LlmRateLimited(f"OpenAI giới hạn tần suất: {where}.")
    return LlmError(f"Lỗi khi gọi OpenAI: {where}.")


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
    """Định dạng Structured Outputs cho bước phân loại: đúng hai khóa của CLASSIFY_PROMPT.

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
            },
            "required": ["intent", "confidence"],
            "additionalProperties": False,
        },
    }


def ensure_complete(response: Any, step: str) -> None:
    """Ném ``LlmBadResponse`` khi Responses API báo ``status == "incomplete"``.

    Lý do (``incomplete_details.reason``, ví dụ ``max_output_tokens``) đưa vào câu lỗi để ghi log;
    câu này không tới người dùng (``services/fallback.py`` chọn câu tiếng Việt riêng).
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


register_provider("openai", OpenAIClient)
