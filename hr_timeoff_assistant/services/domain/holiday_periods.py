"""Chuyển lịch lễ Việt Nam thành các dòng ngày nghỉ chung để nạp vào Odoo (HTA-65). Python thuần.

Truy vết: HTA-65 → REQ-LEAVE-03, BR-14, DEC-12 → SRS 1.2.1 (F-08), SDS 5.4.2 → T-FUNC-08.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta

from .leave_rules.vn_holidays import PUBLIC_SECTOR_OVERRIDES, HolidayPolicy, holiday_calendar


@dataclass(frozen=True)
class HolidayPeriod:
    name: str
    date_from: date
    date_to: date


def announced_years(today: date) -> list[int]:
    """Các năm từ năm nay đã có thông báo lịch nghỉ. Năm chưa có thì Tết và Quốc khánh mới là dự đoán: không nạp."""
    return sorted(year for year in PUBLIC_SECTOR_OVERRIDES if year >= today.year)


def holiday_periods(year: int, weekly_rest_days: Collection[int], loaded: Collection[date] = ()) -> list[HolidayPeriod]:
    """Ngày lễ và nghỉ bù của một năm, các ngày liền nhau cùng tên gộp thành một dòng.

    ``loaded``: ngày đã có trong lịch công ty, kể cả do nhân sự tự nhập. Bỏ qua để chạy lại không tạo trùng."""
    policy = HolidayPolicy(weekly_rest_days=frozenset(weekly_rest_days))
    periods: list[HolidayPeriod] = []
    for holiday in holiday_calendar(year, policy):
        if holiday.day in loaded:
            continue
        last = periods[-1] if periods else None
        if last and last.name == holiday.name and last.date_to + timedelta(days=1) == holiday.day:
            periods[-1] = HolidayPeriod(last.name, last.date_from, holiday.day)
        else:
            periods.append(HolidayPeriod(holiday.name, holiday.day, holiday.day))
    return periods
