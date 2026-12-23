"""Ca sử dụng: gửi một tin nhắn, xem lại lịch sử (HTA-10, UC-01, REQ-CHAT-02, REQ-CHAT-03, SDS 7.3).

HTA-13 (REQ-CHAT-07, SDS 7.4.2, 9.1): lỗi nhà cung cấp mang câu dự phòng theo nhánh đang chạy
(``fallback.py``) và được ghi nhật ký ``provider_error`` cho quản trị, kể cả lỗi ở bước phân loại.
"""

from __future__ import annotations

from typing import Callable

from ..ports.call_log import CallLog
from ..ports.conversation import ConversationStore
from ..ports.llm import LlmError
from .fallback import provider_reply
from .orchestrator import Orchestrator

MAX_MESSAGE_CHARS = 2000  # SDS 7.3
HISTORY_LIMIT = 50  # REQ-CHAT-03


class ChatError(Exception):
    """``conversation_id`` có giá trị khi tin nhắn người dùng đã kịp lưu. ``message`` là câu tiếng
    Việt đã chọn sẵn (lỗi nhà cung cấp, theo nhánh); trống thì controller dùng câu theo mã."""

    def __init__(self, code: str, conversation_id: int | None = None, message: str | None = None):
        self.code = code
        self.conversation_id = conversation_id
        self.message = message
        super().__init__(code)


class ChatService:
    def __init__(self, store: ConversationStore, assistant_for: Callable[[int], Orchestrator],
                 call_log_for: Callable[[int], CallLog] | None = None):
        self.store = store
        # Tạo trợ lý sau khi đã lưu tin nhắn: thiếu cấu hình AI thì câu hỏi vẫn còn trong lịch sử.
        self.assistant_for = assistant_for
        self.call_log_for = call_log_for

    def send(self, message, conversation_id: int | None = None) -> dict:
        if not isinstance(message, str) or not message.strip():
            raise ChatError("EMPTY_MESSAGE")
        text = message.strip()
        if len(text) > MAX_MESSAGE_CHARS:
            raise ChatError("MESSAGE_TOO_LONG")
        if conversation_id is None:
            conversation_id = self.store.create()
        elif not self.store.owns(conversation_id):
            raise ChatError("FORBIDDEN")
        self.store.add_user_message(conversation_id, text)
        try:
            result = self.assistant_for(conversation_id).handle(text)
        except LlmError as exc:
            branch = getattr(exc, "branch", None)
            # Quản trị thấy sự cố trong nhật ký (Research 7.2), kể cả lỗi ở bước phân loại; lỗi trong
            # vòng gọi công cụ ToolLoop đã tự ghi (exc.logged) nên không ghi trùng.
            if self.call_log_for and not getattr(exc, "logged", False):
                self.call_log_for(conversation_id).record("provider_error", branch or "classify", error_code=exc.code)
            code, reply = provider_reply(exc, branch)
            raise ChatError(code, conversation_id, reply) from exc
        return {
            "message_id": self.store.add_reply(conversation_id, result),
            "conversation_id": conversation_id,
            "answer": result["answer"],
            "citations": result["citations"],
            "pending_action": result["pending_action"],
            "intent": result["intent"],
        }

    def history(self, conversation_id: int | None = None, limit: int | None = None) -> dict:
        if conversation_id is None:
            conversation_id = self.store.latest_open_today()
            if conversation_id is None:
                return {"conversation_id": None, "messages": []}
        elif not self.store.owns(conversation_id):
            raise ChatError("FORBIDDEN")
        limit = min(limit or HISTORY_LIMIT, HISTORY_LIMIT)
        return {"conversation_id": conversation_id, "messages": self.store.messages(conversation_id, limit)}
