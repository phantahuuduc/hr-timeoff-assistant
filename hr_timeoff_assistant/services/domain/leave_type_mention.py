"""Người dùng đã nói tới loại phép này chưa (HTA-81). Python thuần, không biết gì về Odoo.

Truy vết: HTA-81 → REQ-FUNC-04, BR-02, BR-06 → SDS 5.4.2, 5.4.3 → T-FUNC-03.

Mô hình điền tên loại phép vào công cụ lập đơn. Khi người dùng chưa nói loại nào, hoặc nói một loại họ không
dùng được, mô hình có lúc tự lấy loại khác, ví dụ nghỉ không lương thay cho phép năm. Tên đó vẫn hợp lệ nên
``match_leave_type`` không chặn được: phải đối chiếu với chính lời người dùng.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

# Mỗi dòng là một loại phép với các cách gọi hay gặp, tiếng Việt lẫn tên mặc định của Odoo (tiếng Anh và bản dịch).
# Người dùng nói "phép năm" trong khi Odoo đặt tên là "Paid Time Off" thì vẫn là một.
CHOSEN_KINDS = (
    ("phep nam", "phep thuong nien", "annual leave", "annual time off", "paid time off", "paid leave",
     "nghi co luong"),
    ("khong luong", "khong huong luong", "khong thanh toan", "unpaid"),
    ("nghi bu", "phep bu", "compensatory"),
)
# Các chữ này còn hay là **lý do** nghỉ. "Phép năm", rồi "lý do con ốm" không phải là đổi sang nghỉ ốm, nên
# chúng không làm câu cũ hết hiệu lực.
REASON_KINDS = (
    ("om", "nghi benh", "bi benh", "sick"),
    ("thai san", "nghi sinh", "maternity", "parental"),
    ("ket hon", "nghi cuoi", "dam cuoi", "marriage", "wedding"),
    ("nghi tang", "dam tang", "tang le", "bereavement"),
)
# Chữ có mặt trong hầu hết tên loại phép, không giúp phân biệt loại nào với loại nào. "nam" vì "năm" còn là
# năm 2027 và số 5.
GENERIC_WORDS = frozenset("nghi phep nam ngay don che do loai co huong time off leave leaves days day".split())

# "Tôi còn bao nhiêu ngày phép năm?", "Nghỉ cưới có hưởng lương không?" là tra cứu, chưa phải chọn loại phép cho đơn
# nói tới ở câu sau.
_LOOKS_UP = re.compile(
    r"\b(?:bao nhieu|may ngay|con may|con lai|so du|quy dinh|quy che|the nao|la gi|khi nao|dieu kien|giay to"
    r"|bao lau|sang nam)\b|\b(?:khong|ko|chua|sao)$")
_REQUESTS = re.compile(
    r"\b(?:cho (?:toi|minh|em)(?! (?:hoi|biet|xem))|xin(?! (?:hoi|chao|cho biet))|muon (?:nghi|xin|dung|tao|lap)"
    r"|tao don|lap don|lam don|dang ky|(?<!da )(?<!chua )dung|lay|chon)\b"
    # "Phép năm được không?", "Tôi nghỉ phép năm ngày 25/01 được không?" là xin nghỉ, dù có chữ "không" cuối câu.
    r"|^(?:\w+ ){1,3}duoc (?:khong|ko)$|\b(?:(?:toi|minh|em) nghi|ngay (?:\d|mai|kia))\b.*\bduoc (?:khong|ko)$")

# "Đổi sang 13/01", "kéo dài thêm 1 ngày", "à không, cho tôi nghỉ 13/01": đang sửa thẻ vừa lập, không phải đơn mới.
_CHANGES = re.compile(
    r"\b(?:doi|sua|chuyen|thay|lai|keo dai|them|bot|rut ngan|lui|som hon|muon hon|nham|khong phai|a khong|thoi|van|cung"
    r"|luon|nua|nhu cu|nhu tren)\b")


def asks_for_a_request(text: str) -> bool:
    """Câu xin nghỉ đứng riêng được, không phải lời sửa đơn đang nói (HTA-72)."""
    text = _words(text)
    return bool(_REQUESTS.search(text)) and not _CHANGES.search(text)


def leave_type_was_said(name: str, messages: Iterable[str], known_names: Iterable[str] = ()) -> bool:
    """``messages``: các câu của người dùng, **mới trước cũ sau**. ``known_names``: loại phép đang dùng được.

    Câu gần nhất có chọn loại phép là câu được tính: người dùng đổi ý thì bỏ qua các câu cũ hơn. Câu cũ chỉ hỏi số dư
    hay quy định thì không tính (HTA-72)."""
    name = _words(name)
    others = [_words(other) for other in known_names]
    for age, message in enumerate(messages):
        text = _words(message)
        if age and (_LOOKS_UP.search(text) or "?" in message) and not _REQUESTS.search(text):
            continue
        if _mentions(name, text):
            return True
        if any(_contains(text, phrase) for kind in CHOSEN_KINDS for phrase in kind):
            return False
        if any(_contains(text, other) for other in others):
            return False
    return False


def same_kind(one: str, other: str) -> bool:
    """Hai tên cùng chỉ một loại phép: "phép năm" và "Paid Time Off" (HTA-85).

    Tên nhắc tới hai loại, như "phép năm không lương", thì không coi là cùng loại với tên nào. Tên còn chữ
    riêng cũng vậy: "nghỉ chăm con ốm" không phải nghỉ ốm, "nghỉ sinh nhật" không phải nghỉ thai sản."""
    one, other = _words(one), _words(other)
    kinds = _kinds(one)
    return len(kinds) == 1 and kinds == _kinds(other) and not any(_own_words(n, kinds[0]) for n in (one, other))


def _own_words(name: str, kind: tuple[str, ...]) -> list[str]:
    """Các chữ còn lại sau khi bỏ cách gọi của loại phép, chữ chung chung và con số."""
    text = f" {name} "
    for phrase in sorted(kind, key=len, reverse=True):
        text = text.replace(f" {phrase} ", " ")
    return [w for w in text.split() if w not in GENERIC_WORDS and not w.isdigit()]


def _kinds(name: str) -> list[tuple[str, ...]]:
    return [kind for kind in CHOSEN_KINDS + REASON_KINDS if any(_contains(name, phrase) for phrase in kind)]


def _mentions(name: str, text: str) -> bool:
    if _contains(text, name):
        return True
    kinds = _kinds(name)
    if kinds:
        return any(_contains(text, phrase) for kind in kinds for phrase in kind)
    # Loại phép riêng của công ty: "Nghỉ việc riêng" khớp câu "tôi xin nghỉ hai ngày việc riêng".
    own = " ".join(word for word in name.split() if word not in GENERIC_WORDS)
    return _contains(text, own)


def _contains(text: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in f" {text} "


def _words(text: str) -> str:
    """Chữ thường, không dấu, chỉ còn chữ và số: "Phép năm." và "phep nam" là một."""
    decomposed = unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", plain))
