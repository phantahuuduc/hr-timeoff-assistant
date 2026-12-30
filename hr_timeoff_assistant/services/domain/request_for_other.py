"""Nhận ra câu nhờ lập đơn nghỉ cho người khác (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-FUNC-04, BR-01, BR-02 → SDS 5.4.3 → T-FUNC-03.

Thẻ xác nhận luôn đứng tên người đang hỏi. "Tạo đơn nghỉ cho Vũ Tiến Dũng" mà vẫn hiện thẻ thì người dùng bấm
xác nhận là tự trừ phép của mình. Lời dặn trong prompt không chặn được mọi cách nói nên phải xét ở đây.

Hàm này chỉ nhận họ tên viết hoa. Nơi gọi đưa câu qua ``People.mark`` trước (``people_mention.py``): tên đồng nghiệp
viết thường hay không dấu đổi thành tên viết hoa, tên của chính người hỏi đổi thành "tôi".
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .name_context import PERSON_BY_ROLE, RELATIVE, without_reason

_WORD = r"[^\W\d_]+"
_TITLE = r"(?:anh|chị|em|bạn|cô|chú|bác|ông|bà|sếp|nhân viên|đồng nghiệp)"
# Có danh xưng thì một chữ viết hoa là tên ("anh Dũng"), không thì cần hai chữ trở lên ("Vũ Tiến Dũng").
_SOMEONE = rf"(?:{_TITLE}\s+(?:{_TITLE}\s+)?(?P<short>{_WORD})|(?P<full>{_WORD}\s+{_WORD}))"
_FOR = re.compile(rf"(?<!\w)(?:cho|giúp|hộ|giùm|dùm|thay|của|giup|ho|cua)\s+{_SOMEONE}", re.IGNORECASE)
_WANTS = re.compile(
    rf"(?<!\w){_SOMEONE}(?:\s+{_WORD})?\s+(?:muốn|xin|cần|sẽ|được|muon|can|se|duoc)\s+(?:xin\s+)?(?:nghỉ|nghi)(?!\w)",
    re.IGNORECASE)
# "cho sếp", "cho cả phòng": không nêu tên nhưng vẫn là đơn của người khác. Chữ theo sau phải kết thúc ý, để "cho đồng
# nghiệp biết", "cho cả phòng đi chơi" không bị nhận nhầm. Người thân thì không xét: hay là "nghỉ cho con đi khám".
_FOR_OTHERS = re.compile(
    r"(?<!\w)(?:cho|giúp|hộ|giùm|dùm|thay|giup|ho)\s+(?:các\s+|một\s+|mấy\s+|cac\s+|mot\s+|may\s+)?"
    rf"(?:{PERSON_BY_ROLE}|đồng nghiệp|dong nghiep|nhân viên|nhan vien|cấp dưới|cap duoi|người khác|nguoi khac"
    r"|mọi người|moi nguoi|bạn (?:tôi|mình|em|cùng phòng|cùng nhóm)|ban (?:toi|minh|cung phong|cung nhom)"
    r"|(?:cả|toàn|ca|toan) (?:phòng|nhóm|team|công ty|phong|nhom|cong ty))"
    r"(?:\s+(?:của\s+|cua\s+)?(?:tôi|mình|em|toi|minh))?"
    r"(?=\s*(?:$|[,.;!?\d]|(?:ngày|từ|hôm|vào|nghỉ|thứ|mai|tuần|nhé|nha|với|đi|giúp|ngay|tu|hom|vao|nghi|thu|tuan|nhe)(?!\w)))",
    re.IGNORECASE)
# "Sếp muốn nghỉ 25/01, tạo đơn giúp", "tạo đơn nghỉ của trưởng phòng". Chỉ nhận ở đầu câu hay đầu vế: "tôi là quản lý
# muốn nghỉ" là đơn của người hỏi.
_OTHERS_WANT = re.compile(
    rf"(?:^|[,.;!?\n])\s*(?:{PERSON_BY_ROLE}|(?:đồng nghiệp|nhân viên|cấp dưới)\s+(?:của\s+)?(?:tôi|mình|em))"
    r"\s+(?:đang\s+)?(?:muốn|xin|cần|nhờ|muon|can|nho)\s+(?:[^\W\d_]+\s+){0,3}?(?:nghỉ|nghi)(?!\w)", re.IGNORECASE)
_THEIR_REQUEST = re.compile(
    rf"(?<!\w)(?:tạo|lập|làm|tao|lap|lam)\s+(?:[^\W\d_]+\s+){{0,2}}?(?:đơn|don)\s+(?:[^\W\d_]+\s+){{0,4}}?"
    rf"(?:của|cua)\s+{PERSON_BY_ROLE}(?!\w)", re.IGNORECASE)
# "gửi đơn 25/01 cho sếp", "báo cho đồng nghiệp": người kia nhận đơn, không phải người nghỉ.
_HANDS_OVER = re.compile(
    r"(?<!\w)(?:gửi|báo|nhắn|giao|nói|chuyển|trình|nộp|gui|bao|nhan|chuyen|trinh|nop)(?!\w)", re.IGNORECASE)
_ASKS = re.compile(r"(?<!\w)(?:đơn|nghỉ|nghi)(?!\w)", re.IGNORECASE)
# Chữ hay viết hoa mà không phải tên: "cho Thứ Hai", "dịp Tết Nguyên Đán", "cho Mình".
_NOT_A_NAME = frozenset(
    "thứ chủ tết ngày tuần tháng năm lễ giáng noel quốc giỗ phép nghỉ đơn loại công tôi mình em cháu tớ xin".split())
_MYSELF = re.compile(r"(?<!\w)(?:tôi|mình|em|cháu|tớ|toi|minh)(?!\w)", re.IGNORECASE)
# "tạo đơn nghỉ từ 03/02": một yêu cầu mới, đủ ý, không nhắc tới ai nữa.
_NEW_REQUEST = re.compile(
    r"(?<!\w)(?:tạo|lập|làm|xin|muốn|đăng ký|gửi|cần|cho)\s+(?:\w+\s+){0,3}?(?:đơn|nghỉ)(?!\w)", re.IGNORECASE)
_FOR_ME = re.compile(
    r"(?<!\w)(?:cho|giúp|hộ)\s+(?:tôi|mình|em|cháu|tớ)(?!\w)(?!\s+[A-ZĐ])\s+(?:xin\s+|được\s+)*nghỉ", re.IGNORECASE)


def asks_for_someone_else(messages: Iterable[str]) -> bool:
    """``messages``: các câu của người dùng, **mới trước cũ sau**.

    "Tạo đơn cho Vũ Tiến Dũng", rồi "phép năm ngày 25/01": câu sau vẫn đang nói về đơn của người khác. Gặp câu
    tự xưng ("tôi nghỉ 25/01") hay một yêu cầu mới đủ ý thì dừng, vì từ đó họ nói về mình."""
    for text in messages:
        if _names_someone(text):
            return True
        text = unicodedata.normalize("NFC", text)
        if _MYSELF.search(text) or _NEW_REQUEST.search(text):
            return False
    return False


def _names_someone(text: str) -> bool:
    text = unicodedata.normalize("NFC", text)
    if _FOR_ME.search(text) or not _ASKS.search(text):
        return False
    asked = without_reason(text)  # "nghỉ 25/01 để lo đám cưới cho chị Hà" vẫn là đơn của người hỏi
    if any(not _HANDS_OVER.search(asked[:match.start()]) for match in _FOR_OTHERS.finditer(asked)):
        return True
    if _OTHERS_WANT.search(asked) or _THEIR_REQUEST.search(asked):
        return True
    if text.isupper():  # viết hoa cả câu thì chữ hoa không nói lên gì
        return False
    return any(_is_name(match) and not _is_own_leave(match, text)
               for pattern in (_FOR, _WANTS) for match in pattern.finditer(asked))


def _is_own_leave(match: re.Match, text: str) -> bool:
    """"xin nghỉ cho con tôi tên Bình đi khám": người hỏi nghỉ để lo cho người thân."""
    if RELATIVE not in match.group():
        return False
    after = text[text.find(match.group()) + len(match.group()):]
    return match.re is _WANTS or bool(re.match(rf"\s+(?!nghỉ|nghi|xin|từ|ngày|vào|hôm){_WORD}", after))


def _is_name(match: re.Match) -> bool:
    words = (match.group("short") or match.group("full")).split()
    return all(word[0].isupper() for word in words) and words[0].lower() not in _NOT_A_NAME
