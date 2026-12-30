"""Công cụ get_team_absences: đồng nghiệp cùng phòng đang nghỉ hoặc sắp nghỉ (HTA-64, SDS 5.4.2).

Truy vết: HTA-64 → REQ-FUNC-08 (F-11), REQ-SEC-05, BR-08, DEC-08, DEC-16 → SDS 5.4.2, 5.5 → T-FUNC-15.

Người hỏi được biết họ tên đồng nghiệp, nhưng họ tên không được gửi ra dịch vụ AI. Vì vậy công cụ khai
``direct_answer=True`` và tự soạn câu trả lời: vòng công cụ trả thẳng ``answer`` cho người dùng, kết quả
không quay lại mô hình (DEC-16).

Chỉ có họ tên và khoảng ngày: không loại phép, không lý do, không trạng thái của từng đơn (BR-08).
"""

from datetime import timedelta

from ...domain.leave_request import ERROR_MESSAGES, LeaveCalculatorError, validate_request
from ..tool_registry import tool

DEFAULT_DAYS = 7  # không nêu ngày: hôm nay và sáu ngày tiếp theo
MAX_LINES = 20  # khung chat hẹp; nhiều hơn thì mời xem lịch của Odoo
RANGE_TOO_LONG_MESSAGE = "Khoảng ngày cần tra dài hơn một năm. Anh/chị chia nhỏ khoảng ngày giúp."


@tool(
    name="get_team_absences",
    description=(
        "Cho người đang hỏi biết đồng nghiệp cùng phòng ban nào đang nghỉ hoặc sắp nghỉ, gồm họ tên và "
        "khoảng ngày; không có loại phép hay lý do. Dùng khi người dùng hỏi ai trong nhóm, trong phòng "
        "đang nghỉ. Người dùng không nêu ngày thì bỏ trống cả hai ngày."
    ),
    schema={
        "type": "object",
        "properties": {
            "date_from": {"type": "string", "format": "date", "description": "Ngày bắt đầu tra, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối cùng tra, YYYY-MM-DD."},
        },
        "required": [],
    },
    exact_dates=False,
    direct_answer=True,
    about_others=True,
)
def get_team_absences(ctx, date_from=None, date_to=None):
    today = ctx.session.today
    if date_from is None and date_to is None:
        date_from, date_to = today, today + timedelta(days=DEFAULT_DAYS - 1)
    try:
        request = validate_request(date_from or date_to, date_to or date_from)  # nêu một ngày: tra đúng ngày đó
    except LeaveCalculatorError as exc:
        message = RANGE_TOO_LONG_MESSAGE if exc.code == "RANGE_TOO_LONG" else ERROR_MESSAGES[exc.code]
        return {"error": exc.code, "message": message}
    start, end = request.date_from, request.date_to
    absences = ctx.leave.team_absences(start, end)
    return {"answer": _answer(absences, start, end, today)}


def _answer(absences, start, end, today) -> str:
    when = _span(start, end)
    if not absences:
        return f"Không có đồng nghiệp cùng phòng nào có đơn nghỉ {when}. Tôi chỉ xem được người cùng phòng với anh/chị."
    lines = [f"Đồng nghiệp cùng phòng có đơn nghỉ (đã duyệt hoặc đang chờ duyệt) {when}:"]
    for absence in absences[:MAX_LINES]:
        now = " (có hôm nay)" if absence.date_from <= today <= absence.date_to else ""
        lines.append(f"- {absence.employee_name}: {_span(absence.date_from, absence.date_to)}{now}")
    if len(absences) > MAX_LINES:
        lines.append(f"Còn {len(absences) - MAX_LINES} đơn nữa, anh/chị xem ở lịch của mục Time Off.")
    return "\n".join(lines)


def _span(start, end) -> str:
    if start == end:
        return f"ngày {start:%d/%m/%Y}"
    return f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
