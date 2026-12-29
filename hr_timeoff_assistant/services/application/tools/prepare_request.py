"""Công cụ prepare_leave_request: lập bản nháp đơn nghỉ chờ người dùng xác nhận (HTA-23, SDS 2.4, 5.4.2).

Truy vết: HTA-23 → REQ-FUNC-04, BR-02, BR-06 → SDS 2.4, 4.6, 5.4.2, 7.4 → T-FUNC-03.

Không tạo ``hr.leave``. Số ngày và số dư đều hỏi Odoo qua ``ctx.leave``; ở đây chỉ lấy hiệu để thẻ hiện
"còn lại sau đơn". Luật cảnh báo (vượt số dư, nộp muộn, trùng lịch) thuộc HTA-73.
"""

from ...domain.leave_request import LeaveCalculatorError, match_leave_type, validate_request
from ...domain.leave_warnings import build_draft_warnings, own_overlap_message
from ...ports.drafts import NewDraft
from ..tool_registry import tool

DRAFT_REPLY = "Tôi đã lập sẵn đơn nghỉ, anh/chị xem lại giúp rồi bấm xác nhận nếu đúng."
NO_WORKING_DAY = (
    "Khoảng ngày này chỉ có ngày nghỉ hoặc ngày lễ nên không cần xin phép. Anh/chị kiểm tra lại ngày giúp nhé.")


@tool(
    name="prepare_leave_request",
    description=(
        "Lập bản nháp đơn nghỉ phép cho chính người đang hỏi rồi hiện thẻ để họ tự bấm xác nhận. "
        "Cần tên loại phép, ngày bắt đầu và ngày kết thúc do người dùng nêu; nghỉ một ngày thì hai ngày trùng nhau. "
        "Chỉ điền lý do khi người dùng tự nói ra."
    ),
    schema={
        "type": "object",
        "properties": {
            "leave_type_name": {"type": "string", "minLength": 1, "maxLength": 200,
                                "description": "Tên loại phép người dùng muốn dùng."},
            "date_from": {"type": "string", "format": "date", "description": "Ngày bắt đầu nghỉ, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối cùng nghỉ, YYYY-MM-DD."},
            "reason": {"type": "string", "maxLength": 500, "description": "Lý do nghỉ, nếu người dùng có nêu."},
        },
        "required": ["leave_type_name", "date_from", "date_to"],
    },
    requires_confirmation=True,
)
def prepare_leave_request(ctx, leave_type_name, date_from, date_to, reason=None):
    request = validate_request(date_from, date_to)
    leave_types = ctx.leave.leave_types()
    leave_type = match_leave_type(leave_type_name, leave_types)
    if leave_type is None:
        return {"error": "INVALID_LEAVE_TYPE", "message": _choose_type(leave_types)}

    duration = ctx.leave.duration(leave_type.id, request)
    if not duration.number_of_days:
        return {"error": "NO_WORKING_DAY", "message": NO_WORKING_DAY}

    # Đơn trùng ngày của chính mình là lỗi chặn ("không gửi được"), không phải cảnh báo (HTA-73).
    own_overlaps = ctx.leave.own_leaves(request.date_from, request.date_to)
    if own_overlaps:
        return {"error": "LEAVE_OVERLAP", "message": own_overlap_message(own_overlaps)}

    balance = _balance(ctx, leave_type, duration, request.date_from)
    summary = {
        "leave_type": leave_type.name,
        "date_from": request.date_from.isoformat(),
        "date_to": request.date_to.isoformat(),
        "number_of_days": duration.number_of_days,
        **balance,
    }
    reason = (reason or "").strip()
    if reason:
        summary["reason"] = reason
    by_hour = leave_type.request_unit == "hour"
    warnings = build_draft_warnings(
        date_from=request.date_from,
        today=ctx.session.today,
        requires_allocation=leave_type.requires_allocation,
        balance_before=balance.get("balance_before"),
        balance_after=balance.get("balance_after"),
        balance_unit=balance.get("balance_unit", "day"),
        requested_amount=duration.number_of_hours if by_hour else duration.number_of_days,
        min_notice_days=leave_type.min_notice_days,
        holidays=ctx.leave.public_holidays(request.date_from, request.date_to),
        colleagues_off=ctx.leave.colleagues_off(request.date_from, request.date_to),
    )
    draft_id = ctx.drafts.create(NewDraft(
        leave_type_id=leave_type.id, starts_at=duration.starts_at, ends_at=duration.ends_at,
        number_of_days=duration.number_of_days, reason=reason, warnings=warnings))
    return {
        "draft_id": draft_id,
        "answer": DRAFT_REPLY,
        "pending_action": {"kind": "create_leave", "draft_id": draft_id, "summary": summary, "warnings": warnings},
    }


def _balance(ctx, leave_type, duration, on) -> dict:
    """Số dư tại ngày bắt đầu nghỉ, không phải hôm nay: phép năm nay có thể hết hạn trước ngày đó."""
    if not leave_type.requires_allocation:
        return {"balance_before": None, "balance_after": None}
    before = next((b.remaining for b in ctx.leave.balances(on) if b.leave_type == leave_type.name), 0.0)
    # Loại phép tính theo giờ thì Odoo trả số dư theo giờ.
    by_hour = leave_type.request_unit == "hour"
    used = duration.number_of_hours if by_hour else duration.number_of_days
    return {"balance_before": before, "balance_after": round(before - used, 2),
            "balance_unit": "hour" if by_hour else "day"}


def _choose_type(leave_types) -> str:
    if not leave_types:
        return str(LeaveCalculatorError("INVALID_LEAVE_TYPE"))
    return ("Tôi chưa rõ anh/chị muốn dùng loại phép nào. Anh/chị đang dùng được: "
            f"{', '.join(t.name for t in leave_types)}. Anh/chị nhắn lại tên loại phép giúp tôi nhé.")
