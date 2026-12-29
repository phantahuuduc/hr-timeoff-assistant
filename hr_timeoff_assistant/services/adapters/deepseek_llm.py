"""Cài đặt cổng ``LlmClient`` bằng DeepSeek (HTA-62; DEC-15; SDS 5.1).

Truy vết: HTA-62 → REQ-CHAT-02, REQ-INT-01, REQ-FUNC-01, NFR-04, NFR-14 → SDS 5.1, 9.1 → T-CHAT-02, T-INT-01.

DeepSeek nhận đúng khuôn Chat Completions của OpenAI nên dùng lại SDK ``openai`` đã ghim trong
``Dockerfile``, chỉ đổi ``base_url``. DeepSeek không có API embedding; nhánh tra quy chế
(HTA-15, HTA-16) lấy vector từ ``bootstrap.embedding_service`` (DEC-18), không qua lớp này.
"""

from __future__ import annotations

import json
import os
from typing import Any

from ..ports.llm import CLASSIFY_PROMPT, LlmBadResponse, LlmClient, LlmNotConfigured
from .openai_llm import translate_openai_error

BASE_URL = "https://api.deepseek.com"
# Đổi mô hình bằng biến môi trường DEEPSEEK_MODEL, không cần sửa mã.
DEFAULT_MODEL = "deepseek-flash"
# Mặc định DeepSeek suy luận trước khi trả lời: chậm, và buộc gửi lại reasoning_content ở lượt sau.
NO_THINKING = {"thinking": {"type": "disabled"}}
# Đã tắt suy luận nên JSON phân loại chỉ vài chục token.
MAX_TOKENS = {"classify": 200, "generate": 2048}
# Phản hồi dừng vì các lý do này là dở dang, không được dùng như bản hoàn chỉnh.
INCOMPLETE = ("length", "insufficient_system_resource")


class DeepSeekClient(LlmClient):
    """Thử lại do lớp cha lo (đúng 1 lần khi quá thời gian chờ), nên SDK đặt ``max_retries=0``."""

    def __init__(self, *, api_key: str, model: str | None = None, sdk_client: Any = None,
                 temperature: float | None = None, max_output_tokens: int | None = None):
        if not api_key and sdk_client is None:
            raise LlmNotConfigured("Chưa cấu hình khóa API.")
        self._api_key = api_key
        self._sdk_client = sdk_client  # test truyền bản giả; chạy thật thì tạo lúc cần
        self.model = model or os.environ.get("DEEPSEEK_MODEL") or DEFAULT_MODEL
        # Chỉ dùng khi sinh câu trả lời (HTA-78). Để trống temperature thì DeepSeek tự dùng mặc định của họ.
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens or MAX_TOKENS["generate"]

    # --- ba phương thức của LlmClient ------------------------------------------

    def _classify(self, text, labels):
        choice, _usage = self._create(
            "Phân loại",
            messages=[{"role": "system", "content": CLASSIFY_PROMPT}, {"role": "user", "content": text}],
            response_format={"type": "json_object"},
            temperature=0,  # cùng một câu hỏi phải ra cùng một nhãn
            max_tokens=MAX_TOKENS["classify"],
        )
        content = choice.message.content
        if not (content or "").strip():
            # DeepSeek có lúc trả toàn khoảng trắng ở chế độ JSON. Báo lỗi để người dùng thử lại,
            # đừng để thành out_of_scope rồi từ chối nhầm một câu hỏi đúng phạm vi.
            raise LlmBadResponse("Phân loại trả kết quả rỗng.")
        return content

    def _generate(self, system, messages, tools):
        extra: dict[str, Any] = {}
        if tools:
            extra["tools"] = [{"type": "function", "function": tool} for tool in tools]
        if self.temperature is not None:
            extra["temperature"] = self.temperature
        choice, usage = self._create(
            "Sinh câu trả lời",
            messages=[{"role": "system", "content": system}, *map(to_chat_message, messages)],
            max_tokens=self.max_output_tokens,
            **extra,
        )
        # Mỗi lượt chỉ chạy một công cụ (SDS 5.4.3), nên bỏ các lời gọi song song phía sau.
        calls = choice.message.tool_calls or []
        return {
            "text": choice.message.content,
            "tool_call": {"name": calls[0].function.name, "arguments": calls[0].function.arguments,
                          "call_id": calls[0].id} if calls else None,
            "token_in": getattr(usage, "prompt_tokens", 0) or 0,
            "token_out": getattr(usage, "completion_tokens", 0) or 0,
        }

    def _embed(self, texts):
        raise LlmNotConfigured("DeepSeek không có embedding; dùng bootstrap.embedding_service (DEC-18).")

    # --- gọi SDK ---------------------------------------------------------------

    def _sdk(self) -> Any:
        if self._sdk_client is None:
            try:
                import openai
            except ImportError as exc:
                raise LlmNotConfigured("Chưa cài thư viện openai (Dockerfile ghim openai 3.66.0).") from exc
            self._sdk_client = openai.OpenAI(
                api_key=self._api_key, base_url=BASE_URL, timeout=self.TIMEOUT, max_retries=0)
        return self._sdk_client

    def _create(self, step: str, **params) -> tuple[Any, Any]:
        """Gọi Chat Completions, trả ``(lựa chọn đầu tiên, usage)``."""
        sdk = self._sdk()
        try:
            reply = sdk.chat.completions.create(model=self.model, extra_body=NO_THINKING, **params)
        except Exception as exc:
            error = translate_openai_error(exc, "DeepSeek")
            if error is None:
                raise
            raise error from None  # from None: không mang theo câu lỗi gốc có thể chứa khóa
        if not reply.choices:
            raise LlmBadResponse(f"{step} không có nội dung.")
        choice = reply.choices[0]
        if choice.finish_reason in INCOMPLETE:
            raise LlmBadResponse(f"{step} bị cắt giữa chừng ({choice.finish_reason}).")
        return choice, reply.usage


def to_chat_message(message: dict) -> dict:
    """Đổi một tin nhắn trung lập (của ``ToolLoop``) sang khuôn Chat Completions."""
    if message["role"] == "tool":
        return {"role": "tool", "tool_call_id": str(message.get("call_id") or ""), "content": message["content"]}
    wire = {"role": message["role"], "content": message["content"]}
    call = message.get("tool_call")
    if call:
        wire["tool_calls"] = [{"id": str(call.get("call_id") or ""), "type": "function", "function": {
            "name": call["name"], "arguments": json.dumps(call.get("arguments") or {}, ensure_ascii=False)}}]
    return wire
