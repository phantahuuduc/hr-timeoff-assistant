"""Nhận ra yêu cầu nghỉ nửa ngày hoặc theo giờ (HTA-82). Python thuần, không biết gì về Odoo.

Truy vết: HTA-82 → REQ-FUNC-04, BR-06 → SRS 1.2.1 (Điểm cần nhóm chốt), SDS 5.4.3 → T-FUNC-03.

Đơn nửa ngày và theo giờ nằm ngoài MVP. Công cụ lập đơn chỉ nhận ngày, nên bỏ qua chữ "nửa ngày" thì đơn ra trọn
ngày và trừ nhầm phép. ``date_normalizer`` chỉ gắn buổi khi chữ buổi đứng sát cụm ngày ("sáng mai"), không gắn
được "sáng thứ Sáu 22/01", nên ở đây đọc lại từ chữ người dùng.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from datetime import date

from .date_normalizer import normalize_dates

# "vì sáng thứ Sáu con thi": buổi nằm trong lý do, không phải buổi xin nghỉ.
_REASON = re.compile(r"(?<!\w)(?:vì|lý do|lí do|để)(?!\w)[^,.;\n]*")
_NOT_HALF = re.compile(r"(?<!\w)(?:không|chứ|đừng)(?!\w)[^,.;\n]{0,15}(?:nửa|nua) (?:ngày|ngay|buổi|buoi)")
_GREETING = re.compile(r"(?<!\w)chào buổi (?:sáng|trưa|chiều)(?!\w)")
# "còn 4,5 ngày phép": đang nói số dư.
_BALANCE = re.compile(r"(?<!\w)(?:còn|dư|được cấp|đã nghỉ|đã dùng)(?!\w)\s*(?:lại\s*)?\d+(?:[.,]\d+)?\s*ngày")
_HALF = re.compile(
    r"(?<!\w)(?:(?:nửa|nua) (?:ngày|ngay|buổi|buoi)|½ ngày|\d+[.,]5 ngày|(?:ngày|hôm) rưỡi|một buổi)(?!\w)"
    r"|(?<!\w)(?<!ngày )1/2 ngày(?!\w)")
_HOURS = re.compile(r"(?<!\w)nghỉ(?: phép)?(?: khoảng)? \d+(?:[.,]\d+)? ?(?:tiếng|giờ)(?!\w)")
_WHOLE = re.compile(r"(?<!\w)(?:cả|trọn|nguyên)(?: một)? ngày(?!\w)")
_PART = re.compile(
    r"(?<!\w)(?P<edge>từ |đến |tới |hết )?(?:hết )?(?P<buoi>buổi )?(?P<part>sáng|trưa|chiều)(?!\w)"
    r"(?P<day> (?:nay|mai|mốt|kia|hôm|ngày|thứ|chủ nhật|mùng|\d))?")


def asks_for_partial_day(messages: Iterable[str], today: date) -> bool:
    """``messages``: các câu của người dùng, **mới trước cũ sau**.

    Câu gần nhất có nói tới buổi hoặc có nêu ngày là câu được tính: "sáng mai", rồi "thôi cả ngày" là nghỉ cả
    ngày; "sáng mai", rồi "phép năm" vẫn là nghỉ buổi sáng."""
    for message in messages:
        text = " ".join(unicodedata.normalize("NFC", message or "").lower().split())
        for noise in (_REASON, _GREETING, _NOT_HALF, _BALANCE):
            text = noise.sub(" ", text)
        if _HALF.search(text) or _HOURS.search(text):
            return True
        if _WHOLE.search(text):
            return False
        parts = _parts(text)
        if parts:
            return _is_partial(parts)
        if normalize_dates(text, today).mentions:
            return False
    return False


def _parts(text: str) -> list[tuple[str, str]]:
    """Các buổi có gắn với việc nghỉ, kèm chữ đứng trước ("từ", "đến")."""
    found = []
    for match in _PART.finditer(text):
        before = text[:match.start()].rstrip()
        linked = match["day"] or match["buoi"] or match["edge"] or before.endswith(("nghỉ", "và", "cả"))
        if linked:
            found.append(((match["edge"] or "").strip(), match["part"]))
    return found


def _is_partial(parts: list[tuple[str, str]]) -> bool:
    names = [name for _edge, name in parts]
    if names[0] == "sáng" and names[-1] == "chiều":  # "từ sáng thứ Hai đến chiều thứ Tư", "cả sáng và chiều"
        return False
    if len(parts) == 1:
        return parts[0] not in {("từ", "sáng"), ("đến", "chiều"), ("tới", "chiều"), ("hết", "chiều")}
    return True
