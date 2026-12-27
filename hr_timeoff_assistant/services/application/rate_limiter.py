"""Công tắc và hạn mức lượt hỏi theo cửa sổ trượt một giờ (HTA-07; REQ-CORE-05; SDS 7.1, 7.4.2)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..ports.usage import UsageMeter

WINDOW = timedelta(hours=1)


@dataclass(frozen=True)
class ChatLimits:
    """Giá trị quản trị viên đặt trong Settings."""

    enabled: bool = True
    per_hour: int = 60


def retry_time(meter: UsageMeter, now: datetime, per_hour: int) -> datetime | None:
    """None là còn lượt. Hết lượt thì trả thời điểm được hỏi lại."""
    times = meter.question_times(now - WINDOW, per_hour)
    if len(times) < per_hour:
        return None
    # Câu cũ nhất trong ``per_hour`` câu gần nhất rời cửa sổ thì có lại một lượt.
    return (times[-1] + WINDOW).astimezone(now.tzinfo)


def limited_reply(now: datetime, retry_at: datetime) -> tuple[str, int]:
    """Trả ``(câu tiếng Việt, số giây phải chờ)``, làm tròn lên để không mời hỏi lại quá sớm."""
    seconds = max(1, math.ceil((retry_at - now).total_seconds()))
    shown = retry_at
    if shown.second or shown.microsecond:
        shown = shown.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return (f"Anh/chị đã hỏi khá nhiều trong giờ qua. Vui lòng hỏi lại lúc {shown:%H:%M} "
            f"(khoảng {math.ceil(seconds / 60)} phút nữa)."), seconds
