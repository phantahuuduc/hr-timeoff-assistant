"""Cổng: nhật ký gọi công cụ và gọi mô hình (BR-11) (DEC-14, SDS 2.1.2)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class CallLog(ABC):
    @abstractmethod
    def record(self, kind: str, operation: str, *, arguments: dict | None = None, error_code: str | None = None,
               duration_ms: int = 0, token_in: int = 0, token_out: int = 0) -> None:
        """Ghi một dòng. Ghi hỏng không được làm hỏng câu trả lời."""
