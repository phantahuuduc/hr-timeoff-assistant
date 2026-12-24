"""Cổng: số câu người đang hỏi đã gửi gần đây (HTA-07, REQ-CORE-05, SDS 7.1)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime


class UsageMeter(ABC):
    @abstractmethod
    def now(self) -> datetime:
        """Giờ hiện tại, có múi giờ của người dùng."""

    @abstractmethod
    def question_times(self, since: datetime, limit: int) -> list[datetime]:
        """Giờ gửi (có múi giờ) của tối đa ``limit`` câu gần nhất sau ``since``, mới trước cũ sau."""
