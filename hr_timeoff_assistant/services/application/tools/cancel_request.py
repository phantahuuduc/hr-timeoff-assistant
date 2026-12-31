"""Công cụ cancel_leave_request: hiện thẻ để người dùng tự bấm rút đơn đang chờ duyệt (HTA-25, SDS 5.4.2).

Truy vết: HTA-25 → REQ-FUNC-07 (F-10), UC-04, BR-01, BR-02, DEC-09 → SDS 5.4.2, 7.4 → T-FUNC-10, T-FUNC-11.

Chỉ đọc. Đơn chỉ bị xóa ở ``chat/withdraw``, sau khi người dùng bấm **Xác nhận rút**.

Nhận cả khoảng ngày vì mô hình không biết số đơn: danh sách đơn có họ tên người duyệt nên không gửi cho nó
(DEC-16), còn người dùng thì nói "rút đơn ngày 20".
"""

from datetime import date

from ...domain.leave_request import WAITING_LEAVE_STATES, LeaveCalculatorError
from ..leave_card import describe_leave, withdraw_leave_action, withdraw_refusal
from ..tool_registry import tool

MAX_CHOICES = 10
WITHDRAW_REPLY = "Anh/chị xem lại đơn cần rút giúp rồi bấm xác nhận nếu đúng. Rút xong thì đơn bị xóa khỏi Odoo."
# "Thôi không nghỉ nữa" ngay sau khi hiện thẻ: thẻ chưa gửi thì chưa có đơn nào cả (HTA-72).
UNSENT_CARD_NOTE = "Thẻ anh/chị chưa bấm xác nhận thì chưa thành đơn, bấm Hủy trên thẻ hoặc bỏ qua là được."
LIST_LINK = "[Mở danh sách đơn của tôi](/odoo/time-off)"


@tool(
    name="cancel_leave_request",
    description=(
        "Rút (hủy) đơn nghỉ đang chờ duyệt của chính người đang hỏi: hiện thẻ để họ tự bấm xác nhận. Gọi ngay, không "
        "cần tra danh sách đơn trước. Điền số đơn khi người dùng nêu số, hoặc ngày nghỉ của đơn khi họ nêu ngày. Họ "
        "không nêu gì thì để trống, công cụ tự tìm và hỏi lại nếu có nhiều đơn."
    ),
    schema={
        "type": "object",
        "properties": {
            "leave_id": {"type": "integer", "minimum": 1, "maximum": 2147483647,
                         "description": "Số đơn người dùng nêu, ví dụ \"đơn số 12\"."},
            "date_from": {"type": "string", "format": "date", "description": (
                "Ngày đầu của khoảng có đơn cần rút, YYYY-MM-DD. Nêu một ngày thì hai ngày trùng nhau.")},
            "date_to": {"type": "string", "format": "date", "description": "Ngày cuối của khoảng đó, YYYY-MM-DD."},
        },
        "required": [],
    },
    requires_confirmation=True,
)
def cancel_leave_request(ctx, leave_id=None, date_from=None, date_to=None):
    today = ctx.session.today
    if leave_id is not None:
        request = ctx.leave.my_request(leave_id)
        if request is None:
            return _error(
                "LEAVE_NOT_FOUND", f"Tôi không tìm thấy đơn số {leave_id} trong các đơn của anh/chị. {LIST_LINK}")
        return _propose(request, today)

    start = date.fromisoformat(date_from or date_to) if date_from or date_to else None
    end = date.fromisoformat(date_to or date_from) if start else None
    if start and end < start:
        raise LeaveCalculatorError("DATE_RANGE_INVERTED")
    waiting = ctx.leave.my_requests(WAITING_LEAVE_STATES, start, end, MAX_CHOICES + 1)
    choices = [request for request in waiting if withdraw_refusal(request, today) is None]
    if len(choices) > 1:
        return _error("LEAVE_UNCLEAR", _ask_which(choices))
    if choices or waiting:
        return _propose((choices or waiting)[0], today)
    # Không còn đơn chờ: đơn đúng ngày đó đã duyệt thì nói rõ và đưa liên kết, thay vì chỉ nói "không có".
    approved = ctx.leave.my_requests(("validate",), start, end, 1) if start else []
    if approved:
        return _propose(approved[0], today)
    when = " trong khoảng ngày này" if start else ""
    return _error(
        "LEAVE_NOT_FOUND", f"Anh/chị không có đơn nào đang chờ duyệt{when} nên không có gì để rút. "
        f"{UNSENT_CARD_NOTE} {LIST_LINK}")


def _propose(request, today) -> dict:
    refusal = withdraw_refusal(request, today)
    if refusal:
        return _error("LEAVE_NOT_WITHDRAWABLE", refusal)
    return {"leave_id": request.id, "answer": WITHDRAW_REPLY, "pending_action": withdraw_leave_action(request)}


def _ask_which(choices) -> str:
    lines = ["Anh/chị có nhiều đơn đang chờ duyệt:"]
    lines += [f"- Đơn số {request.id}: {describe_leave(request)}" for request in choices[:MAX_CHOICES]]
    if len(choices) > MAX_CHOICES:
        lines.append(f"Còn đơn cũ hơn. {LIST_LINK}")
    lines.append("Anh/chị muốn rút đơn nào? Nhắn lại số đơn giúp tôi nhé.")
    return "\n".join(lines)


def _error(code: str, message: str) -> dict:
    return {"error": code, "message": message}
