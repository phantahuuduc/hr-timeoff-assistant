"""Công cụ get_my_leave_requests: đơn nghỉ của chính người hỏi (HTA-21, SDS 5.4.2).

Truy vết: HTA-21 → REQ-FUNC-06 (F-10), UC-04, REQ-SEC-05, DEC-16 → SDS 5.4.2, 5.5 → T-FUNC-07.

Danh sách có họ tên người đang chờ duyệt, mà họ tên không được gửi ra dịch vụ AI. Vì vậy công cụ khai
``direct_answer=True`` và tự soạn câu trả lời (DEC-16).
"""

from datetime import date

from ...domain.leave_request import LEAVE_STATE_LABELS, WAITING_LEAVE_STATES, LeaveCalculatorError
from ..tool_registry import tool

MAX_REQUESTS = 10  # REQ-FUNC-06
LIST_LINK = "[Mở danh sách đơn của tôi](/odoo/time-off)"
# "waiting" gộp hai trạng thái: người dùng hỏi "đơn nào còn chờ" thì không phân biệt lần duyệt nào.
STATE_FILTERS = {
    "waiting": WAITING_LEAVE_STATES,
    "approved": ("validate",),
    "refused": ("refuse",),
    "cancelled": ("cancel",),
}
FILTER_LABELS = {
    "waiting": "đang chờ duyệt", "approved": "đã duyệt", "refused": "bị từ chối",
    "cancelled": "đã hủy hoặc đã rút"}


@tool(
    name="get_my_leave_requests",
    description=(
        "Liệt kê đơn nghỉ của chính người đang hỏi: loại phép, ngày nghỉ, số ngày, trạng thái, người đang chờ duyệt. "
        "Dùng khi họ hỏi đơn của mình đã duyệt chưa, còn đơn nào chờ, đã nghỉ những ngày nào. Chỉ điền trạng thái và "
        "ngày khi người dùng nêu; không nêu thì bỏ trống và gọi ngay, đừng hỏi lại đơn nào. Hỏi \"đơn tuần sau "
        "duyệt chưa\" thì chỉ điền ngày, bỏ trống trạng thái."
    ),
    schema={
        "type": "object",
        "properties": {
            "state": {"type": "string", "enum": list(STATE_FILTERS), "description": (
                "waiting: đang chờ duyệt; approved: đã duyệt; refused: bị từ chối; "
                "cancelled: đã hủy hoặc đã rút.")},
            "date_from": {"type": "string", "format": "date", "description": "Ngày đầu khoảng cần xem, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối khoảng cần xem, YYYY-MM-DD."},
        },
        "required": [],
    },
    exact_dates=False,
    direct_answer=True,
    fresh_dates=True,
)
def get_my_leave_requests(ctx, state=None, date_from=None, date_to=None):
    start = date.fromisoformat(date_from) if date_from else None
    end = date.fromisoformat(date_to) if date_to else None
    if start and end and end < start:
        raise LeaveCalculatorError("DATE_RANGE_INVERTED")
    # Hỏi thêm một đơn để biết còn đơn nào chưa hiện không.
    found = ctx.leave.my_requests(STATE_FILTERS.get(state, ()), start, end, MAX_REQUESTS + 1)
    shown = found[:MAX_REQUESTS]
    return {
        "answer": _answer(shown, len(found) > MAX_REQUESTS, state, start, end),
        "requests": [{
            "id": r.id, "leave_type": r.leave_type, "date_from": r.date_from.isoformat(),
            "date_to": r.date_to.isoformat(), "number_of_days": r.number_of_days,
            "state": r.state, "state_label": LEAVE_STATE_LABELS.get(r.state, r.state),
        } for r in shown],
    }


def _answer(requests, has_more, state, start, end) -> str:
    asked = "".join(filter(None, (f" {FILTER_LABELS[state]}" if state else "", _range(start, end))))
    if not requests:
        return f"Anh/chị không có đơn nghỉ nào{asked}."
    head = f"{MAX_REQUESTS} đơn nghỉ gần nhất của anh/chị" if has_more else f"Anh/chị có {len(requests)} đơn nghỉ"
    lines = [f"{head}{asked}:"]
    for request in requests:
        lines.append(f"- {_describe(request)}")
        if request.url:  # đơn đã rút thì Odoo đã xóa, không còn gì để mở
            lines.append(f"  [Mở đơn]({request.url})")
    if has_more:
        lines.append(f"Còn đơn cũ hơn. {LIST_LINK}")
    return "\n".join(lines)


def _describe(request) -> str:
    days = f"{round(request.number_of_days, 2):g}".replace(".", ",")
    status = LEAVE_STATE_LABELS.get(request.state, request.state)
    if request.waiting_for:
        status += f" (người duyệt: {', '.join(request.waiting_for)})"
    when = _range(request.date_from, request.date_to).strip()
    return f"Đơn số {request.id}: {request.leave_type}, {when}, {days} ngày, {status}"


def _range(start, end) -> str:
    if start and end:
        return f" ngày {start:%d/%m/%Y}" if start == end else f" từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    if start:
        return f" từ {start:%d/%m/%Y}"
    return f" đến {end:%d/%m/%Y}" if end else ""
