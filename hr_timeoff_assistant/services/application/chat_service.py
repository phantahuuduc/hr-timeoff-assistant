"""Ca sử dụng: gửi một tin nhắn, xem lại lịch sử (HTA-10, UC-01, REQ-CHAT-02, REQ-CHAT-03, SDS 7.3)."""

from __future__ import annotations

from typing import Callable

from ..ports.conversation import ConversationStore
from ..ports.llm import LlmError
from .orchestrator import Orchestrator

MAX_MESSAGE_CHARS = 2000  # SDS 7.3
HISTORY_LIMIT = 50  # REQ-CHAT-03


class ChatError(Exception):
    """``conversation_id`` có giá trị khi tin nhắn người dùng đã kịp lưu."""

    def __init__(self, code: str, conversation_id: int | None = None):
        self.code = code
        self.conversation_id = conversation_id
        super().__init__(code)


class ChatService:
    def __init__(self, store: ConversationStore, assistant_for: Callable[[int], Orchestrator]):
        self.store = store
        # Tạo trợ lý sau khi đã lưu tin nhắn: thiếu cấu hình AI thì câu hỏi vẫn còn trong lịch sử.
        self.assistant_for = assistant_for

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
            raise ChatError(exc.code, conversation_id) from exc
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
