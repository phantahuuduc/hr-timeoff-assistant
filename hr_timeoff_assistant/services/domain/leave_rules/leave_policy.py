"""Rule tích lũy phép năm và tính số ngày phép bị trừ của một đơn nghỉ.

Rule nghiệp vụ (BR-07, BR-13 trong tài liệu docs/business/rule-ngay-le-va-phep-nam.md):
1. Mỗi tháng làm việc đủ, nhân viên được cộng 1 ngày phép (tối đa 12 ngày/năm,
   khớp khoản 1 Điều 113 Bộ luật Lao động 2019). Phép tích lũy dồn lại nếu chưa nghỉ.
2. Một ngày trong đơn nghỉ CHỈ bị trừ phép khi đó là ngày làm việc.
   Không trừ phép: ngày lễ, Tết luật định; ngày nghỉ bù; ngày công ty cho nghỉ;
   ngày nghỉ hằng tuần.
3. Mọi con số do code tính, mô hình ngôn ngữ chỉ diễn đạt lại kết quả.

Chỉ xử lý đơn vị NGÀY TRỌN; nghỉ nửa ngày/theo giờ nằm ngoài phạm vi phiên bản này.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .vn_holidays import HolidayPolicy, extra_working_days, holidays_between

# Phân loại từng ngày trong đơn nghỉ
DAY_WORKING = "working"            # ngày làm việc -> trừ phép
DAY_WEEKLY_REST = "weekly_rest"    # ngày nghỉ hằng tuần -> không trừ
# Các loại ngày lễ lấy theo HolidayDay.kind: holiday / compensatory / company_off

MAX_REQUEST_DAYS = 90  # chặn đơn dài bất thường (thường do mô hình hiểu sai năm)


@dataclass(frozen=True)
class AccrualPolicy:
    """Chính sách cộng phép của công ty."""

    days_per_month: float = 1.0
    annual_cap: float = 12.0
    # True: phép tháng được cộng ngay ngày đầu tháng; False: cộng khi làm đủ tháng.
    credit_at_month_start: bool = False


@dataclass(frozen=True)
class EmployeeLeaveContext:
    """Dữ liệu nhân viên do SERVER lấy từ Odoo theo env.user — không lấy từ mô hình."""

    hire_date: date
    taken_days: float = 0.0           # phép năm đã dùng (đơn đã duyệt) trong năm
    pending_days: float = 0.0         # phép năm đang chờ duyệt trong năm
    carried_over_days: float = 0.0    # phép năm trước được chuyển sang (nếu công ty cho)


def full_months_between(start: date, end: date) -> int:
    """Số tháng làm việc trọn vẹn từ `start` đến hết ngày `end`.

    15/03 -> 14/04: 1 tháng (đã làm đủ từ 15/3 đến hết 14/4).
    31/01 -> 27/02: 0 tháng; 31/01 -> 28/02: 1 tháng (tháng 2 hết ngày).
    """
    if end < start:
        return 0
    # Đổi sang mốc "độc quyền" stop = end + 1 ngày rồi đếm số mốc tháng đã qua.
    stop = end + timedelta(days=1)
    months = (stop.year - start.year) * 12 + stop.month - start.month
    if stop.day < start.day:
        months -= 1
    return max(months, 0)


def accrued_days(
    as_of: date, hire_date: date, policy: AccrualPolicy | None = None
) -> float:
    """Số ngày phép năm đã tích lũy trong năm của `as_of`, tính đến hết ngày `as_of`."""
    policy = policy or AccrualPolicy()
    if as_of < hire_date:
        return 0.0
    period_start = max(date(as_of.year, 1, 1), hire_date)
    if policy.credit_at_month_start:
        months = (as_of.year - period_start.year) * 12 + as_of.month - period_start.month + 1
    else:
        months = full_months_between(period_start, as_of)
    return min(months * policy.days_per_month, policy.annual_cap)


@dataclass
class DayBreakdown:
    day: date
    category: str
    deducted: bool
    label: str

    def to_dict(self) -> dict:
        return {
            "date": self.day.isoformat(),
            "weekday": _WEEKDAY_VI[self.day.weekday()],
            "category": self.category,
            "deducted": self.deducted,
            "label": self.label,
        }


_WEEKDAY_VI = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật")


@dataclass
class LeaveEvaluation:
    date_from: date
    date_to: date
    calendar_days: int
    deducted_days: float
    non_deducted_days: int
    days: list[DayBreakdown]
    accrued: float
    available_before: float
    available_after: float
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        holidays = [d.to_dict() for d in self.days if d.category not in (DAY_WORKING, DAY_WEEKLY_REST)]
        return {
            "date_from": self.date_from.isoformat(),
            "date_to": self.date_to.isoformat(),
            "calendar_days": self.calendar_days,
            "deducted_days": self.deducted_days,
            "non_deducted_days": self.non_deducted_days,
            "holidays_in_range": holidays,
            "days": [d.to_dict() for d in self.days],
            "balance": {
                "accrued_this_year": self.accrued,
                "available_before": self.available_before,
                "available_after": self.available_after,
            },
            "warnings": self.warnings,
        }


def classify_days(
    date_from: date, date_to: date, holiday_policy: HolidayPolicy | None = None
) -> list[DayBreakdown]:
    """Phân loại từng ngày trong [date_from, date_to]: ngày nào trừ phép, ngày nào không."""
    holiday_policy = holiday_policy or HolidayPolicy()
    off_days = holidays_between(date_from, date_to, holiday_policy)
    working_overrides = extra_working_days(range(date_from.year, date_to.year + 1), holiday_policy)
    result: list[DayBreakdown] = []
    d = date_from
    while d <= date_to:
        if d in off_days:
            h = off_days[d]
            result.append(DayBreakdown(d, h.kind, False, h.name))
        elif holiday_policy.is_weekly_rest(d) and d not in working_overrides:
            result.append(DayBreakdown(d, DAY_WEEKLY_REST, False, "Ngày nghỉ hằng tuần"))
        else:
            label = "Ngày đi làm bù" if d in working_overrides else "Ngày làm việc"
            result.append(DayBreakdown(d, DAY_WORKING, True, label))
        d += timedelta(days=1)
    return result


def evaluate_leave_request(
    date_from: date,
    date_to: date,
    employee: EmployeeLeaveContext,
    as_of: date,
    holiday_policy: HolidayPolicy | None = None,
    accrual_policy: AccrualPolicy | None = None,
) -> LeaveEvaluation:
    """Tính một đơn nghỉ phép năm: số ngày bị trừ, số dư trước/sau, cảnh báo.

    Số dư khả dụng = phép tích lũy đến `as_of` + phép chuyển sang
                     - phép đã dùng - phép đang chờ duyệt.
    Không cộng trước phép của các tháng tương lai (cách tính thận trọng).
    """
    if date_to < date_from:
        raise ValueError("Ngày kết thúc phải sau hoặc bằng ngày bắt đầu")
    calendar_days = (date_to - date_from).days + 1
    if calendar_days > MAX_REQUEST_DAYS:
        raise ValueError(f"Đơn nghỉ dài quá {MAX_REQUEST_DAYS} ngày, cần kiểm tra lại")

    days = classify_days(date_from, date_to, holiday_policy)
    deducted = float(sum(1 for d in days if d.deducted))
    accrued = accrued_days(as_of, employee.hire_date, accrual_policy)
    available = accrued + employee.carried_over_days - employee.taken_days - employee.pending_days
    after = available - deducted

    warnings: list[str] = []
    if date_from < as_of:
        warnings.append("Ngày bắt đầu nằm trong quá khứ.")
    if date_from.year != as_of.year or date_to.year != as_of.year:
        warnings.append(
            "Đơn nghỉ có ngày thuộc năm khác năm hiện tại; số dư chỉ tính theo năm hiện tại, "
            "cần HR xác nhận cách chuyển phép."
        )
    if deducted == 0:
        warnings.append("Toàn bộ khoảng ngày là ngày nghỉ, không cần dùng phép năm.")
    if after < 0:
        warnings.append(
            f"Đơn cần {deducted:g} ngày phép nhưng chỉ còn {available:g} ngày; "
            f"thiếu {-after:g} ngày."
        )

    return LeaveEvaluation(
        date_from=date_from,
        date_to=date_to,
        calendar_days=calendar_days,
        deducted_days=deducted,
        non_deducted_days=calendar_days - int(deducted),
        days=days,
        accrued=accrued,
        available_before=available,
        available_after=after,
        warnings=warnings,
    )
