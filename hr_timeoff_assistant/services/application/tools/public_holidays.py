"""Công cụ get_public_holidays: ngày lễ trong một khoảng ngày (HTA-63, SDS 5.4.2).

Truy vết: HTA-63 → REQ-FUNC-08, DEC-12 → SDS 5.4.1, 5.4.2 → T-FUNC-14.

Không tự liệt kê ngày lễ: Odoo là nguồn sự thật (AGENTS.md mục 1), dữ liệu ngày lễ Việt Nam được
nạp vào đó ở HTA-65. Công cụ chỉ kiểm tra khoảng ngày rồi hỏi cổng ``ctx.leave``; lời gọi
``hr.employee._get_public_holidays`` và việc quy múi giờ nằm ở ``adapters/odoo_leave.py`` (DEC-14).

Khai ``exact_dates=False`` (#40): đây là tra cứu, "tuần sau có lễ không" mà mô hình tra rộng hơn
vài ngày vẫn đúng ý, không cần hỏi lại người dùng như khi lập đơn.
"""

from datetime import timedelta

from ...domain.holiday_periods import consecutive_periods, not_loaded_message
from ...domain.leave_request import ERROR_MESSAGES, LeaveCalculatorError, validate_request
from ..tool_registry import tool

# Câu của domain nói về "khoảng nghỉ"; ở đây là khoảng tra ngày lễ.
RANGE_TOO_LONG_MESSAGE = "Khoảng ngày cần tra dài hơn một năm. Anh/chị chia nhỏ khoảng ngày giúp."

NEARBY = timedelta(days=7)


@tool(
    name="get_public_holidays",
    description=(
        "Liệt kê ngày lễ, ngày nghỉ chung của công ty trong khoảng ngày đã cho, theo lịch làm việc "
        "của chính người đang hỏi. Dùng khi người dùng hỏi về ngày lễ hoặc trước khi lập đơn nghỉ "
        "dài để biết ngày nào không bị trừ phép. Kèm ngày lễ và ngày nghỉ bù trong vòng một tuần trước sau "
        "(nearby_holidays): hỏi dịp lễ nghỉ mấy ngày thì tính cả những ngày này. consecutive_periods là các đợt "
        "nghỉ liền nhau đã tính sẵn, gồm cả nghỉ bù và ngày nghỉ hằng tuần xen giữa: có thì dùng đúng ngày và số ngày "
        "ở đó, không tự cộng. Người dùng chỉ nêu tên dịp lễ (Quốc khánh, Tết, Giỗ Tổ) thì tra cả năm đó, từ 01/01 "
        "đến 31/12."
    ),
    schema={
        "type": "object",
        "properties": {
            "date_from": {"type": "string", "format": "date", "description": "Ngày bắt đầu, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày kết thúc, YYYY-MM-DD."},
        },
        "required": ["date_from", "date_to"],
    },
    exact_dates=False,
    about_others=True,
)
def get_public_holidays(ctx, date_from, date_to):
    try:
        request = validate_request(date_from, date_to)
        # Thiếu mà trả danh sách rỗng thì trợ lý sẽ nói 01/01 là ngày làm việc bình thường.
        missing = ctx.leave.missing_holidays(request.date_from, request.date_to)
        if missing:
            return {"error": "HOLIDAYS_NOT_LOADED", "message": not_loaded_message(missing)}
        holidays = ctx.leave.public_holidays(request.date_from, request.date_to)
        # "Lễ 30/4 nghỉ mấy ngày": mô hình chỉ tra đúng 30/04 nên bỏ sót 01/05 và ngày nghỉ bù (HTA-65).
        nearby = [h for h in ctx.leave.public_holidays(request.date_from - NEARBY, request.date_to + NEARBY)
                  if h not in holidays]
        periods = consecutive_periods([*holidays, *nearby], lambda first, last: not ctx.leave.working_days(first, last))
    except LeaveCalculatorError as exc:
        message = RANGE_TOO_LONG_MESSAGE if exc.code == "RANGE_TOO_LONG" else ERROR_MESSAGES.get(exc.code, "")
        return {"error": exc.code, "message": message}
    found = {"holidays": _rows(holidays)}
    if nearby:
        found["nearby_holidays"] = _rows(nearby)
    if periods:
        found["consecutive_periods"] = [
            {**row, "days": (period.date_to - period.date_from).days + 1}
            for row, period in zip(_rows(periods), periods, strict=True)]
    return found


def _rows(holidays) -> list[dict]:
    return [{
        "name": h.name,
        "date_from": h.date_from.isoformat(),
        "date_to": h.date_to.isoformat(),
    } for h in holidays]
