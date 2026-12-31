"""Cổng: nơi lưu phiên hội thoại của chính người đang hỏi (DEC-14, SDS 2.1.2)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PastMessage:
    """Một tin nhắn cũ, đủ để dựng bối cảnh cho câu hỏi nối tiếp (HTA-72)."""

    role: str  # "user" hoặc "assistant"
    text: str
    on: date  # ngày gửi theo múi giờ người dùng: "mai" nói hôm qua là hôm nay
    tool_names: tuple[str, ...] = ()  # công cụ đã chạy để ra câu trả lời
    old_policy: bool = False  # trả lời theo một bản quy chế nay đã bị thay hoặc đã đổi tệp (DEC-21)


class ConversationStore(ABC):
    @abstractmethod
    def create(self) -> int: ...

    @abstractmethod
    def owns(self, conversation_id: int) -> bool:
        """Phiên có tồn tại và thuộc người đang hỏi không. Không phân biệt hai trường hợp."""

    @abstractmethod
    def latest_open_today(self) -> int | None: ...

    @abstractmethod
    def add_user_message(self, conversation_id: int, text: str) -> int: ...

    @abstractmethod
    def add_reply(self, conversation_id: int, result: dict) -> int: ...

    @abstractmethod
    def add_notice(self, conversation_id: int, text: str) -> int:
        """Lưu câu trợ lý báo kết quả một thao tác, không qua mô hình (HTA-24)."""

    @abstractmethod
    def messages(self, conversation_id: int, limit: int) -> list[dict]:
        """Tin nhắn cũ trước, mới sau; tối đa ``limit`` tin gần nhất."""

    @abstractmethod
    def recent(self, conversation_id: int, limit: int) -> list[PastMessage]:
        """Như ``messages`` nhưng dành cho lõi, không trả về trình duyệt."""
