"""Cổng: nơi lưu phiên hội thoại của chính người đang hỏi (DEC-14, SDS 2.1.2)."""

from __future__ import annotations

from abc import ABC, abstractmethod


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
    def messages(self, conversation_id: int, limit: int) -> list[dict]:
        """Tin nhắn cũ trước, mới sau; tối đa ``limit`` tin gần nhất."""
