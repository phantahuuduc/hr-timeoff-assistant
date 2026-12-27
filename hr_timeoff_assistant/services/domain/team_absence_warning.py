"""Khi nào coi là quá nhiều người cùng phòng nghỉ một ngày, và câu cảnh báo (HTA-74).

Truy vết: HTA-74 → REQ-LEAVE-05 (F-11), UC-05, BR-08, DEC-19 → SDS 3.3.8 → T-LEAVE-03.

Chỉ có ngày và con số: không tên, không loại phép, không lý do của ai (BR-08).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from html import escape

DEFAULT_PERCENT = 30
# Một người nghỉ thì chưa phải "nhiều người cùng nghỉ". Thiếu điều kiện này, phòng từ ba người trở xuống
# bị cảnh báo ở mọi đơn, vì một người đã là 33% quân số.
MIN_PEOPLE = 2
MAX_DAYS_SHOWN = 5
WARNING_MARKER = "[Cảnh báo nhiều người cùng nghỉ]"


@dataclass(frozen=True)
class TeamLoad:
    """Số người nghỉ từng ngày làm việc của đơn, đã gồm người xin nghỉ, trên quân số phòng ban."""

    headcount: int = 0
    off_by_day: Mapping[date, int] = field(default_factory=dict)


def crowded_days(load: TeamLoad, percent: int) -> list[tuple[date, int]]:
    """Những ngày có số người nghỉ **vượt** ngưỡng. Đúng bằng ngưỡng thì chưa vượt."""
    return [(day, off) for day, off in sorted(load.off_by_day.items())
            if off >= MIN_PEOPLE and off * 100 > percent * load.headcount]


def warning_text(load: TeamLoad, percent: int) -> str:
    """Câu cảnh báo cho người duyệt; chuỗi rỗng khi không ngày nào vượt ngưỡng."""
    days = crowded_days(load, percent)
    if not days:
        return ""
    shown = "; ".join(
        f"{day:%d/%m/%Y} có {off}/{load.headcount} người ({_percent(off, load.headcount)})"
        for day, off in days[:MAX_DAYS_SHOWN])
    if len(days) > MAX_DAYS_SHOWN:
        shown += f"; và {len(days) - MAX_DAYS_SHOWN} ngày khác"
    return (f"Nhiều người cùng phòng nghỉ một ngày, tính cả đơn này và các đơn đang chờ duyệt: {shown}. "
            f"Ngưỡng cảnh báo: {percent}% quân số.")


def warning_html(text: str) -> str:
    return f"<p><strong>{escape(WARNING_MARKER)}</strong></p><p>{escape(text)}</p>"


def _percent(off: int, headcount: int) -> str:
    return f"{round(off * 100 / headcount, 1):g}%".replace(".", ",")
