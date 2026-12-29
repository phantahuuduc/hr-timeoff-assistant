"""Cài đặt cổng ``LlmClient`` bằng DeepSeek (HTA-62; DEC-15; SDS 5.1).

Truy vết: HTA-62 → REQ-CHAT-02, REQ-INT-01, REQ-FUNC-01, NFR-04, NFR-14 → SDS 5.1, 9.1 → T-CHAT-02, T-INT-01.

DeepSeek nhận đúng khuôn Chat Completions của OpenAI nên dùng lại SDK ``openai`` đã ghim trong
``Dockerfile``, chỉ đổi ``base_url``. DeepSeek không có API embedding; nhánh tra quy chế
(HTA-15, HTA-16) lấy vector từ ``bootstrap.embedding_service`` (DEC-18), không qua lớp này.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import Any

from ..ports.llm import CLASSIFY_PROMPT, LlmBadResponse, LlmClient, LlmNotConfigured, LlmTimeout
from .openai_llm import translate_openai_error

_logger = logging.getLogger(__name__)

BASE_URL = "https://api.deepseek.com"
# Đổi mô hình bằng biến môi trường DEEPSEEK_MODEL, không cần sửa mã.
DEFAULT_MODEL = "deepseek-flash"
# Mặc định DeepSeek suy luận trước khi trả lời: chậm, và buộc gửi lại reasoning_content ở lượt sau.
NO_THINKING = {"thinking": {"type": "disabled"}}
# Đã tắt suy luận nên JSON phân loại chỉ vài chục token.
MAX_TOKENS = {"classify": 200, "generate": 2048}
# Phản hồi dừng vì các lý do này là dở dang, không được dùng như bản hoàn chỉnh.
INCOMPLETE = ("length", "insufficient_system_resource")
# Ngày 29/12/2026 DeepSeek trả lỗi 500 cho 7/33 lượt gọi, có lượt sau 15 giây mới báo lỗi, trong khi lượt
# tốt xong trong khoảng 1 giây. Gọi mô hình không ghi gì vào Odoo nên gửi thêm lượt song song là an toàn.
MAX_ATTEMPTS = 4
HEDGE_AFTER = 3.0  # giây chờ trước khi gửi thêm một lượt
RETRY_PAUSE = 0.3  # giây nghỉ sau một lượt lỗi


class DeepSeekClient(LlmClient):
    """Gọi lại do ``_first_reply`` lo, nên SDK đặt ``max_retries=0`` và lớp cha không thử lại.

    ``TIMEOUT`` là hạn chung cho mọi lượt của một lần gọi, không phải cho từng lượt (NFR-04)."""

    MAX_RETRY = 0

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
            reply = self._first_reply(
                lambda: sdk.chat.completions.create(model=self.model, extra_body=NO_THINKING, **params))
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

    def _first_reply(self, call: Callable[[], Any]) -> Any:
        """Trả kết quả của lượt gọi thành công đầu tiên.

        Gửi thêm một lượt khi lượt trước lỗi phía máy chủ, hoặc khi chờ ``HEDGE_AFTER`` giây chưa xong.
        Lỗi mà gọi lại cũng vô ích (khóa sai, hết tiền, 429) thì không gửi thêm lượt nào."""
        end = time.monotonic() + self.TIMEOUT
        pool = ThreadPoolExecutor(MAX_ATTEMPTS, thread_name_prefix="deepseek")
        try:
            running = {pool.submit(call)}
            sent, can_retry, outcome = 1, True, None
            while running:
                left = end - time.monotonic()
                if left <= 0:
                    break
                can_send = can_retry and sent < MAX_ATTEMPTS
                done, running = wait(running, timeout=min(HEDGE_AFTER, left) if can_send else left,
                                     return_when=FIRST_COMPLETED)
                for future in done:
                    error = future.exception()
                    if error is None and not is_overloaded(future.result()):
                        return future.result()
                    if error is not None and not is_server_error(error):
                        can_retry = False
                    outcome = future
                if can_retry and sent < MAX_ATTEMPTS and time.monotonic() + RETRY_PAUSE < end:
                    if done:
                        time.sleep(RETRY_PAUSE)
                    sent += 1
                    # Chỉ ghi loại lỗi: câu lỗi gốc có thể chứa khóa (SDS 8.2.2).
                    _logger.info("DeepSeek %s, gửi lượt %d.", "lỗi" if done else "chậm", sent)
                    running.add(pool.submit(call))
            if outcome is None:
                raise LlmTimeout(f"DeepSeek không trả lời trong {self.TIMEOUT} giây.")
            return outcome.result()  # lỗi của lượt cuối, hoặc phản hồi dở dang để _create báo lỗi
        finally:
            pool.shutdown(wait=False, cancel_futures=True)


def is_server_error(exc: BaseException) -> bool:
    """Lỗi 5xx hoặc lỗi đường truyền của SDK. So theo tên lớp để không phải import SDK."""
    if (getattr(exc, "status_code", None) or 0) >= 500:
        return True
    return any(cls.__name__ == "APIConnectionError" for cls in type(exc).__mro__)


def is_overloaded(reply: Any) -> bool:
    """DeepSeek dừng giữa chừng vì thiếu tài nguyên: gọi lại thì có thể được."""
    return bool(reply.choices) and reply.choices[0].finish_reason == "insufficient_system_resource"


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
