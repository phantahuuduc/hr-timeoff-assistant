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
_REASON = re.compile(r"(?<!\w)(?:vì|do|lý do|lí do|để)(?!\w)[^,.;\n]*")
_GREETING = re.compile(r"(?<!\w)chào buổi (?:sáng|trưa|chiều)(?!\w)")
# "chiều nay gửi giúp tôi đơn ...": buổi của việc nhờ trợ lý, không phải buổi xin nghỉ.
_ERRAND = re.compile(r"(?<!\w)(?:sáng|trưa|chiều) nay (?=(?:gửi|tạo|lập|làm|nộp|nhờ|giúp)(?!\w))")
_NOT_HALF = re.compile(r"(?<!\w)(?:không|chứ|đừng)(?!\w)[^,.;\n]{0,15}nửa (?:ngày|buổi)")
# "còn 4,5 ngày phép", "còn 8 giờ nghỉ bù": đang nói số dư. "trước 2 tiếng": đang nói thời điểm.
_BALANCE = re.compile(
    r"(?<!\w)(?:còn|dư|được cấp|đã nghỉ|đã dùng|trước|cách)(?!\w)\s*(?:lại\s*)?\d+(?:[.,]\d+)?\s*(?:ngày|tiếng|giờ)")
_HALF = re.compile(
    r"(?<!\w)(?:nửa (?:ngày|buổi)|½ ngày|\d+[.,]5 ngày|(?:ngày|hôm) rưỡi|một buổi)(?!\w)"
    r"|(?<!\w)(?<!ngày )1/2 ngày(?!\w)")
_CLOCK = r"\d{1,2}(?: ?(?:h|g|giờ)(?: ?\d{2})?(?!\w)|:\d{2}(?!\w))"
_HOURS = re.compile(
    r"(?<!\w)(?:\d+(?:[.,]\d+)?|nửa|một|hai|ba|bốn|vài) ?tiếng(?! (?:anh|việt|nhật|trung|hàn|pháp))(?!\w)"
    # Không nhận "nghỉ lúc 2 giờ": đó là thời điểm.
    r"|(?<!\w)nghỉ(?: (?!lúc|vào|từ|sau|đến|tới)[^\W\d]+){0,5} \d+(?:[.,]\d+)? ?giờ(?!\w)"
    rf"|(?<!\w)(?:từ|sau|đến|tới) {_CLOCK}"
    rf"|(?<![\w/]){_CLOCK} ?(?:-|–) ?\d{{1,2}}(?!\w*/)|(?<![\w/])\d{{1,2}} ?(?:-|–|đến|tới) ?{_CLOCK}")
_WHOLE = re.compile(r"(?<!\w)(?:cả|trọn|nguyên)(?: một)? ngày(?!\w)")
_PART = re.compile(
    r"(?<!\w)(?P<edge>từ |đến |tới |hết )?(?:hết )?(?P<buoi>buổi )?(?P<part>sáng|trưa|chiều)(?!\w)"
    r"(?P<day> (?:nay|mai|mốt|kia|hôm|ngày|thứ|t[2-7]|cn|chủ nhật|mùng|\d))?")

# Câu gõ không dấu thì thêm dấu cho những chữ mà các mẫu trên cần tới, để chỉ phải viết mỗi mẫu một lần.
_ACCENTS = {
    "nghi": "nghỉ", "nua": "nửa", "ngay": "ngày", "buoi": "buổi", "chieu": "chiều", "trua": "trưa", "tieng": "tiếng",
    "gio": "giờ", "tu": "từ", "den": "đến", "het": "hết", "va": "và", "ca": "cả", "tron": "trọn", "nguyen": "nguyên",
    "ruoi": "rưỡi", "mot": "một", "bon": "bốn", "vai": "vài", "khong": "không", "vi": "vì", "ly": "lý", "de": "để",
    "con": "còn", "lai": "lại", "truoc": "trước", "thu": "thứ", "hom": "hôm", "mung": "mùng", "luc": "lúc",
    "vao": "vào", "gui": "gửi", "tao": "tạo", "lap": "lập", "nho": "nhờ", "giup": "giúp", "chao": "chào",
}
# "sang mai" là buổi sáng, còn "sang năm", "đổi sang thứ hai" là chuyển sang.
_MORNING = re.compile(
    r"(?<!\w)(?<!doi )(?<!chuyen )(?<!qua )sang(?= (?:nay|mai|mot|kia|hom|ngay|thu|t[2-7]|cn|chu nhat|mung|\d)|\W*$)"
    r"|(?<=buoi )sang(?!\w)|(?<=ca )sang(?= va )")


def asks_for_partial_day(messages: Iterable[str], today: date) -> bool:
    """``messages``: các câu của người dùng, **mới trước cũ sau**.

    Câu gần nhất có nói tới buổi hoặc có nêu ngày là câu được tính: "sáng mai", rồi "thôi cả ngày" là nghỉ cả
    ngày; "sáng mai", rồi "phép năm" vẫn là nghỉ buổi sáng."""
    for message in messages:
        text = _with_accents(" ".join(unicodedata.normalize("NFC", message or "").lower().split()))
        for noise in (_REASON, _GREETING, _ERRAND, _NOT_HALF, _BALANCE):
            text = noise.sub(" ", text)
        text = " ".join(text.split())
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


def _with_accents(text: str) -> str:
    if not text.isascii():
        # Câu có dấu mà lẫn vài chữ không dấu: chỉ sửa những chữ không thể hiểu cách khác.
        return re.sub(r"(?<!\w)(?:buoi|chieu|trua|nua|tieng)(?!\w)", lambda m: _ACCENTS[m[0]], text)
    text = _MORNING.sub("sáng", text).replace("chu nhat", "chủ nhật").replace("chu khong", "chứ không")
    return re.sub(r"[a-z]+", lambda m: _ACCENTS.get(m[0], m[0]), text)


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
