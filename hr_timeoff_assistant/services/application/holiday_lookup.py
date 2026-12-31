"""Tra ngày lễ quanh một khoảng ngày, dùng chung cho công cụ ``get_public_holidays`` và lời dặn của ``ToolLoop``.

Truy vết: HTA-72 → REQ-FUNC-08, BR-07 → SDS 5.4.2, 5.4.3 → T-FUNC-14, T-INT-01.
"""

from __future__ import annotations

from datetime import date, timedelta

from ..domain.holiday_periods import consecutive_periods
from ..domain.leave_request import LeaveCalculatorError

NEARBY = timedelta(days=7)


def holidays_around(leave, first: date, last: date) -> tuple[list, list, list]:
    """Ngày lễ trong khoảng, ngày lễ gần đó, và các đợt nghỉ liền nhau. ``leave``: cổng ``LeavePort``.

    "Lễ 30/4 nghỉ mấy ngày": chỉ tra đúng 30/04 thì bỏ sót 01/05 và ngày nghỉ bù, nên tra rộng thêm một tuần."""
    holidays = leave.public_holidays(first, last)
    nearby = [h for h in leave.public_holidays(first - NEARBY, last + NEARBY) if h not in holidays]
    periods = consecutive_periods([*holidays, *nearby], lambda start, end: not leave.working_days(start, end))
    if holidays:
        # Tra cả năm 2027 thì 01/01/2028 chỉ là ngày gần đó, không cùng đợt: đưa vào là mô hình kể lẫn hai năm.
        periods = [p for p in periods if any(_inside(h, p) for h in holidays)]
        nearby = [h for h in nearby if any(_inside(h, p) for p in periods)]
    return holidays, nearby, periods


def holiday_check(leave):
    """Hàm cho biết một ngày có phải ngày lễ trong lịch công ty không, để cộng trừ ngày của đơn. Chỉ tra khi được hỏi,
    mỗi năm một lần. Chưa có hồ sơ nhân viên thì coi như không có ngày lễ: bước lập đơn sẽ báo."""
    years: dict[int, list] = {}

    def is_holiday(day: date) -> bool:
        if day.year not in years:
            try:
                years[day.year] = leave.public_holidays(date(day.year, 1, 1), date(day.year, 12, 31))
            except LeaveCalculatorError:
                years[day.year] = []
        return any(h.date_from <= day <= h.date_to for h in years[day.year])

    return is_holiday


def _inside(holiday, period) -> bool:
    return period.date_from <= holiday.date_from and holiday.date_to <= period.date_to
