"""Lịch ngày nghỉ lễ, Tết hưởng nguyên lương tại Việt Nam.

Căn cứ pháp lý (kiểm tra lại văn bản gốc trước khi phát hành):
- Bộ luật Lao động 2019, khoản 1 Điều 112: 11 ngày lễ, Tết.
- Nghị quyết 28/2026/QH16 (hiệu lực 01/7/2026): thêm Ngày Văn hóa Việt Nam 24/11.
- Luật 52/2026/QH16 sửa đổi Bộ luật Lao động (hiệu lực 01/3/2027): đưa 27/7 và
  24/11 vào khoản 1 Điều 112 -> 13 ngày.
- Bộ luật Lao động 2019, khoản 3 Điều 111: ngày nghỉ hằng tuần trùng ngày lễ
  thì được nghỉ bù vào ngày làm việc kế tiếp.

Ngày cụ thể của Tết Âm lịch và ngày thứ hai của Quốc khánh do Thủ tướng/Bộ Nội vụ
quyết định từng năm, doanh nghiệp được chọn phương án riêng. Vì vậy những điểm này
là THAM SỐ (YearOverride), không viết cứng.

Module chỉ dùng thư viện chuẩn để kiểm thử được mà không cần Odoo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable, Iterable

from .lunar_calendar import lunar_new_year, lunar_to_solar

# --- Loại ngày --------------------------------------------------------------
KIND_HOLIDAY = "holiday"            # ngày lễ, Tết theo luật
KIND_COMPENSATORY = "compensatory"  # nghỉ bù vì ngày lễ trùng ngày nghỉ hằng tuần
KIND_COMPANY_OFF = "company_off"    # ngày công ty cho nghỉ thêm/hoán đổi


@dataclass(frozen=True)
class HolidayDay:
    """Một ngày nghỉ hưởng nguyên lương, không trừ vào phép năm."""

    day: date
    name: str
    kind: str
    legal_basis: str

    def to_dict(self) -> dict:
        return {
            "date": self.day.isoformat(),
            "name": self.name,
            "kind": self.kind,
            "legal_basis": self.legal_basis,
        }


@dataclass(frozen=True)
class HolidayRule:
    """Một ngày lễ trong khoản 1 Điều 112 và khoảng thời gian nó có hiệu lực."""

    code: str
    name: str
    legal_basis: str
    effective_from: date
    # Hàm trả về danh sách ngày dương lịch của ngày lễ trong một năm
    resolver: Callable[[int, "YearOverride"], list[date]]


@dataclass(frozen=True)
class YearOverride:
    """Phương án nghỉ của một năm cụ thể (do Nhà nước hoặc công ty chọn).

    tet_days_before: số ngày nghỉ trước mùng 1 Tết (tổng luôn là 5 ngày luật định).
        1 -> nghỉ 30 Tết + mùng 1..4; 2 -> nghỉ 29, 30 Tết + mùng 1..3.
    national_day_extra: ngày thứ hai của Quốc khánh, "before" = 1/9, "after" = 3/9.
    extra_days_off: ngày công ty cho nghỉ thêm hoặc nghỉ hoán đổi (không trừ phép).
    extra_working_days: ngày đi làm bù (ví dụ thứ Bảy làm bù khi hoán đổi).
    """

    tet_days_before: int = 1
    national_day_extra: str = "after"
    extra_days_off: tuple[date, ...] = ()
    extra_working_days: tuple[date, ...] = ()
    source: str = "Phương án mặc định theo luật"

    def __post_init__(self) -> None:
        if not 0 <= self.tet_days_before <= 5:
            raise ValueError("tet_days_before phải trong khoảng 0..5")
        if self.national_day_extra not in ("before", "after"):
            raise ValueError('national_day_extra phải là "before" hoặc "after"')


# --- Cách xác định ngày của từng ngày lễ ------------------------------------
def _fixed(month: int, day: int) -> Callable[[int, YearOverride], list[date]]:
    return lambda year, _ov: [date(year, month, day)]


def _tet(year: int, ov: YearOverride) -> list[date]:
    first_day = lunar_new_year(year)
    start = first_day - timedelta(days=ov.tet_days_before)
    return [start + timedelta(days=i) for i in range(5)]


def _hung_kings(year: int, _ov: YearOverride) -> list[date]:
    return [lunar_to_solar(10, 3, year)]


def _national_day(year: int, ov: YearOverride) -> list[date]:
    second = date(year, 9, 1) if ov.national_day_extra == "before" else date(year, 9, 3)
    return sorted([date(year, 9, 2), second])


_BLLD_112 = "Khoản 1 Điều 112 Bộ luật Lao động 2019"
_NQ_28 = "Nghị quyết 28/2026/QH16 (hiệu lực 01/7/2026)"
_LUAT_52 = "Luật 52/2026/QH16 sửa đổi Bộ luật Lao động (hiệu lực 01/3/2027)"

HOLIDAY_RULES: tuple[HolidayRule, ...] = (
    HolidayRule("new_year", "Tết Dương lịch", _BLLD_112, date(2021, 1, 1), _fixed(1, 1)),
    HolidayRule("tet", "Tết Âm lịch", _BLLD_112, date(2021, 1, 1), _tet),
    HolidayRule("hung_kings", "Giỗ Tổ Hùng Vương (10/3 âm lịch)", _BLLD_112, date(2021, 1, 1), _hung_kings),
    HolidayRule("reunification", "Ngày Chiến thắng 30/4", _BLLD_112, date(2021, 1, 1), _fixed(4, 30)),
    HolidayRule("labour_day", "Ngày Quốc tế Lao động 1/5", _BLLD_112, date(2021, 1, 1), _fixed(5, 1)),
    HolidayRule("national_day", "Quốc khánh 2/9", _BLLD_112, date(2021, 1, 1), _national_day),
    HolidayRule("martyrs_day", "Ngày Tổ quốc tri ân, Thương binh liệt sĩ 27/7", _LUAT_52,
                date(2027, 3, 1), _fixed(7, 27)),
    HolidayRule("culture_day", "Ngày Văn hóa Việt Nam 24/11", _NQ_28, date(2026, 7, 1), _fixed(11, 24)),
)

# Phương án của khu vực nhà nước đã công bố. Doanh nghiệp tư nhân có thể chọn khác,
# khi đó truyền YearOverride riêng vào HolidayPolicy.
# 2027: Thông báo 11483/TB-BNV ngày 09/10/2026 — Tết nghỉ 04/02 đến 10/02/2027
# (2 ngày trước Tết + 3 ngày sau Tết, cộng nghỉ bù thứ Bảy/Chủ nhật), Quốc khánh 02-03/9.
# CẦN ĐỐI CHIẾU văn bản gốc trên moha.gov.vn trước khi dùng thật.
PUBLIC_SECTOR_OVERRIDES: dict[int, YearOverride] = {
    2027: YearOverride(
        tet_days_before=2,
        national_day_extra="after",
        source="Thông báo 11483/TB-BNV ngày 09/10/2026 (khu vực nhà nước)",
    ),
}


@dataclass(frozen=True)
class HolidayPolicy:
    """Chính sách ngày nghỉ của một công ty.

    weekly_rest_days: ngày nghỉ hằng tuần theo datetime.weekday() (0 = thứ Hai,
        5 = thứ Bảy, 6 = Chủ nhật). Mặc định nghỉ thứ Bảy và Chủ nhật.
    year_overrides: phương án nghỉ riêng từng năm; năm không có thì dùng mặc định.
    """

    weekly_rest_days: frozenset[int] = frozenset({5, 6})
    year_overrides: dict[int, YearOverride] = field(
        default_factory=lambda: dict(PUBLIC_SECTOR_OVERRIDES)
    )

    def override_for(self, year: int) -> YearOverride:
        return self.year_overrides.get(year, YearOverride())

    def is_weekly_rest(self, day: date) -> bool:
        return day.weekday() in self.weekly_rest_days


def statutory_holidays(year: int, policy: HolidayPolicy | None = None) -> list[HolidayDay]:
    """Các ngày lễ, Tết luật định rơi vào năm dương lịch `year` (chưa gồm nghỉ bù)."""
    policy = policy or HolidayPolicy()
    ov = policy.override_for(year)
    result: list[HolidayDay] = []
    for rule in HOLIDAY_RULES:
        for day in rule.resolver(year, ov):
            if day >= rule.effective_from:
                result.append(HolidayDay(day, rule.name, KIND_HOLIDAY, rule.legal_basis))
    result.sort(key=lambda h: h.day)
    return result


def holiday_calendar(year: int, policy: HolidayPolicy | None = None) -> list[HolidayDay]:
    """Toàn bộ ngày nghỉ không trừ phép của năm: ngày lễ + nghỉ bù + nghỉ công ty.

    Quy tắc nghỉ bù (khoản 3 Điều 111): ngày lễ trùng ngày nghỉ hằng tuần thì nghỉ bù
    vào ngày làm việc kế tiếp — tức ngày đầu tiên sau đó không phải ngày nghỉ hằng
    tuần, không phải ngày lễ và chưa được dùng làm nghỉ bù.

    Có tính cả ngày lễ cuối năm trước để nghỉ bù tràn sang đầu năm nay không bị sót.
    """
    policy = policy or HolidayPolicy()
    days: dict[date, HolidayDay] = {}
    for y in (year - 1, year):
        for h in _calendar_without_spill(y, policy):
            days.setdefault(h.day, h)
    return sorted((h for h in days.values() if h.day.year == year), key=lambda h: h.day)


def _calendar_without_spill(year: int, policy: HolidayPolicy) -> list[HolidayDay]:
    ov = policy.override_for(year)
    holidays = statutory_holidays(year, policy)
    taken: set[date] = {h.day for h in holidays}
    working_overrides = set(ov.extra_working_days)
    result = list(holidays)

    def is_off(d: date) -> bool:
        return d in taken or (policy.is_weekly_rest(d) and d not in working_overrides)

    for h in holidays:
        if policy.is_weekly_rest(h.day) and h.day not in working_overrides:
            candidate = h.day + timedelta(days=1)
            while is_off(candidate):
                candidate += timedelta(days=1)
            taken.add(candidate)
            result.append(
                HolidayDay(
                    candidate,
                    f"Nghỉ bù {h.name} ({h.day.strftime('%d/%m/%Y')} trùng ngày nghỉ hằng tuần)",
                    KIND_COMPENSATORY,
                    "Khoản 3 Điều 111 Bộ luật Lao động 2019",
                )
            )

    for d in ov.extra_days_off:
        if d not in taken:
            taken.add(d)
            result.append(HolidayDay(d, "Nghỉ theo phương án của công ty", KIND_COMPANY_OFF, ov.source))

    result.sort(key=lambda h: h.day)
    return result


def holidays_between(
    date_from: date, date_to: date, policy: HolidayPolicy | None = None
) -> dict[date, HolidayDay]:
    """Bản đồ ngày -> ngày nghỉ không trừ phép, trong đoạn [date_from, date_to]."""
    policy = policy or HolidayPolicy()
    out: dict[date, HolidayDay] = {}
    for year in range(date_from.year, date_to.year + 1):
        for h in holiday_calendar(year, policy):
            if date_from <= h.day <= date_to:
                out[h.day] = h
    return out


def extra_working_days(years: Iterable[int], policy: HolidayPolicy) -> set[date]:
    out: set[date] = set()
    for y in years:
        out.update(policy.override_for(y).extra_working_days)
    return out
