"""Cổng: đơn nghỉ đang chờ **người đang hỏi** duyệt, chỉ đọc (HTA-26, DEC-14, SDS 2.1.2).

Tách khỏi ``LeavePort`` vì đây là dữ liệu của người khác. Không phương thức nào nhận mã nhân viên hay mã
người duyệt, và không có phương thức duyệt hay từ chối đơn (BR-01, BR-03).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PendingApproval:
    """Một đơn đang chờ người hỏi duyệt. Không có lý do nghỉ.

    Có họ tên nên chỉ hiện cho người hỏi, không gửi ra dịch vụ AI (DEC-16)."""

    employee_name: str
    leave_type: str
    date_from: date
    date_to: date
    number_of_days: float
    requested_on: date  # ngày gửi đơn, theo múi giờ người hỏi
    second_approval: bool  # đơn hai cấp, đã qua lần duyệt đầu
    url: str  # đường dẫn nội bộ mở form đơn


class ApprovalPort(ABC):
    @abstractmethod
    def pending(self) -> list[PendingApproval]:
        """Đơn đang chờ và hệ thống cho phép người hỏi duyệt lúc này, sắp theo ngày bắt đầu nghỉ.

        Không gồm đơn của chính người hỏi, trừ khi họ được đặt làm người duyệt của chính mình."""
