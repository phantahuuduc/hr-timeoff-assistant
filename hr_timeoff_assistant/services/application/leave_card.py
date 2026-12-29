"""Nội dung thẻ xác nhận tạo đơn (``pending_action``, SDS 7.4). Dùng chung cho lúc lập bản nháp (HTA-23) và lúc
tải lại trang (HTA-83), để thẻ hiện lại không khác thẻ ban đầu.

Truy vết: HTA-83 → REQ-FUNC-04, REQ-CHAT-03, BR-09 → SDS 2.4, 7.4 → T-CHAT-07.
"""

from __future__ import annotations

from ..domain.leave_request import LeaveDuration, LeaveRequest
from ..ports.leave import LeavePort


def leave_summary(leave: LeavePort, leave_type: str, requires_allocation: bool, request_unit: str,
                  request: LeaveRequest, duration: LeaveDuration, reason: str = "") -> dict:
    summary = {
        "leave_type": leave_type,
        "date_from": request.date_from.isoformat(),
        "date_to": request.date_to.isoformat(),
        "number_of_days": duration.number_of_days,
        "balance_before": None,
        "balance_after": None,
    }
    if requires_allocation:
        # Số dư tại ngày bắt đầu nghỉ, không phải hôm nay: phép năm nay có thể hết hạn trước ngày đó.
        before = next((b.remaining for b in leave.balances(request.date_from) if b.leave_type == leave_type), 0.0)
        # Loại phép tính theo giờ thì Odoo trả số dư theo giờ.
        by_hour = request_unit == "hour"
        used = duration.number_of_hours if by_hour else duration.number_of_days
        summary.update(balance_before=before, balance_after=round(before - used, 2),
                       balance_unit="hour" if by_hour else "day")
    if reason:
        summary["reason"] = reason
    return summary


def create_leave_action(draft_id: int, summary: dict, warnings: list[dict]) -> dict:
    return {"kind": "create_leave", "draft_id": draft_id, "summary": summary, "warnings": warnings}
