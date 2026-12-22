"""Cổng: dữ liệu nghỉ phép của **chính người đang hỏi** (DEC-14, SDS 2.1.2).

Không phương thức nào nhận mã nhân viên, nên tầng ứng dụng không thể hỏi hộ người khác.
Không có phương thức duyệt hay từ chối đơn (BR-01).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from ..domain.leave_request import LeaveDuration, LeaveRequest


@dataclass(frozen=True)
class LeaveBalance:
    leave_type: str
    allocated: float
    taken: float
    pending: float  # đã nộp, đang chờ duyệt
    remaining: float  # đã trừ cả phần chờ duyệt


class LeavePort(ABC):
    @abstractmethod
    def balances(self, on: date) -> list[LeaveBalance]:
        """Số dư từng loại phép tại một ngày."""

    @abstractmethod
    def duration(self, leave_type_id: int, request: LeaveRequest) -> LeaveDuration:
        """Số ngày hệ thống nghỉ phép sẽ ghi vào đơn. Không tạo đơn.

        Loại phép người này không dùng được: ``LeaveCalculatorError("INVALID_LEAVE_TYPE")``.
        Khoảng chỉ có ngày nghỉ hoặc ngày lễ: 0 ngày, không phải lỗi."""
