"""Công cụ get_team_leave_requests: đơn đã rút, đã duyệt, bị từ chối của nhân viên người hỏi phụ trách (SDS 5.4.2).

Truy vết: HTA-25 → REQ-APPR-02, REQ-SEC-02, BR-03, DEC-16, DEC-22 → SDS 5.4.2, 5.5 → T-APPR-01, T-SEC-06.

Ai xem được đơn nào là do record rule của Odoo: quản lý thấy người mình phụ trách, nhân sự thấy cả công ty. Câu trả lời
có họ tên nên công cụ khai ``direct_answer=True``, không gửi gì cho dịch vụ AI (DEC-16).
"""

from datetime import date

from ...domain.leave_request import LeaveCalculatorError
from ...domain.name_context import OTHER
from ...domain.people_mention import People
from ...domain.team_request_question import APPROVED, REFUSED, WITHDRAWN
from ..tool_registry import tool

MAX_LINES = 10  # khung chat hẹp
MAX_SEARCHED = 200  # đủ rộng để lọc theo tên người được hỏi
LINKS = {
    WITHDRAWN: "[Mở danh sách đơn đã rút](/odoo/time-off-withdrawn)",
    APPROVED: "[Mở danh sách đơn](/odoo/time-off-approval)",
    REFUSED: "[Mở danh sách đơn](/odoo/time-off-approval)",
}
STATE_NAMES = {WITHDRAWN: "đã rút hoặc đã hủy", APPROVED: "đã duyệt", REFUSED: "bị từ chối"}
HR_GROUP = "hr_holidays.group_hr_holidays_user"


@tool(
    name="get_team_leave_requests",
    description=(
        "Liệt kê đơn nghỉ của nhân viên mà người đang hỏi phụ trách, theo tình trạng: đã rút hoặc đã hủy, đã duyệt, bị "
        "từ chối. Dùng khi quản lý hay nhân sự hỏi \"có ai rút đơn không\", \"đơn nào đã rút\", "
        "\"đơn nào bị từ chối\". Hỏi đơn đang chờ duyệt thì dùng get_pending_approvals; hỏi đơn của chính mình thì "
        "dùng get_my_leave_requests. Chỉ điền ngày khi người dùng nêu."
    ),
    schema={
        "type": "object",
        "properties": {
            "state": {"type": "string", "enum": [WITHDRAWN, APPROVED, REFUSED], "description": (
                "withdrawn: đã rút hoặc đã hủy; approved: đã duyệt; refused: bị từ chối.")},
            "date_from": {"type": "string", "format": "date", "description": "Ngày đầu khoảng cần xem, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối khoảng cần xem, YYYY-MM-DD."},
        },
        "required": ["state"],
    },
    group="hr_holidays.group_hr_holidays_responsible",
    exact_dates=False,
    direct_answer=True,
    fresh_dates=True,
    about_others=True,
)
def get_team_leave_requests(ctx, state, date_from=None, date_to=None):
    start = date.fromisoformat(date_from) if date_from else None
    end = date.fromisoformat(date_to) if date_to else None
    if start and end and end < start:
        raise LeaveCalculatorError("DATE_RANGE_INVERTED")
    found = ctx.approvals.team_requests(state, start, end, MAX_SEARCHED)
    if OTHER in ctx.session.people().names_replaced(ctx.question):
        found = [r for r in found if OTHER in People(others=(r.employee_name,)).names_replaced(ctx.question)]
        whose = "của người anh/chị hỏi"
    else:
        whose = "trong công ty" if ctx.session.has_group(HR_GROUP) else "của nhân viên anh/chị phụ trách"
    return {"answer": _answer(found, state, whose, _period(start, end))}


def _answer(requests, state, whose, period) -> str:
    if not requests:
        return f"Chưa có đơn nghỉ nào {whose} {STATE_NAMES[state]}{period}."
    count = f"{len(requests)} đơn nghỉ" if len(requests) <= MAX_LINES else f"{len(requests)} đơn nghỉ, mới nhất trước,"
    lines = [f"Có {count} {whose} {STATE_NAMES[state]}{period}:"]
    lines += [f"- {_describe(request)}" for request in requests[:MAX_LINES]]
    if len(requests) > MAX_LINES:
        lines.append(f"Còn {len(requests) - MAX_LINES} đơn nữa.")
    return "\n".join([*lines, LINKS[state]])


def _describe(request) -> str:
    days = f"{round(request.number_of_days, 2):g}".replace(".", ",")
    when = _period(request.date_from, request.date_to).strip()
    done = f"{request.done} ngày {request.done_on:%d/%m/%Y}"
    if request.done_by and request.done_by != request.employee_name:
        done += f" bởi {request.done_by}"
    return f"{request.employee_name}: {request.leave_type}, {when}, {days} ngày, {done}"


def _period(start, end) -> str:
    if start and end:
        return f" ngày {start:%d/%m/%Y}" if start == end else f" từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    if start:
        return f" từ {start:%d/%m/%Y}"
    return f" đến {end:%d/%m/%Y}" if end else ""
