"""Công cụ get_public_holidays: ngày lễ trong một khoảng ngày (HTA-63, SDS 5.4.2).

Truy vết: HTA-63 → REQ-FUNC-08, DEC-12 → SDS 5.4.1, 5.4.2 → T-FUNC-14.

Đọc ngày lễ bằng chính hàm của Odoo 19, ``hr.employee._get_public_holidays`` (``hr_holidays``,
``hr_employee.py``): ``resource.calendar.leaves`` chung của công ty, theo lịch làm việc của nhân
viên. Không tự liệt kê ngày lễ: Odoo là nguồn sự thật (AGENTS.md mục 1), dữ liệu ngày lễ Việt Nam
được nạp vào đó ở HTA-65. Nhân viên thường đọc được ngày lễ chung nhờ record rule
``resource_calendar_leaves_rule_group_user_create`` của module ``resource``, nên không cần ``sudo()``.

Khai ``check_dates=False``: đây là tra cứu, "tuần sau có lễ không" mà mô hình tra rộng hơn vài ngày
vẫn đúng ý, không cần hỏi lại người dùng như khi lập đơn (góp ý của Đô ở PR #38).
"""
from datetime import datetime, time

import pytz

from ..leave_calculator import ERROR_MESSAGES, LeaveCalculatorError, validate_request
from ..tool_registry import tool

RANGE_TOO_LONG_MESSAGE = "Khoảng ngày cần tra dài hơn một năm. Anh/chị chia nhỏ khoảng ngày giúp."


@tool(
    name="get_public_holidays",
    description=(
        "Liệt kê ngày lễ, ngày nghỉ chung của công ty trong khoảng ngày đã cho, theo lịch làm việc "
        "của chính người đang hỏi. Dùng khi người dùng hỏi về ngày lễ hoặc trước khi lập đơn nghỉ "
        "dài để biết ngày nào không bị trừ phép."
    ),
    schema={
        "type": "object",
        "properties": {
            "date_from": {"type": "string", "format": "date", "description": "Ngày bắt đầu, YYYY-MM-DD."},
            "date_to": {"type": "string", "format": "date", "description": "Ngày kết thúc, YYYY-MM-DD."},
        },
        "required": ["date_from", "date_to"],
    },
    check_dates=False,
)
def get_public_holidays(env, date_from, date_to):
    try:
        request = validate_request(date_from, date_to)
    except LeaveCalculatorError as exc:
        message = RANGE_TOO_LONG_MESSAGE if exc.code == "RANGE_TOO_LONG" else ERROR_MESSAGES.get(exc.code, "")
        return {"error": exc.code, "message": message}
    employee = env.user.employee_id
    if not employee:
        return {"error": "NO_EMPLOYEE"}

    # Ngày lễ lưu theo giờ UTC; quy ranh giới ngày theo múi giờ của nhân viên để 01/01 ở
    # Việt Nam (17:00 ngày 31/12 theo UTC) không bị rơi ra ngoài khoảng tra.
    tz = pytz.timezone(employee._get_tz() or "UTC")
    start = _to_utc(tz, datetime.combine(request.date_from, time.min))
    end = _to_utc(tz, datetime.combine(request.date_to, time.max))
    holidays = employee._get_public_holidays(start, end).sorted("date_from")
    return {"holidays": [{
        "name": holiday.name,
        "date_from": _local_date(tz, holiday.date_from),
        "date_to": _local_date(tz, holiday.date_to),
    } for holiday in holidays]}


def _to_utc(tz, local_naive):
    return tz.localize(local_naive).astimezone(pytz.utc).replace(tzinfo=None)


def _local_date(tz, utc_naive):
    return pytz.utc.localize(utc_naive).astimezone(tz).date().isoformat()
