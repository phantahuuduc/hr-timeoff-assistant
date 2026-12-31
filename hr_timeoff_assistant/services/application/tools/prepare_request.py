"""Công cụ prepare_leave_request: lập bản nháp đơn nghỉ chờ người dùng xác nhận (HTA-23, SDS 2.4, 5.4.2).

Truy vết: HTA-23 → REQ-FUNC-04, BR-02, BR-06 → SDS 2.4, 4.6, 5.4.2, 7.4 → T-FUNC-03.

Không tạo ``hr.leave``. Số ngày và số dư đều hỏi Odoo qua ``ctx.leave``; ở đây chỉ lấy hiệu để thẻ hiện
"còn lại sau đơn". Luật cảnh báo (vượt số dư, nộp muộn, trùng lịch) thuộc HTA-73.
"""

from ...domain.holiday_periods import no_working_day_message, not_loaded_message
from ...domain.leave_request import (
    CARD_READY,
    LeaveCalculatorError,
    describe_range,
    match_leave_type,
    validate_request,
)
from ...domain.leave_warnings import build_draft_warnings, mandatory_day_message, own_overlap_message
from ...ports.drafts import NewDraft
from ..leave_card import create_leave_action, leave_summary
from ..tool_registry import tool

HR_GROUP = "hr_holidays.group_hr_holidays_user"


@tool(
    name="prepare_leave_request",
    description=(
        "Lập bản nháp đơn nghỉ phép cho chính người đang hỏi rồi hiện thẻ để họ tự bấm xác nhận. "
        "Không lập được đơn cho người khác. "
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
    leave_types = ctx.leave.leave_types(request.date_from, request.date_to)
    leave_type = match_leave_type(leave_type_name, leave_types)
    if leave_type is None:
        ungranted = match_leave_type(
            leave_type_name, ctx.leave.ungranted_types(request.date_from, request.date_to))
        if ungranted:
            # Ngày lễ, ngày nghỉ hằng tuần thì không cần phép: đừng bảo họ đi xin cấp phép cho ngày đó.
            if not ctx.leave.working_days(request.date_from, request.date_to):
                holidays = ctx.leave.public_holidays(request.date_from, request.date_to)
                return {"error": "NO_WORKING_DAY", "message": no_working_day_message(holidays)}
            return {"error": "NO_ALLOCATION", "message": _no_allocation(ungranted.name, request, leave_types)}
        return {"error": "INVALID_LEAVE_TYPE", "message": _choose_type(leave_types)}

    missing = ctx.leave.missing_holidays(request.date_from, request.date_to)
    if missing:
        return {"error": "HOLIDAYS_NOT_LOADED", "message": not_loaded_message(missing)}
    holidays = ctx.leave.public_holidays(request.date_from, request.date_to)
    duration = ctx.leave.duration(leave_type.id, request)
    if not duration.number_of_days:
        return {"error": "NO_WORKING_DAY", "message": no_working_day_message(holidays)}

    # Đơn trùng ngày của chính mình là lỗi chặn ("không gửi được"), không phải cảnh báo (HTA-73).
    own_overlaps = ctx.leave.own_leaves(request.date_from, request.date_to)
    if own_overlaps:
        return {"error": "LEAVE_OVERLAP", "message": own_overlap_message(own_overlaps)}

    # Nhân sự thì Odoo vẫn nhận đơn rơi vào ngày bắt buộc đi làm.
    if not ctx.session.has_group(HR_GROUP):
        mandatory = ctx.leave.mandatory_days(request.date_from, request.date_to)
        if mandatory:
            return {"error": "MANDATORY_DAY", "message": mandatory_day_message(mandatory)}

    reason = (reason or "").strip()
    summary = leave_summary(ctx.leave, leave_type.name, leave_type.requires_allocation, leave_type.request_unit,
                            request, duration, reason)
    by_hour = leave_type.request_unit == "hour"
    warnings = build_draft_warnings(
        date_from=request.date_from,
        today=ctx.session.today,
        requires_allocation=leave_type.requires_allocation,
        balance_before=summary.get("balance_before"),
        balance_after=summary.get("balance_after"),
        balance_unit=summary.get("balance_unit", "day"),
        requested_amount=duration.number_of_hours if by_hour else duration.number_of_days,
        min_notice_days=leave_type.min_notice_days,
        holidays=holidays,
        colleagues_off=ctx.leave.colleagues_off(request.date_from, request.date_to),
    )
    draft_id = ctx.drafts.create(NewDraft(
        leave_type_id=leave_type.id, starts_at=duration.starts_at, ends_at=duration.ends_at,
        number_of_days=duration.number_of_days, reason=reason, warnings=warnings))
    return {
        "draft_id": draft_id,
        "answer": CARD_READY,
        "pending_action": create_leave_action(draft_id, summary, warnings),
    }


def _no_allocation(name, request, leave_types) -> str:
    """Người dùng nói rõ loại phép rồi, hỏi lại "loại nào" là sai: cái thiếu là phép chưa được cấp."""
    others = ", ".join(t.name for t in leave_types)
    when = describe_range(request.date_from, request.date_to)
    return (f"Anh/chị chưa được cấp số ngày {name} nào dùng được cho {when} "
            "nên tôi chưa lập đơn được. Anh/chị liên hệ phòng Nhân sự giúp nhé."
            + (f" Loại phép đang dùng được cho thời gian này: {others}." if others else ""))


def _choose_type(leave_types) -> str:
    if not leave_types:
        return str(LeaveCalculatorError("INVALID_LEAVE_TYPE"))
    return ("Tôi chưa rõ anh/chị muốn dùng loại phép nào. Anh/chị đang dùng được: "
            f"{', '.join(t.name for t in leave_types)}. Anh/chị nhắn lại tên loại phép giúp tôi nhé.")
