"""Nội dung thẻ xác nhận (``pending_action``, SDS 7.4).

Thẻ tạo đơn dùng chung cho lúc lập bản nháp (HTA-23) và lúc tải lại trang (HTA-83), để thẻ hiện lại không khác thẻ
ban đầu. Thẻ rút đơn và câu báo vì sao không rút được dùng chung cho công cụ và ``chat/withdraw`` (HTA-25).

Truy vết: HTA-83 → REQ-FUNC-04, REQ-CHAT-03, BR-09 → SDS 2.4, 7.4 → T-CHAT-07.
HTA-25 → REQ-FUNC-07, BR-01, DEC-09 → SDS 5.4.2, 7.4 → T-FUNC-10, T-FUNC-11.
"""

from __future__ import annotations

from datetime import date

from ..domain.leave_request import LEAVE_STATE_LABELS, WAITING_LEAVE_STATES, LeaveDuration, LeaveRequest
from ..ports.leave import LeavePort, LeaveRecord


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


def withdraw_leave_action(request: LeaveRecord) -> dict:
    return {
        "kind": "withdraw_leave",
        "leave_id": request.id,
        "summary": {
            "leave_type": request.leave_type,
            "date_from": request.date_from.isoformat(),
            "date_to": request.date_to.isoformat(),
            "number_of_days": round(request.number_of_days, 2),
        },
    }


def withdraw_refusal(request: LeaveRecord, today: date) -> str | None:
    """Vì sao không rút được đơn này; None khi rút được. Odoo cũng không cho nhân viên xóa đơn có ngày nghỉ đã qua."""
    what, link = f"Đơn {describe_leave(request)}", f"[Mở đơn]({request.url})"
    if request.state == "validate":
        return (f"{what} đã được duyệt, số dư và lịch nghỉ đã chốt nên tôi không rút được. "
                f"Anh/chị mở đơn trên Odoo để tự hủy giúp nhé. {link}")
    if request.state not in WAITING_LEAVE_STATES:
        return f"{what} {LEAVE_STATE_LABELS.get(request.state, request.state)} nên không cần rút nữa. {link}"
    if request.date_from < today:
        return (f"{what} có ngày nghỉ đã qua nên không rút được. "
                f"Anh/chị liên hệ người duyệt hoặc phòng Nhân sự giúp nhé. {link}")
    return None


def describe_leave(request: LeaveRecord) -> str:
    start, end = request.date_from, request.date_to
    when = f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    return f"{request.leave_type} {when}"
