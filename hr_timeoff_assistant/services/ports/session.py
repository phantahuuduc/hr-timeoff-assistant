"""Cổng: người đang hỏi và giao dịch của lượt hỏi này (DEC-14, SDS 2.1.2)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from datetime import date

from ..domain.people_mention import People


class Session(ABC):
    user_id: int
    today: date  # theo múi giờ của người dùng

    @abstractmethod
    def has_group(self, group: str) -> bool:
        """Người đang hỏi có thuộc nhóm quyền này không."""

    @abstractmethod
    def people(self) -> People:
        """Tên người đang hỏi và tên đồng nghiệp, để nhận ra câu tự xưng là người khác (HTA-72).

        Chỉ dùng để so khớp trong bộ nhớ: không gửi ra dịch vụ AI, không ghi nhật ký (DEC-16)."""

    @abstractmethod
    def atomic(self) -> AbstractContextManager:
        """Khối lệnh hoặc xong hết, hoặc hoàn tác hết; hỏng cũng không làm hỏng phần đã lưu."""

    @abstractmethod
    def must_retry(self, exc: Exception) -> bool:
        """Lỗi mà hạ tầng tự chạy lại cả yêu cầu (tranh chấp ghi). Tầng ứng dụng không được nuốt."""
