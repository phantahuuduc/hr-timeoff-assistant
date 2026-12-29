"""Công cụ get_pending_approvals: đơn đang chờ người hỏi duyệt (HTA-26, SDS 5.4.2).

Truy vết: HTA-26 → REQ-APPR-02, REQ-APPR-03 (F-12), BR-01, DEC-10, DEC-16 → SDS 5.4.2, 5.5 → T-APPR-01, T-SEC-06.

Quản lý được xem họ tên cấp dưới, nhưng họ tên không được gửi ra dịch vụ AI, nên công cụ khai
``direct_answer=True`` và tự soạn câu trả lời (DEC-16).

Trợ lý không duyệt hay từ chối thay ai: câu trả lời chỉ kèm liên kết để quản lý tự mở đơn trong Odoo (BR-01).
"""

from ..tool_registry import tool

MAX_LINES = 10  # mỗi đơn hai dòng, khung chat hẹp
LIST_LINK = "[Mở danh sách đơn chờ duyệt](/odoo/time-off-approval)"
DECIDE_IN_ODOO = (
    "Tôi không duyệt hay từ chối thay anh/chị được, vì quyết định này thuộc về người duyệt. "
    "Anh/chị mở đơn rồi bấm duyệt hoặc từ chối trong Odoo.")


@tool(
    name="get_pending_approvals",
    description=(
        "Liệt kê các đơn nghỉ của nhân viên đang chờ người đang hỏi duyệt, kèm liên kết mở từng đơn. Người dùng nhờ "
        "duyệt hoặc từ chối đơn (\"duyệt giúp tôi\", \"duyệt hết đi\") thì cũng gọi ngay công cụ này, đừng trả lời là "
        "chưa hỗ trợ: kết quả đã có liên kết và lời giải thích để họ tự bấm duyệt. Hỏi về đơn của một nhân viên (\"tóm "
        "tắt đơn của An\", \"có nên duyệt đơn của An không\") hay đơn chờ duyệt của phòng, của công ty thì cũng gọi. "
        "Không dùng để xem đơn của chính người hỏi."
    ),
    schema={"type": "object", "properties": {}, "required": []},
    group="hr_holidays.group_hr_holidays_responsible",
    direct_answer=True,
    about_others=True,
)
def get_pending_approvals(ctx):
    return {"answer": _answer(ctx.approvals.pending(), ctx.session.today)}


def _answer(requests, today) -> str:
    if not requests:
        return "Hiện không có đơn nghỉ nào đang chờ anh/chị duyệt."
    lines = [f"Có {len(requests)} đơn nghỉ đang chờ anh/chị duyệt:"]
    for request in requests[:MAX_LINES]:
        lines += [f"- {_describe(request, today)}", f"  [Mở đơn]({request.url})"]
    if len(requests) > MAX_LINES:
        lines.append(f"Còn {len(requests) - MAX_LINES} đơn nữa. {LIST_LINK}")
    return "\n".join([*lines, "", DECIDE_IN_ODOO])


def _describe(request, today) -> str:
    start, end = request.date_from, request.date_to
    when = f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    days = f"{round(request.number_of_days, 2):g}".replace(".", ",")
    waited = (today - request.requested_on).days
    parts = [request.leave_type, when, f"{days} ngày", f"đã chờ {waited} ngày" if waited > 0 else "gửi hôm nay"]
    if request.second_approval:
        parts.append("chờ duyệt lần hai")
    return f"{request.employee_name}: {', '.join(parts)}"
