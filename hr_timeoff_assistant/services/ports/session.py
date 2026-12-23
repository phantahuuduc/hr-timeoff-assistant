"""Cổng: người đang hỏi và giao dịch của lượt hỏi này (DEC-14, SDS 2.1.2)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from datetime import date


class Session(ABC):
    user_id: int
    today: date  # theo múi giờ của người dùng

    @abstractmethod
    def has_group(self, group: str) -> bool:
        """Người đang hỏi có thuộc nhóm quyền này không."""

    @abstractmethod
    def atomic(self) -> AbstractContextManager:
        """Khối lệnh hoặc xong hết, hoặc hoàn tác hết; hỏng cũng không làm hỏng phần đã lưu."""

    @abstractmethod
    def must_retry(self, exc: Exception) -> bool:
        """Lỗi mà hạ tầng tự chạy lại cả yêu cầu (tranh chấp ghi). Tầng ứng dụng không được nuốt."""
