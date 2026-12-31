"""Chuyển lịch lễ Việt Nam thành các dòng ngày nghỉ chung để nạp vào Odoo (HTA-65). Python thuần.

Truy vết: HTA-65 → REQ-LEAVE-03, BR-14, DEC-12 → SRS 1.2.1 (F-08), SDS 5.4.2 → T-FUNC-08.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from .leave_rules.vn_holidays import (
    PUBLIC_SECTOR_OVERRIDES,
    HolidayDay,
    HolidayPolicy,
    YearOverride,
    holiday_calendar,
    statutory_holidays,
)

COMPENSATORY_PREFIX = "Nghỉ bù "
YEARS_AHEAD = 2  # đơn xin nghỉ hiếm khi xa hơn; mỗi ngày hệ thống tự nạp thêm khi sang năm mới
_LONGEST_WEEKLY_REST = 3  # xa hơn thì không thể là cùng một đợt nghỉ, khỏi hỏi lịch
# Các phương án Nhà nước thường chọn. Ngày nào có trong mọi phương án thì chắc chắn được nghỉ dù chưa có thông báo.
_PLANS = tuple(YearOverride(tet_days_before=before, national_day_extra=extra)
               for before in (1, 2) for extra in ("after", "before"))


@dataclass(frozen=True)
class HolidayPeriod:
    name: str
    date_from: date
    date_to: date


def years_to_load(today: date) -> list[int]:
    return list(range(today.year, today.year + YEARS_AHEAD + 1))


def is_announced(year: int) -> bool:
    """Đã có thông báo lịch nghỉ của năm này chưa. Chưa có thì ngày đầu và cuối kỳ nghỉ Tết mới là dự đoán."""
    return year in PUBLIC_SECTOR_OVERRIDES


def known_holidays(year: int, weekly_rest_days: Collection[int]) -> list[HolidayDay]:
    """Ngày nghỉ chắc chắn của một năm. Đã có thông báo: đủ cả nghỉ bù. Chưa có: chỉ ngày mà phương án nào cũng nghỉ."""
    rest = frozenset(weekly_rest_days)
    if is_announced(year):
        return holiday_calendar(year, HolidayPolicy(weekly_rest_days=rest))
    calendars = [holiday_calendar(year, HolidayPolicy(rest, {**PUBLIC_SECTOR_OVERRIDES, year: plan}))
                 for plan in _PLANS]
    certain = set.intersection(*({holiday.day for holiday in calendar} for calendar in calendars))
    return [holiday for holiday in calendars[0] if holiday.day in certain]


def missing_holidays(date_from: date, date_to: date, *, today: date, weekly_rest_days: Collection[int],
                     on_calendar: Collection[date], loaded_years: Collection[int]) -> list[HolidayDay]:
    """Ngày lễ rơi vào ngày làm việc trong khoảng mà lịch công ty chưa có. Khác rỗng thì số ngày phép sẽ bị tính thừa.

    ``loaded_years``: năm đã nạp ít nhất một lần. Từ đó nhân sự được bỏ ngày nghỉ bù hay đổi ngày Tết theo phương án của
    công ty, còn ngày lễ luật định thì vẫn phải có. Không xét năm đã qua: hệ thống không nạp ngày lễ cho năm cũ."""
    found = []
    for year in range(max(date_from.year, today.year), date_to.year + 1):
        fixed = set.intersection(*(
            {h.day for h in statutory_holidays(year, HolidayPolicy(year_overrides={year: plan}))} for plan in _PLANS))
        found += [
            holiday for holiday in known_holidays(year, weekly_rest_days)
            if date_from <= holiday.day <= date_to and holiday.day not in on_calendar
            and holiday.day.weekday() not in weekly_rest_days and (year not in loaded_years or holiday.day in fixed)]
    return found


def not_loaded_message(missing: Iterable) -> str:
    """``missing``: ngày lễ có ``name`` và ``day`` hoặc ``date_from``. Chỉ nêu ba ngày đầu cho dễ đọc."""
    days = [f"{getattr(h, 'day', None) or h.date_from:%d/%m/%Y} ({h.name})" for h in missing]
    more = f" và {len(days) - 3} ngày khác" if len(days) > 3 else ""
    return (f"Lịch công ty chưa có ngày lễ {', '.join(days[:3])}{more}, nên tính lúc này sẽ trừ nhầm vào phép. Hệ "
            "thống nạp ngày lễ cho năm nay và hai năm tới. Anh/chị nhờ phòng Nhân sự mở Time Off → Configuration → "
            "Public Holidays, bấm \"Nạp ngày lễ Việt Nam\", rồi thử lại giúp nhé. Nếu luật đã "
            "đổi và ngày này không còn là ngày lễ, quản trị viên tắt \"Dùng bảng ngày lễ Việt Nam có sẵn\" trong "
            "Settings.")


def no_working_day_message(holidays: Iterable) -> str:
    """Khoảng nghỉ không có ngày làm việc nào. ``holidays``: ngày lễ trong khoảng đó, bỏ chú thích trong ngoặc."""
    names = ", ".join(dict.fromkeys(holiday.name.split(" (")[0] for holiday in holidays))
    if names:
        return f"Thời gian này anh/chị được nghỉ sẵn ({names}), không cần xin phép và không bị trừ phép."
    return "Khoảng ngày này chỉ có ngày nghỉ hằng tuần nên không cần xin phép. Anh/chị kiểm tra lại ngày giúp nhé."


def consecutive_periods(holidays: Iterable, is_free: Callable[[date, date], bool]) -> list[HolidayPeriod]:
    """Các đợt nghỉ liền nhau gồm nhiều dòng, như Tết và hai ngày nghỉ bù. Python gộp sẵn vì mô hình tự cộng có lúc sai.

    ``holidays``: ngày lễ có ``name``, ``date_from``, ``date_to``. ``is_free``: khoảng xen giữa hai ngày lễ chỉ có ngày
    nghỉ hằng tuần, như Chủ nhật 02/5 giữa lễ 01/5 và nghỉ bù 03/5. Đợt chỉ có một dòng thì bỏ, dòng đó đã đủ rõ."""
    groups: list[list] = []
    for holiday in sorted(holidays, key=lambda h: (h.date_from, h.date_to)):
        if groups and _touches(max(h.date_to for h in groups[-1]), holiday.date_from, is_free):
            groups[-1].append(holiday)
        else:
            groups.append([holiday])
    return [HolidayPeriod(
        ", ".join(dict.fromkeys(h.name.split(" (")[0].removeprefix(COMPENSATORY_PREFIX) for h in group)),
        group[0].date_from, max(h.date_to for h in group),
    ) for group in groups if len(group) > 1]


def year_totals(holidays: Iterable, first: date, last: date, today: date, *, builtin: bool = True) -> list[dict]:
    """Số ngày lễ và số ngày nghỉ bù của từng năm nằm trọn trong khoảng tra. Đếm theo ngày, không theo dòng: Tết là một
    dòng nhưng năm ngày, để mô hình tự đếm thì "năm 2027 nghỉ lễ mấy ngày" ra 11 thay vì 13.

    ``builtin``: lịch lấy từ bảng có sẵn. Nhân sự tự nhập lịch thì số ngày đã là số cuối cùng, không ghi chú gì."""
    totals = []
    for year in range(first.year, last.year + 1):
        if first > date(year, 1, 1) or last < date(year, 12, 31):
            continue
        days: dict[bool, set[date]] = {True: set(), False: set()}
        for holiday in holidays:
            for n in range((holiday.date_to - holiday.date_from).days + 1):
                day = holiday.date_from + timedelta(days=n)
                if day.year == year:
                    days[holiday.name.startswith(COMPENSATORY_PREFIX)].add(day)
        total = {"year": year, "holiday_days": len(days[False]), "compensatory_days": len(days[True] - days[False])}
        if builtin and year > today.year and not is_announced(year):
            total["note"] = (f"Nhà nước chưa thông báo lịch nghỉ năm {year}. Lịch mới có những ngày chắc chắn được "
                             "nghỉ, số ngày nghỉ Tết và Quốc khánh còn tăng.")
        totals.append(total)
    return totals


def _touches(end: date, start: date, is_free: Callable[[date, date], bool]) -> bool:
    first, last = end + timedelta(days=1), start - timedelta(days=1)
    return first > last or ((last - first).days < _LONGEST_WEEKLY_REST and is_free(first, last))


def holiday_periods(year: int, weekly_rest_days: Collection[int], loaded: Collection[date] = ()) -> list[HolidayPeriod]:
    """Ngày lễ và nghỉ bù của một năm, các ngày liền nhau cùng tên gộp thành một dòng.

    ``loaded``: ngày đã có trong lịch công ty, kể cả do nhân sự tự nhập. Bỏ qua để chạy lại không tạo trùng."""
    periods: list[HolidayPeriod] = []
    for holiday in known_holidays(year, weekly_rest_days):
        if holiday.day in loaded:
            continue
        last = periods[-1] if periods else None
        if last and last.name == holiday.name and last.date_to + timedelta(days=1) == holiday.day:
            periods[-1] = HolidayPeriod(last.name, last.date_from, holiday.day)
        else:
            periods.append(HolidayPeriod(holiday.name, holiday.day, holiday.day))
    return periods
