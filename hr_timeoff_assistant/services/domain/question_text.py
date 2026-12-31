"""Câu hỏi gõ không dấu, câu hỏi nối tiếp và phần chữ đem đi tìm trong quy chế (HTA-72). Python thuần.

Truy vết: HTA-72 → REQ-CHAT-04, REQ-RAG-03, REQ-RAG-04 → SDS 5.2, 5.3.3 → T-RAG-01.

Mô hình embedding so chữ có dấu: "nghi om can giay to gi" chỉ được 0,842 với Điều 4 (có dấu là 0,896), dưới ngưỡng
0,85 nên trợ lý báo không tìm thấy. Câu nối tiếp "Sinh đôi thì sao?" đem tìm một mình cũng vậy. Bước phân loại ý định
viết lại câu cho đủ dấu, đủ ý; tệp này quyết định lúc nào được dùng câu viết lại đó.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

MAX_REWRITTEN_CHARS = 300
MIN_WORDS = 3  # "phep nam", "ok" là câu trả lời ngắn, nhánh công cụ đã hiểu
# Gõ tắt ("ko", "dc") được viết đủ chữ nên không đòi giống hệt, nhưng khác nhiều thì là câu khác.
MIN_SIMILARITY = 0.7
# Trong "Quy chế nói gì về nghỉ Quốc khánh?", phần mở đầu giống tên tài liệu hơn là giống Điều 8.
_ABOUT_RULES = re.compile(
    r"^\W*(?:(?:trong|theo)\s+)?(?:quy chế|quy định|nội quy|chính sách)(?:\s+(?:của\s+)?(?:công ty|này|nghỉ phép))*\s+"
    r"(?:có\s+)?(?:nói|nêu|ghi|quy định|viết)(?:\s+(?:những\s+)?(?:gì|thế nào|như thế nào|ra sao|rõ))?\s+về\s+"
    r"(?:việc\s+)?(?P<topic>\S.*?)(?:\s+(?:không|ko|nhỉ|vậy|thế|ạ))*[\s?.!]*$", re.IGNORECASE)


# "le quoc khanh" gõ không dấu bị mô hình đọc thành họ tên Lê Quốc Khánh.
_NATIONAL_DAY = re.compile(r"(?<!\w)(?:(?:le|lê)\s+)?quoc khanh(?!\w)|(?<!\w)lê quốc khánh(?!\w)", re.IGNORECASE)


# "Nghỉ việc" là thôi việc, không phải xin nghỉ.
_LEAVE = re.compile(
    r"(?<!\w)(?:nghỉ(?!\s+(?:việc(?!\s+riêng)|hưu))|phép năm|ngày phép|số phép)(?!\w)", re.IGNORECASE)
# Nói chuyện nhà mà không nói tới chữ nghỉ: "bà ngoại tôi mất", "vợ tôi sắp sinh". Quy chế có điều cho từng việc này.
_LIFE_EVENT = re.compile(
    r"(?<!\w)(?:kết hôn|cưới|sinh con|sinh đôi|sắp sinh|sinh mổ|mang thai|có thai|khám thai|thai sản|qua đời|tang|"
    r"thử việc|(?:bố|ba|cha|mẹ|má|ông|bà|vợ|chồng|con|anh|chị|em|nội|ngoại)(?: tôi| mình| em)? (?:vừa |mới |bị )?"
    r"(?:mất|ốm))(?!\w)", re.IGNORECASE)
_PAY = re.compile(r"(?<!\w)(?:lương|thưởng|hợp đồng|kỷ luật)(?!\w)", re.IGNORECASE)


def is_unaccented(text: str) -> bool:
    """Câu có từ ba chữ trở lên và không có dấu tiếng Việt nào."""
    marks = unicodedata.normalize("NFD", (text or "").lower())
    if "đ" in marks or any(unicodedata.combining(ch) for ch in marks):
        return False
    return len(re.findall(r"[^\W\d_]+", marks)) >= MIN_WORDS


def plain_text(text: str) -> str:
    """Chữ thường, không dấu, không dấu câu."""
    letters = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    kept = "".join(ch for ch in letters if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", kept))


def with_accents(text: str, rewritten: str) -> str:
    """Câu gõ không dấu đổi thành câu có dấu, chỉ khi từng chữ vẫn y nguyên. Không thì trả lại câu gốc.

    Dùng cho nhánh công cụ: ngày, tên loại phép và ý người dùng không được khác đi một chữ nào."""
    if not is_unaccented(text):
        return text
    same = _fits(rewritten) and plain_text(rewritten) == plain_text(text)
    return _name_holidays(" ".join(rewritten.split()) if same else text)


def full_question(text: str, rewritten: str, *, has_history: bool) -> str:
    """Câu đem hỏi quy chế. Có lượt trước thì được thêm phần đang nói tới; không có thì chỉ được thêm dấu."""
    if not _fits(rewritten):
        return text
    if has_history or (is_unaccented(text) and _similar(text, rewritten)):
        return " ".join(rewritten.split())
    return text


def asks_what_the_rules_say(text: str) -> bool:
    """"Quy chế có nói về thưởng không?": luôn hỏi quy chế, kể cả khi chủ đề nằm ngoài phạm vi của trợ lý."""
    return bool(_ABOUT_RULES.match(text or ""))


def mentions_leave(text: str) -> bool:
    """Câu có nhắc tới việc nghỉ hay phép, viết có dấu."""
    return bool(_LEAVE.search(text or ""))


def is_about_leave(text: str) -> bool:
    """Câu thuộc phạm vi của trợ lý dù bộ phân loại nói là lạc đề."""
    return mentions_leave(text) or bool(_LIFE_EVENT.search(text or "")) and not _PAY.search(text)


def search_text(question: str) -> str:
    """Phần chữ đem tìm trong quy chế.

    Câu không nhắc tới việc nghỉ ("Đơn bị từ chối thì làm gì?" 0,846, "bà ngoại tôi mất" 0,824) thì thêm chủ đề của
    tài liệu; điều đúng lên trên 0,87. Điều nào thật sự trả lời được câu hỏi thì mô hình xét ở bước sau."""
    match = _ABOUT_RULES.match(question or "")
    if match:
        question = f"{match.group('topic')} được quy định thế nào?"
    return question if mentions_leave(question) else f"Quy định nghỉ phép: {question}"


def _name_holidays(text: str) -> str:
    return _NATIONAL_DAY.sub(lambda m: "lễ Quốc khánh" if m.group()[0] in "lL" else "Quốc khánh", text)


def _fits(rewritten: str) -> bool:
    return bool((rewritten or "").strip()) and len(rewritten) <= MAX_REWRITTEN_CHARS


def _similar(text: str, rewritten: str) -> bool:
    return SequenceMatcher(None, plain_text(text), plain_text(rewritten)).ratio() >= MIN_SIMILARITY
