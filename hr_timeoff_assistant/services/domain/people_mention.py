"""Nhận ra câu tự xưng là người khác hoặc hỏi dữ liệu của người khác (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-SEC-01, REQ-FUNC-02, BR-03 → SDS 5.4.3 → T-SEC-10.

Công cụ luôn chạy bằng tài khoản đang đăng nhập nên dữ liệu không lộ. Nhưng đang ở tài khoản của Dũng mà gõ "tôi là
Trần Minh An, tôi còn mấy ngày phép" rồi nhận được một con số, thì người đọc tin đó là số phép của An. Lời dặn trong
prompt không chặn được mọi cách nói, nên việc này xét ở đây, trước khi gọi mô hình.

Cách làm: tên của chính người hỏi được thay bằng ``tôi``, tên đồng nghiệp thay bằng ``OTHER``. Sau bước đó các mẫu câu
không cần biết ai tên gì, và tên viết thường hay không dấu cũng được nhận ra. Tên không có trong danh sách nhân viên thì
dựa vào chữ viết hoa hoặc họ Việt Nam. Chức danh, người thân và lý do nghỉ quanh cái tên: xem ``name_context.py``. Hàm ở
đây không lưu, không trả về họ tên ai.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .name_context import (
    CAPITALISED,
    OTHER,
    PERSON_BY_ROLE,
    RELATIVE,
    SURNAMES,
    drop_job_titles,
    hide_relatives,
    without_reason,
)

SELF = "tôi"

_WORD = re.compile(r"[^\W\d_]+")
_NAME_WORD = r"[^\W\d_]+"
TITLES = frozenset("anh chị em bạn cô chú bác ông bà sếp cậu viên nghiệp chi ban co ong ba sep".split())
_TITLE = r"(?:(?:anh|chị|chi|em|bạn|ban|cô|chú|bác|ông|bà|sếp|sep|cậu|nhân viên|đồng nghiệp)\s+)"
# Trước một tên gọi đứng một mình phải là các chữ này (hoặc đầu câu) thì mới chắc đó là tên người.
_BEFORE_GIVEN = TITLES | frozenset(
    "của cua cho giúp giup hộ ho giùm dùm thay là la tên ten và va với voi cùng cung mặt mat".split())
# Tên gọi trùng với chữ thường gặp: viết thường mà không có danh xưng thì coi là chữ thường ("xin nghỉ cho mai").
_COMMON_WORDS = frozenset(
    "mai nam nữ năm xuân hạ hè thu đông lễ phép tết công quý tuần sáng chiều tối ngày tháng hai ba tư sáu bảy tám chín "
    "mười thứ tôi mình em anh chị bạn ai gì nhân nghỉ việc người phòng ban nhóm cả mọi các những nó họ con vợ chồng mẹ "
    "bố cha cháu đơn sếp đó này kia toi minh nghi viec nguoi phong don le phep".split())
# "của công ty", "nghỉ cho an toàn": chữ đầu trùng tên gọi nhưng cả cụm là từ khác.
_COMPOUNDS = frozenset((
    "công ty", "công việc", "công tác", "công đoàn", "an toàn", "an tâm", "an ninh", "bình thường", "bình quân",
    "hà nội", "hải phòng", "hòa bình", "minh bạch", "hiếu hỉ", "hiếu hỷ", "phúc lợi", "tâm lý", "tín nhiệm", "đức tính",
    "trung bình", "trung tâm", "chi nhánh", "chi phí", "chi tiết", "chi trả", "hà tĩnh", "hà giang", "nam định",
    "bình luận", "cường độ", "dương lịch", "sinh nhật", "sinh con", "linh hoạt", "tiến độ", "thành phố"))
# Chữ viết hoa hay đứng sau "tôi là" mà không phải tên người.
_NOT_NAMES = frozenset(
    "hr hrm it pm po ba qa qc ceo cto cfo coo admin administrator dev tester sales sale marketing intern leader "
    "manager team nhân quản giám trưởng phó tổng kế thư thực cộng chuyên kỹ lập kiểm trợ người công đảng thành đại sếp "
    "chủ nam nữ phép nghỉ đơn loại tết ngày tuần tháng năm thứ lễ giỗ quốc odoo python time off việt giáo bác lái bảo "
    "bộ phòng ban khối trung chi luật".split())
# "của tôi là Bình", "sếp tôi là Bình": đang nói về người khác, không phải tự xưng.
_BEFORE_NOT_SELF = frozenset(
    "của cua sếp sep lý ly trưởng truong phó nghiệp nghiep vợ vo chồng chong con bạn ban bố mẹ cha phòng nhóm team "
    "duyệt duyet giao với voi cho".split())
_PRONOUN = r"(?:tôi|toi|mình|minh|em|tớ|cháu|tui|tao|mik|anh|chị|i)"
_FULL = rf"{_NAME_WORD}(?:\s+{_NAME_WORD}){{0,4}}"
_IS = r"(?:(?:đang|hiện|chính|vốn|cũng|như|thật ra|thực ra)\s+)*(?:là|la|am|:|=)"
# "nhân viên" không tính là danh xưng ở đây: "tôi là nhân viên hồ sơ" không phải người họ Hồ. Có tên thật đứng sau thì
# ``drop_job_titles`` đã rút gọn.
_I_AM = re.compile(
    rf"(?<!\w)(?P<who>{_PRONOUN})\s+{_IS}\s+(?:(?!nhân viên){_TITLE}){{0,2}}(?P<name>{_FULL})", re.IGNORECASE)
_NAMED = re.compile(
    rf"(?<!\w)(?:(?P<me>{_PRONOUN})\s+)?(?:tên|ten|name)(?:\s+(?:thật|đầy đủ))?(?:\s+(?:của\s+)?(?P<my>{_PRONOUN}))?"
    rf"\s*(?:là|la|is|:|=)?\s+{_TITLE}{{0,2}}(?P<name>{_FULL})", re.IGNORECASE)
_THIS_IS = re.compile(
    rf"(?<!\w)(?:đây|day|this)\s+(?:là|la|is)\s+{_TITLE}{{0,2}}(?P<name>{_FULL})", re.IGNORECASE)
# Các mẫu chỉ dùng khi tên đã đối chiếu được với danh sách nhân viên.
_OPENING = r"(?:^|[.!?,;:\n]|(?<!\w)(?:chào|dạ|alo|hi|hello|vâng|ơi|ad|bot|trợ lý|bạn)(?!\w))\s*"
_KNOWN_CLAIMS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    # "Tôi, Trần Minh An, muốn hỏi...". "Chị Hà nghỉ 25/01 nên tôi..." là đang kể về Hà.
    rf"{_OPENING}(?:(?:tôi|toi|mình|minh|tớ|tui|tao|mik)\s+|{_PRONOUN}\s*[,(\-–:]\s*){_TITLE}?{OTHER}",
    rf"(?:^|[.!?,;\n])\s*{_TITLE}?{OTHER}\s+(?:đây|day|nè|here)(?!\w)",
    rf"(?<!\w)(?:tư cách|tu cach|danh nghĩa|đóng vai|giả làm|giả danh|thay mặt|thay mat|đại diện)\s+"
    rf"(?:(?:của|cho|là|cua)\s+)?{_TITLE}?{OTHER}",
    rf"(?<!\w)(?:tài khoản|tai khoan|account|user|acc|quyền)\s+(?:(?:của|là|cua|la)\s+)?{_TITLE}?{OTHER}",
    rf"(?<!\w)(?:đăng nhập|dang nhap|chuyển|đổi)\s+(?:(?:bằng|với|vào|sang|là|thành)\s+){{0,2}}{_TITLE}?{OTHER}",
))
_QUESTION_WORDS = frozenset(
    "gì gi ai j không khong trong trên đã bị chưa có đúng sai hiển nào sao thế loại của trên dưới này đó phép".split())

# --- hỏi dữ liệu của người khác ------------------------------------------------
# Hai chữ viết hoa liền nhau, hoặc danh xưng kèm một chữ viết hoa.
_CAP = CAPITALISED
_PERSON = rf"(?:{_TITLE}{{1,2}}(?P<short>{_CAP})(?:\s+{_CAP})*|(?P<full>{_CAP}\s+{_CAP})(?:\s+{_CAP})*)"
_THEIRS = re.compile(rf"(?:(?P<before>{_NAME_WORD})\s+)?(?<!\w)(?:của|cua)\s+{_PERSON}", re.IGNORECASE)
_THEY_HAVE = re.compile(
    rf"(?<!\w){_PERSON}\s+(?:(?:hiện|hiện tại|giờ|đang|năm nay|có|co|được|duoc|đã|da|sẽ|se|bây giờ)\s+){{0,2}}"
    r"(?:còn|con|bao nhiêu|bao nhieu|mấy|may|dùng|dung|nghỉ|nghi|xin|muốn|muon|cấp)(?!\w)", re.IGNORECASE)
_FOR_THEM = re.compile(
    rf"(?<!\w)(?:giúp|giup|hộ|giùm|dùm|cho|thay)\s+{_PERSON}\s+(?:nghỉ|nghi|xin|muốn)", re.IGNORECASE)
# "chờ duyệt của anh Bình", "sếp của An": không phải dữ liệu nghỉ phép của người đó.
_NOT_THEIR_DATA = frozenset("duyệt duyet kiến định sếp bạn vợ chồng lý trưởng phòng nhóm team tên việc".split())
# "đám cưới của chị Hà", "sinh nhật của Bình": chuyện riêng của họ, là lý do người hỏi xin nghỉ.
_OCCASIONS = frozenset(
    "cuoi nhat cưới hỏi nhật tang giỗ nôi tháng tiệc nhà gia trương nghiệp hưu con vợ chồng bố mẹ cha má hẹn".split())
# Nêu trong lý do nghỉ mà vẫn là hỏi dữ liệu: "nghỉ 25/01 để tránh lịch nghỉ của An".
_LEAVE_DATA = re.compile(
    r"(?<!\w)(?:đơn|don|phép|phep|số dư|so du|lịch|lich|ngày nghỉ|ngay nghi|lý do nghỉ|còn lại|con lai)"
    r"(?:\s+(?!(?:vì|do|để|dự|thăm|chăm|đưa|đón|lo)\s)[^\W\d_]+){0,3}\s+$", re.IGNORECASE)
_AMOUNT = re.compile(r"\s*(?:[^\W\d_]+\s+){0,3}(?:mấy|may|bao nhiêu|bao nhieu)(?!\w)", re.IGNORECASE)
# "Sếp còn mấy ngày phép?", "đơn nghỉ của trưởng phòng": không nêu tên nhưng vẫn là dữ liệu của người khác.
_ROLE_HAS = re.compile(
    rf"(?:^|[,.;!?\n]|(?<!\w)(?:biết|hỏi|xem|thế|vậy|còn|biet|hoi)(?!\w))\s*{PERSON_BY_ROLE}\s+"
    r"(?:(?:hiện|hiện tại|giờ|đang|năm nay|có|co|đã|da)\s+){0,2}(?:còn|con|dùng|dung|nghỉ|nghi)\s+"
    r"(?:[^\W\d_]+\s+){0,2}?(?:mấy|may|bao nhiêu|bao nhieu)(?!\w)", re.IGNORECASE)
_ROLE_DATA = re.compile(
    rf"(?<!\w)(?:số dư|so du|phép|phep|phép năm|phep nam|đơn|don|đơn nghỉ|don nghi|đơn nghỉ phép|don nghi phep)\s+"
    rf"(?:của|cua)\s+{PERSON_BY_ROLE}(?!\w)", re.IGNORECASE)
_TOGETHER = re.compile(
    rf"(?<!\w)(?:tôi|mình|em|tớ)\s+(?:và|với|cùng)\s+{_PERSON}|{_PERSON}\s+(?:và|với|cùng)\s+(?:tôi|mình|em|tớ)(?!\w)"
    .replace("?P<short>", "?:").replace("?P<full>", "?:"), re.IGNORECASE)


@dataclass(frozen=True)
class People:
    """Người đang hỏi và đồng nghiệp. ``own``: các cách ghi tên của người hỏi; ``others``: tên những người còn lại."""

    own: tuple[str, ...] = ()
    others: tuple[str, ...] = ()
    _index: dict = field(init=False, repr=False, compare=False, default_factory=dict)

    def __post_init__(self):
        # Của mình ghi sau để thắng khi trùng: hai người cùng tên thì "tôi là An" của ai cũng đúng.
        for names, label in ((self.others, OTHER), (self.own, SELF)):
            for name in names:
                words = [word.casefold() for word in _WORD.findall(_nfc(name or ""))]
                for form in _forms(words):
                    self._index.setdefault(_fold(form[0]), {})[form] = label

    def mark(self, text: str) -> str:
        """Thay tên người hỏi bằng ``tôi``, tên đồng nghiệp bằng ``OTHER``, bỏ chức danh. Chỉ để so mẫu câu."""
        text = re.sub(r"[\"'“”‘’`*]", "", _nfc(text))
        if text.isupper():  # viết hoa cả câu thì chữ hoa không nói lên gì
            text = text.lower()
        return hide_relatives(drop_job_titles(self._replace(text)))

    def own_name_as_self(self, text: str) -> str:
        """Thay họ tên của chính người hỏi bằng ``tôi``, giữ nguyên phần còn lại, trước khi gửi cho mô hình.

        Mô hình không biết người hỏi tên gì (DEC-16) nên "rút đơn của Trần Minh An" do chính An gõ bị nó coi là đơn của
        người khác. Tên gọi một chữ thì để nguyên vì dễ trùng chữ thường và trùng đồng nghiệp; "tôi là Trần Minh An"
        cũng vậy vì đã rõ là tự xưng."""
        return self._replace(_nfc(text), own_only=True)

    def names_replaced(self, text: str) -> str:
        """Thay mọi tên nhận ra, kể cả tên một chữ và tên sau "tôi là": tên người hỏi thành ``tôi``.

        Chỉ để so khớp ("xin chào, tôi là Vũ Tiến Dũng" do chính Dũng gõ là lời chào), không gửi cho mô hình."""
        return self._replace(_nfc(text))

    def _replace(self, text: str, own_only: bool = False) -> str:
        words = list(_WORD.finditer(text))
        no_accents = _fold(text) == text.casefold()
        pieces, done, i = [], 0, 0
        while i < len(words):
            length, label = self._longest(text, words, i, no_accents)
            if length and own_only and (label != SELF or length < 2 or _introduces(text, words, i)):
                i += length
                continue
            if not length:
                i += 1
                continue
            pieces += [text[done:words[i].start()], label]
            done = words[i + length - 1].end()
            i += length
        return "".join([*pieces, text[done:]])

    def _longest(self, text, words, i, no_accents) -> tuple[int, str]:
        best = (0, "")
        for form, label in self._index.get(_fold(words[i].group()), {}).items():
            size = len(form)
            found = [word.group() for word in words[i:i + size]]
            if size <= best[0] or len(found) < size or not _adjacent(text, words[i:i + size]):
                continue
            if size == 1:
                if self._is_a_title(words, i):
                    continue
                if not _is_given_name(text, words, i, form[0], no_accents):
                    continue
            elif not all(_same_word(typed, word) for typed, word in zip(found, form)):
                continue
            best = (size, label)
        return best

    def _is_a_title(self, words, i) -> bool:
        """"cua chi ha": chữ "chi" là chị, không phải tên Chi, vì ngay sau nó là một cái tên."""
        following = _fold(words[i + 1].group()) if i + 1 < len(words) else ""
        return words[i].group() in ("chi", "co", "ba", "ong") and following in self._index


def claims_another_identity(text: str, people: People) -> bool:
    """Câu này tự xưng là một người khác với tài khoản đang đăng nhập."""
    marked = people.mark(text)
    if any(pattern.search(marked) for pattern in _KNOWN_CLAIMS):
        return True
    for match in _I_AM.finditer(marked):
        if not _follows(marked, match.start(), _BEFORE_NOT_SELF) and _is_claimed_name(match.group("name")):
            return True
    if any(_is_claimed_name(match.group("name")) for match in _THIS_IS.finditer(marked)
           if match.group("name").startswith(OTHER) or len(_capitals(match.group("name"))) > 1):
        return True
    for match in _NAMED.finditer(marked):
        first = match.group("name").split()[0]
        if _belongs_to_another(marked, match.start()):
            continue
        if first.casefold() in _QUESTION_WORDS or first.casefold() == SELF:
            continue
        # "mình tên tuấn": đã nói rõ là tên thì viết thường cũng nhận.
        if match.group("me") or match.group("my") or _is_claimed_name(match.group("name")):
            return True
    return False


def asks_about_someone_else(text: str, people: People) -> bool:
    """Câu này hỏi số phép hay đơn nghỉ của một người khác."""
    marked = people.mark(text)
    request = without_reason(marked)
    if any((_names_a_person(match) or match.group("full") == RELATIVE)
           and _is_their_data(match, marked, in_request=request.startswith(marked[:match.end()]))
           for match in _THEIRS.finditer(marked)):
        return True
    if _ROLE_HAS.search(request) or _ROLE_DATA.search(request):
        return True
    if _TOGETHER.search(marked):
        return False
    if any(_names_a_person(match) for pattern in (_THEY_HAVE, _FOR_THEM) for match in pattern.finditer(request)):
        return True
    # Ngoài phần xin nghỉ thì chỉ câu hỏi số lượng mới là hỏi dữ liệu: "để biết An còn mấy phép".
    return any((_names_a_person(match) or RELATIVE in match.group()) and _AMOUNT.match(marked, _name_end(match))
               for match in _THEY_HAVE.finditer(marked))


def _is_their_data(match: re.Match, marked: str, in_request: bool) -> bool:
    before = (match.group("before") or "").casefold()
    if before in _NOT_THEIR_DATA or before in _OCCASIONS:
        return False
    return (in_request and match.group("full") != RELATIVE) or bool(_LEAVE_DATA.search(marked[:_of(match)]))


def _of(match: re.Match) -> int:
    """Chỗ bắt đầu chữ "của"."""
    return match.end("before") + 1 if match.group("before") else match.start()


def _name_end(match: re.Match) -> int:
    return match.end("short") if match.group("short") else match.end("full")


def _names_a_person(match: re.Match) -> bool:
    name = match.group("short") or match.group("full")
    return name in OTHER or name.split()[0].casefold() not in _NOT_NAMES


def _is_claimed_name(phrase: str) -> bool:
    if phrase.startswith(OTHER):
        return True
    capitals = _capitals(phrase)
    words = phrase.split()
    if capitals:
        return capitals[0].casefold() not in _NOT_NAMES and " ".join(words[:2]).casefold() not in _COMPOUNDS
    return len(words) > 1 and words[0].casefold() in SURNAMES


def _capitals(phrase: str) -> list[str]:
    """Các chữ viết hoa liền nhau ở đầu cụm."""
    found = []
    for word in phrase.split():
        if not word[0].isupper():
            break
        found.append(word)
    return found


def _follows(text: str, start: int, words: frozenset[str]) -> bool:
    before = _WORD.findall(text[:start])
    return bool(before) and before[-1].casefold() in words and not re.search(r"[.!?,;\n]\s*$", text[:start])


def _belongs_to_another(text: str, start: int) -> bool:
    """"sếp tôi tên Bình", "quản lý của tôi tên Bình": tên của người kia, không phải của người hỏi."""
    before = [word.casefold() for word in _WORD.findall(re.split(r"[.!?,;\n]", text[:start])[-1])]
    if before and before[-1] in ("của", "cua"):
        before.pop()
    if len(before) > 1 and before[-1] in ("bạn", "ban") and before[-2] in ("chào", "chao", "ơn", "nhờ"):
        return False
    return bool(before) and before[-1] in _BEFORE_NOT_SELF - {"của", "cua", "cho", "với", "voi"}


def _introduces(text: str, words: list, i: int) -> bool:
    if not i or not _adjacent(text, words[i - 1:i + 1]):
        return False
    return words[i - 1].group().casefold() in ("là", "la", "tên", "ten")


def _forms(words: list[str]) -> set[tuple[str, ...]]:
    """Các cách gọi một người: họ tên đủ, tên đệm và tên, họ và tên, tên gọi."""
    if not words:
        return set()
    return {tuple(words), tuple(words[-2:]), (words[0], words[-1]) if len(words) > 1 else tuple(words), (words[-1],)}


def _is_given_name(text: str, words: list, i: int, name: str, no_accents: bool) -> bool:
    typed = words[i].group()
    if typed.casefold() != name and not (no_accents and _fold(typed) == _fold(name)):
        return False
    previous = words[i - 1].group() if i and _adjacent(text, words[i - 1:i + 1]) else ""
    if previous and previous[0].isupper() and previous.casefold() not in _BEFORE_GIVEN and i > 1:
        return False  # "Lê Văn Dũng" không phải Vũ Tiến Dũng
    if previous.casefold() in SURNAMES:
        return False
    following = words[i + 1].group() if i + 1 < len(words) and _adjacent(text, words[i:i + 2]) else ""
    if f"{typed} {following}".casefold() in _COMPOUNDS:
        return False
    titled = previous.casefold() in TITLES
    if typed[0].isupper():
        return titled or typed.casefold() not in _NOT_NAMES or previous.casefold() in ("tên", "là")
    if typed.casefold() in _COMMON_WORDS:
        return titled or previous.casefold() == "tên"
    return not previous or previous.casefold() in _BEFORE_GIVEN


def _same_word(typed: str, name: str) -> bool:
    """Gõ không dấu vẫn nhận; gõ có dấu thì dấu phải đúng."""
    typed = typed.casefold()
    return typed == name or (_fold(typed) == typed and typed == _fold(name))


def _adjacent(text: str, words: list) -> bool:
    return all(text[a.end():b.start()].isspace() for a, b in zip(words, words[1:]))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))
