"""Hiểu lời sửa đơn đang nói: "giảm bớt 1 ngày", "bỏ ngày 08/01", "tạo lại đơn vừa hủy". Python thuần.

Truy vết: HTA-72 → REQ-CHAT-04, REQ-FUNC-04 → SDS 5.4.3, 5.6 → T-CHAT-04.

Demo cho mentor ngày 31/12/2026: "tạo lại đơn vừa hủy, giảm bớt 1 ngày". Mô hình tính đúng 04/01 đến 07/01, còn phần
chuẩn hóa ngày vẫn giữ 04/01 đến 08/01 nên hỏi lại, "đúng" cũng hỏi lại, mãi không ra. Vì vậy phép cộng trừ ngày phải
do Python làm, như mọi phép tính ngày khác.

Số ngày ở đây là ngày làm việc, bỏ thứ Bảy, Chủ nhật và ngày lễ (``is_holiday``, lấy từ lịch công ty): đơn 01/02 đến
05/02/2027 có hai ngày Tết, bớt một ngày mà chỉ bỏ 05/02 thì vẫn trừ đủ ba ngày phép. Số ngày trừ phép vẫn do Odoo tính
và hiện trên thẻ.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, timedelta

from .question_text import plain_text

REST_DAYS = frozenset({5, 6})
IsHoliday = Callable[[date], bool]
_WORDS = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9, "muoi": 10}
_N = rf"(?P<n>\d{{1,2}}|{'|'.join(_WORDS)})"
_FEW = r"(?:\w+ ){0,3}?"

# "xuống còn 4 ngày", "từ 5 ngày xuống 4 ngày", "chỉ nghỉ 3 ngày thôi", "tăng lên 6 ngày".
_TO_LENGTH = re.compile(
    rf"\b(?:giam|bot|rut|doi|sua|tang|cat)\b(?: \w+)*? (?:xuong(?: con)?|con(?: lai)?|thanh|len(?: thanh)?) "
    rf"(?:dung )?{_N} ngay\b"
    rf"|\bxuong(?: con)? {_N.replace('?P<n>', '?P<m>')} ngay\b"
    rf"|\bchi (?:can |xin |muon |con )?(?:nghi )?{_N.replace('?P<n>', '?P<k>')} ngay\b(?! phep\b)")
_SHORTER = re.compile(rf"\b(?:giam|bot|rut ngan|cat|it hon|ngan hon)\b {_FEW}{_N} ngay\b(?P<first> dau\b)?")
_LONGER = re.compile(
    rf"\b(?:them|tang|keo dai|dai hon)\b {_FEW}{_N} ngay\b|\b{_N.replace('?P<n>', '?P<m>')} ngay nua\b")
# "đổi" và "dời" bỏ dấu thì trùng nhau, nên chỉ nhận các chữ rõ nghĩa.
_LATER = re.compile(rf"\b(?:lui|hoan|tre hon|muon hon|day lui)\b {_FEW}{_N} (?P<unit>ngay|tuan)\b")
_EARLIER = re.compile(rf"\b(?:som hon|som len|day len|day som)\b {_FEW}{_N} (?P<unit>ngay|tuan)\b")
_NEXT_WEEK = re.compile(
    r"\b(?:doi|lui|chuyen|hoan|day|sang) (?:\w+ ){0,4}?(?:sang |qua |den )?tuan (?P<which>sau nua|sau|toi)\b")
# So trên chữ có dấu khi có thể: "bổ sung ngày 08/01" không phải "bỏ ngày 08/01".
_DROPS_DAY = re.compile(
    r"(?<!\w)(?:bỏ|trừ|bớt|loại|không nghỉ|ko nghỉ|không lấy|không xin|bo|bot|khong nghi)\s+"
    r"(?:cái\s+|luôn\s+|đi\s+|ra\s+)?(?:ngày\s+|ngay\s+|hôm\s+)?$", re.IGNORECASE)
_NEW_START = re.compile(r"(?<!\w)(?:bắt đầu|bat dau)(?!\w)[^,.;]*$", re.IGNORECASE)
_NEW_END = re.compile(r"(?<!\w)(?:kết thúc|ket thuc|ngày cuối|ngay cuoi)(?!\w)[^,.;]*$", re.IGNORECASE)

_REDO = re.compile(
    r"\b(?:tao|lam|lap|viet|gui|xin|soan) lai\b(?=.*\b(?:don|the|no|cai do|nhu cu|nhu truoc)\b|$)"
    r"|\b(?:tao|lam|lap|gui) (?:\w+ ){0,3}?don (?:\w+ ){0,2}?(?:vua(?: moi)?|da|moi) (?:huy|rut|bo|xoa)\b"
    r"|\blai don (?:cu|do|truoc|vua)\b")
_CHANGES = re.compile(
    r"\b(?:doi|sua|chuyen|thay|dieu chinh|giam|bot|them|tang|keo dai|rut ngan|cat|lui|hoan|som hon|tre hon|muon hon|bo"
    r"|tru|chi|xuong|lai|nham|thoi)\b")
_ASKS = re.compile(
    r"\b(?:may|bao nhieu|the nao|ra sao|tai sao|vi sao|khi nao|duoc khong|duoc ko|dung khong|con lai)\b")
_OFFERS_AGAIN = re.compile(r"\b(?:lap|tao|lam|soan|hien) lai (?:\w+ ){0,3}?(?:don|the)\b")
_YES_PLEASE = re.compile(r"(?:da |vang )?co(?: (?:a|nhe|nha|em|ban|chu|di))*")
_YES = re.compile(
    r"(?:(?:u|uh|um|uhm|vang|da|dung|dung roi|dung vay|dung the|chinh xac|phai|phai roi|ok|oke|okie|okay|oki|duoc"
    r"|chuan|yes|dong y|chot|xac nhan|chuan roi|dung do)(?: (?:roi|vay|a|nhe|nha|em|ban|day|luon|di|ay|do))*(?: |$))+"
    r"(?:(?:tao|lam|lap|gui)(?: (?:don|luon|di|giup|cho|toi|minh|em|nhe|nha|ngay|do|the))*)?")
_GO_AHEAD = re.compile(
    r"(?:gui|tao|lap|lam|xac nhan|nop)"
    r"(?: (?:don|luon|di|giup|cho|toi|minh|em|nhe|nha|ngay|do|the|nay|nghi|phep))*")
_NO = re.compile(
    r"(?:khong|ko|sai|sai roi|nham|nham roi|khong phai|khong dung|chua dung)"
    r"(?: (?:dau|a|nhe|ban|em|roi|vay|ngay|do|the))*")


# Đọc lại đúng câu do ``range_question`` viết ra.
_PROPOSED = re.compile(
    r"Anh/chị muốn nói (?:ngày|từ) (?P<start>\d\d/\d\d/\d{4})(?: đến (?P<end>\d\d/\d\d/\d{4}))?, đúng không\?")


def agrees(text: str) -> bool:
    """Cả câu chỉ là lời đồng ý: "đúng", "đúng rồi bạn", "ok tạo đơn đi"."""
    plain = plain_text(text)
    return bool(plain) and bool(_YES.fullmatch(plain) or _GO_AHEAD.fullmatch(plain))


def disagrees(text: str) -> bool:
    return bool(_NO.fullmatch(plain_text(text)))


def asks_to_redo(text: str) -> bool:
    """"Tạo lại đơn vừa hủy", "làm lại đơn đó"."""
    return bool(_REDO.search(plain_text(text)))


def accepts_a_new_card(last_reply: str, text: str, start: date, end: date) -> bool:
    """Trợ lý vừa ngỏ ý lập lại đơn ``start`` đến ``end`` và người dùng đáp "đúng", "ừ", "có"."""
    if not _OFFERS_AGAIN.search(plain_text(last_reply)):
        return False
    if any(_dmy(found) not in (start, end) for found in re.findall(r"\d\d/\d\d/\d{4}", last_reply)):
        return False  # đang nói về đơn khác
    return agrees(text) or bool(_YES_PLEASE.fullmatch(plain_text(text)))


def wants_a_change(text: str) -> bool:
    return bool(_CHANGES.search(plain_text(text)))


def confirmed_range(question: str, answer: str) -> tuple[date, date] | None:
    """Khoảng trợ lý vừa hỏi "đúng không?" mà người dùng đáp là đúng."""
    found = _PROPOSED.search(question or "")
    if found is None or not agrees(answer):
        return None
    start = _dmy(found.group("start"))
    return start, _dmy(found.group("end")) if found.group("end") else start


def range_question(start: date, end: date) -> str:
    when = f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    return (f"Anh/chị muốn nói {when}, đúng không? Đúng thì anh/chị nhắn \"đúng\", chưa đúng thì nhắn lại ngày bắt đầu "
            "và ngày kết thúc giúp tôi nhé.")


def is_a_range_question(text: str) -> bool:
    return bool(_PROPOSED.search(text or ""))


def is_a_question(text: str) -> bool:
    return "?" in (text or "") or bool(_ASKS.search(plain_text(text)))


def new_length(text: str) -> int | None:
    """Số ngày của cả đơn sau khi sửa: "giảm xuống còn 4 ngày", "từ 5 ngày xuống 4 ngày"."""
    return _number(_TO_LENGTH.search(plain_text(text)))


def no_holidays(day: date) -> bool:
    return False


def edited_range(text: str, start: date, end: date, today: date,
                 is_holiday: IsHoliday = no_holidays) -> tuple[date, date] | None:
    """Khoảng nghỉ sau khi áp lời sửa không nêu ngày cụ thể vào khoảng đang nói. None: không thấy lời sửa nào."""
    plain = plain_text(text)
    length = new_length(text)
    if length:
        return start, _last_day(start, length, is_holiday)
    found = _SHORTER.search(plain)
    if found:
        days = _number(found)
        if days >= working_days(start, end, is_holiday):
            return None  # bớt hết sạch thì không còn đơn nào, để trợ lý hỏi lại
        # Đơn kết thúc vào Chủ nhật hay ngày lễ: bớt từ ngày làm việc cuối cùng, không thì số ngày trừ phép vẫn như cũ.
        if found.group("first"):
            return _step(_on_or_after(start, is_holiday), days, is_holiday), end
        return start, _step(_on_or_before(end, is_holiday), -days, is_holiday)
    found = _LONGER.search(plain)
    if found:
        return start, _step(end, _number(found), is_holiday)
    for pattern, sign in ((_LATER, 1), (_EARLIER, -1)):
        found = pattern.search(plain)
        if found:
            return _shift(start, end, sign * _number(found), found.group("unit"), is_holiday)
    found = _NEXT_WEEK.search(plain)
    if found:
        ahead = 2 if found.group("which") == "sau nua" else 1
        monday = today - timedelta(days=today.weekday()) + timedelta(weeks=ahead)
        weeks = (monday - (start - timedelta(days=start.weekday()))).days // 7
        return _shift(start, end, weeks if weeks > 0 else 1, "tuan", is_holiday)
    return None


def edited_by_a_day(before: str, day: date, start: date, end: date,
                    is_holiday: IsHoliday = no_holidays) -> tuple[date, date] | None:
    """Lời sửa có nêu một ngày: "bỏ ngày 08/01", "bắt đầu từ 05/01", "kết thúc ngày 07/01". ``before``: phần câu đứng
    trước ngày đó, có dấu."""
    if _DROPS_DAY.search(before) and start <= day <= end:
        if working_days(start, end, is_holiday) < 2:
            return None
        if day == start:
            return _step(start, 1, is_holiday), end
        return (start, _step(end, -1, is_holiday)) if day == end else None
    if _NEW_START.search(before) and day <= end:
        return day, end
    if _NEW_END.search(before) and day >= start:
        return start, day
    return None


def drops_a_day_inside(before: str, day: date, start: date, end: date) -> bool:
    """Bỏ một ngày ở giữa thì thành hai khoảng rời nhau, tức hai đơn."""
    return bool(_DROPS_DAY.search(before)) and start < day < end


def working_days(start: date, end: date, is_holiday: IsHoliday = no_holidays) -> int:
    return sum(not _is_off(start + timedelta(days=n), is_holiday) for n in range((end - start).days + 1))


def _number(match: re.Match | None) -> int | None:
    if match is None:
        return None
    found = next(value for key, value in match.groupdict().items() if key in "nmk" and value)
    return int(found) if found.isdigit() else _WORDS[found]


def _dmy(text: str) -> date:
    day, month, year = map(int, text.split("/"))
    return date(year, month, day)


def _is_off(day: date, is_holiday: IsHoliday) -> bool:
    return day.weekday() in REST_DAYS or is_holiday(day)


def _step(day: date, days: int, is_holiday: IsHoliday) -> date:
    """Đi tới hoặc lùi ``days`` ngày làm việc."""
    one = timedelta(days=1 if days > 0 else -1)
    for _count in range(abs(days)):
        day += one
        while _is_off(day, is_holiday):
            day += one
    return day


def _on_or_after(day: date, is_holiday: IsHoliday) -> date:
    return _step(day, 1, is_holiday) if _is_off(day, is_holiday) else day


def _on_or_before(day: date, is_holiday: IsHoliday) -> date:
    return _step(day, -1, is_holiday) if _is_off(day, is_holiday) else day


def _last_day(start: date, length: int, is_holiday: IsHoliday) -> date:
    return _step(_on_or_after(start, is_holiday), length - 1, is_holiday)


def _shift(start: date, end: date, amount: int, unit: str, is_holiday: IsHoliday) -> tuple[date, date]:
    if unit == "tuan":
        return start + timedelta(weeks=amount), end + timedelta(weeks=amount)
    length = max(working_days(start, end, is_holiday), 1)
    first = _step(start, amount, is_holiday)
    return first, _last_day(first, length, is_holiday)
