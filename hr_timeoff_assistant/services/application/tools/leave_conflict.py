"""Công cụ check_leave_conflict: khoảng ngày định nghỉ có vướng gì không (HTA-20, SDS 5.4.2).

Truy vết: HTA-20 → REQ-FUNC-03 (F-08), BR-08, BR-15 → SDS 5.4.1, 5.4.2 → T-FUNC-02.

Công cụ chỉ ghép kết quả của cổng ``ctx.leave`` (DEC-14); câu hỏi gửi Odoo nằm ở
``adapters/odoo_leave.py``. Không tự đếm ngày, không tự liệt kê ngày lễ.

Đồng nghiệp chỉ trả **con số**: không tên, không loại phép, không lý do (BR-08). Muốn biết ai nghỉ
thì có công cụ riêng, ``get_team_absences`` (HTA-64).

Giữ ``exact_dates`` mặc định: người dùng dựa vào kết quả này để nộp đơn, nên ngày mô hình điền phải
khớp câu hỏi, lệch thì hỏi lại (SDS 5.4.3).
"""

from ...domain.holiday_periods import not_loaded_message
from ...domain.leave_request import LEAVE_STATE_LABELS, validate_request
from ..tool_registry import tool

PAST_WARNING = "Khoảng ngày này bắt đầu trước hôm nay."
NO_WORKING_DAY_WARNING = "Khoảng này chỉ có ngày nghỉ hằng tuần hoặc ngày lễ, không có ngày làm việc nào."
MANDATORY_WARNING = "Khoảng này có ngày công ty yêu cầu đi làm, hệ thống không nhận đơn nghỉ của nhân viên ngày đó."


@tool(
    name="check_leave_conflict",
    description=(
        "Kiểm tra khoảng ngày người đang hỏi định nghỉ có vướng gì không: số ngày làm việc trong khoảng, đơn nghỉ đã "
        "có của chính họ bị trùng, ngày lễ và ngày bắt buộc đi làm rơi vào khoảng, và số đồng nghiệp cùng phòng cũng "
        "nghỉ (chỉ có con số, không có tên hay lý do); kèm số phép còn lại trước và sau khi nghỉ khoảng đó. Dùng khi "
        "người dùng hỏi nghỉ những ngày đó có được không, có trùng gì không, mất mấy ngày, có đủ phép không, nghỉ "
        "xong còn mấy ngày. Không tạo đơn. Họ đã nói muốn nghỉ và đủ loại phép, ngày nghỉ thì gọi thẳng công cụ lập "
        "đơn, không kiểm tra trước: công cụ lập đơn tự kiểm tra."
    ),
    schema={
        "type": "object",
        "properties": {
            "date_from": {"type": "string", "format": "date", "description": "Ngày bắt đầu nghỉ, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối cùng nghỉ, YYYY-MM-DD."},
        },
        "required": ["date_from", "date_to"],
    },
    live_data=True,
)
def check_leave_conflict(ctx, date_from, date_to):
    request = validate_request(date_from, date_to)
    start, end = request.date_from, request.date_to
    missing = ctx.leave.missing_holidays(start, end)
    if missing:
        return {"error": "HOLIDAYS_NOT_LOADED", "message": not_loaded_message(missing)}
    working_days = ctx.leave.working_days(start, end)

    conflicts = [{
        "type": "own_leave",
        "leave_type": leave.leave_type,
        "date_from": leave.date_from.isoformat(),
        "date_to": leave.date_to.isoformat(),
        "state": LEAVE_STATE_LABELS.get(leave.state, leave.state),
    } for leave in ctx.leave.own_leaves(start, end)]
    conflicts += [{
        "type": "public_holiday",
        "name": holiday.name,
        "date_from": holiday.date_from.isoformat(),
        "date_to": holiday.date_to.isoformat(),
    } for holiday in ctx.leave.public_holidays(start, end)]
    mandatory = ctx.leave.mandatory_days(start, end)
    conflicts += [{
        "type": "mandatory_day",
        "name": day.name,
        "date_from": day.date_from.isoformat(),
        "date_to": day.date_to.isoformat(),
    } for day in mandatory]
    colleagues = ctx.leave.colleagues_off(start, end)
    if colleagues:
        conflicts.append({"type": "colleague", "count": colleagues})

    warnings = []
    if start < ctx.session.today:
        warnings.append(PAST_WARNING)
    if not working_days:
        warnings.append(NO_WORKING_DAY_WARNING)
    if mandatory:
        warnings.append(MANDATORY_WARNING)
    return {
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
        "working_days": working_days,
        "conflicts": conflicts,
        "balances": _balances(ctx, start, working_days),
        "warnings": warnings,
    }


def _balances(ctx, start, working_days) -> list[dict]:
    """Số phép còn lại tại ngày bắt đầu nghỉ, như trên thẻ xác nhận. Phép tính theo giờ thì không trừ theo ngày được."""
    rows = []
    for row in ctx.leave.balances(start):
        by_hour = row.request_unit == "hour"
        item = {"name": row.leave_type, "remaining_before": row.remaining, "unit": "giờ" if by_hour else "ngày"}
        if not by_hour:
            item["remaining_after"] = round(row.remaining - working_days, 2)
            item["enough"] = item["remaining_after"] >= 0
        rows.append(item)
    return rows
