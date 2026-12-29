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

# Mỗi dòng là một loại phép với các cách gọi hay gặp, tiếng Việt lẫn tên mặc định tiếng Anh của Odoo.
# Người dùng nói "phép năm" trong khi Odoo đặt tên là "Paid Time Off" thì vẫn là một.
CHOSEN_KINDS = (
    ("phep nam", "phep thuong nien", "annual leave", "annual time off", "paid time off", "paid leave"),
    ("khong luong", "khong huong luong", "unpaid"),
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
GENERIC_WORDS = frozenset("nghi phep nam ngay don che do loai co huong time off leave days day".split())


def leave_type_was_said(name: str, messages: Iterable[str], known_names: Iterable[str] = ()) -> bool:
    """``messages``: các câu của người dùng, **mới trước cũ sau**. ``known_names``: loại phép đang dùng được.

    Câu gần nhất có chọn loại phép là câu được tính: người dùng đổi ý thì bỏ qua các câu cũ hơn."""
    name = _words(name)
    others = [_words(other) for other in known_names]
    for message in messages:
        text = _words(message)
        if _mentions(name, text):
            return True
        if any(_contains(text, phrase) for kind in CHOSEN_KINDS for phrase in kind):
            return False
        if any(_contains(text, other) for other in others):
            return False
    return False


def same_kind(one: str, other: str) -> bool:
    """Hai tên cùng chỉ một loại phép: "phép năm" và "Paid Time Off" (HTA-85).

    Tên nhắc tới hai loại, như "phép năm không lương", thì không coi là cùng loại với tên nào."""
    kinds = _kinds(_words(one))
    return len(kinds) == 1 and kinds == _kinds(_words(other))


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
