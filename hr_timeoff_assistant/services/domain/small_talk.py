"""Lời chào, cảm ơn và câu hỏi "bạn là ai, giúp được gì" (HTA-72). Python thuần.

Truy vết: HTA-72 → REQ-CHAT-01, REQ-INT-03 → SDS 5.2, 5.4.3 → T-INT-01.

Bộ phân loại chỉ có ba nhãn nên các câu này rơi vào ``out_of_scope``: người dùng chào thì bị trả lời "nằm ngoài phạm
vi". Câu trả lời lúc nào cũng như nhau nên không cần gọi mô hình. Chỉ nhận khi **cả câu** là lời chào; "chào bạn, tôi
còn mấy ngày phép" vẫn đi đường bình thường.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

ABILITIES = (
    "Tôi là trợ lý nghỉ phép, giúp anh/chị tra số ngày phép còn lại, xem trạng thái đơn, xem ngày lễ và lịch nghỉ của "
    "phòng, lập đơn nghỉ để anh/chị tự bấm xác nhận, rút đơn đang chờ duyệt và tra quy chế nghỉ phép.")
GREETING_REPLY = f"Chào anh/chị. {ABILITIES} Anh/chị cần việc nào?"
ABILITIES_REPLY = f"{ABILITIES} Ví dụ: \"Tôi còn mấy ngày phép?\" hoặc \"Cho tôi nghỉ phép năm ngày 08/03\"."
THANKS_REPLY = "Không có gì. Anh/chị cần thêm việc gì về nghỉ phép thì cứ nhắn tôi."

_WEEKDAYS = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")
_CALL = r"(?:ban|em|bot|chatbot|ad|admin|shop|anh|chi|anh chi|moi nguoi|tro ly|tro ly ao|tro ly nghi phep|ai)"
_TAIL = r"(?: (?:nhe|nha|a|ah|oi|nhieu|lam|rat nhieu|voi|the|vay|day|do|co the))*"
# Nơi gọi đã thay tên của chính người hỏi thành "tôi" (``People.names_replaced``); tên người khác thì không khớp.
_OWN_NAME = r"(?:(?:toi|minh|em) (?:la|ten la|ten)|ten (?:toi|minh|em) la) toi(?: (?:day|a|nhe|ne))?"
_GREETING = re.compile(
    rf"{_OWN_NAME}|(?:(?:xin |da |em |toi )?(?:chao|hello|hi|hey|alo|helo)(?: (?:buoi )?(?:sang|trua|chieu|toi))?"
    rf"(?: {_CALL})?{_TAIL}(?: |$))+(?:{_OWN_NAME})?")
_THANKS = re.compile(
    rf"(?:(?:ok|oke|vang|da|duoc roi|tot qua|hay qua) )?(?:toi |em |minh )?(?:xin )?"
    rf"(?:cam on|cam on ban|thanks|thank you|thank|tks|cam on nhe)(?: {_CALL})?{_TAIL}")
_ABOUT = re.compile(
    rf"(?:(?:xin )?(?:chao|hello|hi) (?:{_CALL} )?)?(?:"
    rf"{_CALL} (?:la )?(?:ai|gi|cai gi|chatbot|bot)(?: (?:vay|the|a|nhi))?"
    rf"|(?:{_CALL} )?(?:co the |biet |se )?(?:lam|giup|ho tro)(?: (?:duoc|toi|minh|cho toi|em))*"
    r" (?:(?:nhung |cac )?(?:gi|viec gi|dieu gi|chuc nang gi|viec nao))(?: (?:cho toi|duoc|vay|the|nhi|a|khong))*"
    rf"|(?:{_CALL} )?co (?:nhung |cac )?(?:chuc nang|tinh nang) (?:gi|nao)(?: (?:vay|the|a))?"
    r"|help|menu|tro giup|huong dan(?: su dung)?"
    rf"|(?:(?:xin )?(?:chao|hello|hi|hey|alo) (?:{_CALL} )?)?(?:(?:toi|minh|em) )?(?:can|muon|nho)(?: (?:ban|duoc))?"
    r" (?:giup|giup do|ho tro|tro giup)(?: (?:toi|minh|em|voi|chut|a|nhe|mot chut))*)")
_DROPS = re.compile(
    r"(?:a |a ma |ma )?(?:thoi(?: (?:vay|nhe|a|khoi|bo di|huy di|dung))?"
    r"|(?:thoi )?(?:(?:toi|minh|em) )?(?:khong|ko|k|khoi|chua)(?: (?:can|muon|xin|thich))? (?:nghi|gui|xin|tao)"
    r"(?: (?:phep|don|nghi))*(?: (?:nua|dau)){1,2}"
    r"|(?:thoi )?(?:huy|bo)(?: (?:the|don))?(?: (?:nay|do|di|giup toi))*)(?: (?:nhe|a|nha|ban))*")
_TODAY = re.compile(
    r"(?:cho (?:toi|minh|em) (?:hoi|biet) )?(?:hom nay|bua nay)(?: (?:la|dang))?(?: (?:ngay|thu))?"
    r"(?: (?:bao nhieu|may|gi|nao|ngay may|ngay bao nhieu))(?: (?:vay|the|a|nhi|roi|duong lich))*")


def drops_the_request(text: str) -> bool:
    """"Thôi không nghỉ nữa", "bỏ đi": người dùng đổi ý ngay sau khi trợ lý hiện thẻ."""
    return bool(_DROPS.fullmatch(_plain(text)))


def small_talk_reply(text: str, today: date | None = None) -> str | None:
    """Câu trả lời sẵn, hoặc None khi câu này cần xử lý như bình thường. ``today``: ngày theo múi giờ người hỏi."""
    plain = _plain(text)
    if not plain or len(plain) > 80:
        return None
    if _ABOUT.fullmatch(plain):
        return ABILITIES_REPLY
    if today and _TODAY.fullmatch(plain):
        return f"Hôm nay là {_WEEKDAYS[today.weekday()]}, ngày {today:%d/%m/%Y}."
    if _THANKS.fullmatch(plain):
        return THANKS_REPLY
    if _GREETING.fullmatch(plain):
        return GREETING_REPLY
    return None


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
    letters = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", letters))
