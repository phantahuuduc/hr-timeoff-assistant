"""HTA-22: chuẩn hóa ngày tương đối tiếng Việt thành ngày cụ thể.

Mô hình ngôn ngữ hay tính sai thứ trong tuần (AI Chatbot Research mục 1), nên
Python quy đổi trước các cụm như "mai", "thứ hai tuần sau", "21/12",
"từ 28 đến 30/12", "nghỉ 2 ngày", rồi đưa kết quả vào prompt bằng
``NormalizedDates.prompt_hint()``. Sau khi mô hình gọi công cụ, dùng
``NormalizedDates.matches()`` để phát hiện mô hình điền lệch ngày.

Python thuần, không import Odoo. ``today`` do nơi gọi truyền vào theo múi giờ
người dùng, ví dụ ``fields.Date.context_today(env.user)``.

Quy ước:
- Tuần bắt đầu từ thứ Hai.
- "thứ X" không kèm gì: lần gần nhất SAU hôm nay ("thứ hai" nói vào thứ Hai
  là thứ Hai tuần sau). "thứ X này" / "thứ X tuần này": trong tuần hiện tại.
- "dd/mm" không có năm: chọn năm làm ngày gần hôm nay nhất (ưu tiên tương lai),
  nên "4/1" nói vào tháng 12 là tháng 1 năm sau.
- "nghỉ N ngày" tính N ngày làm việc từ ngày bắt đầu, bỏ ngày nghỉ hằng tuần.
  Số ngày Odoo trừ phép vẫn do Odoo tính (POC-16); ở đây chỉ để điền date_to.
- Cụm mơ hồ ("đầu tháng", "cuối tuần", "Tết"...) không đoán, đưa vào
  ``ambiguous`` để trợ lý hỏi lại (AI Chatbot Research mục 8). Riêng khi câu đã có ngày cụ thể và cụm
  đó chỉ là lý do hay lời kể ("từ 03/02 đến 12/02 để về quê ăn Tết") thì bỏ qua (HTA-80).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from .request_edit import IsHoliday, drops_a_day_inside, edited_by_a_day, edited_range, no_holidays

WEEKDAY_NAMES = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")
DEFAULT_REST_DAYS = frozenset({5, 6})  # thứ Bảy, Chủ nhật — như leave_rules.HolidayPolicy
MAX_DURATION_DAYS = 90  # giống leave_rules.MAX_REQUEST_DAYS

# Từ chỉ thứ sau khi bỏ dấu -> chỉ số weekday(); kèm các cách viết gốc được chấp nhận,
# để "thứ tự" (order) không bị hiểu thành "thứ tư".
_WEEKDAY_WORDS = {
    "hai": (0, {"hai"}),
    "ba": (1, {"ba"}),
    "tu": (2, {"tư", "tu"}),
    "nam": (3, {"năm", "nam"}),
    "sau": (4, {"sáu", "sau"}),
    "bay": (5, {"bảy", "bay", "bẩy"}),
}
_NUMBER_WORDS = {
    "mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6,
    "bay": 7, "tam": 8, "chin": 9, "muoi": 10,
}

_L = r"(?<![\w/\-])"
_R = r"(?![\w/\-])"
_WEEK_MOD = r"tuan\s+sau\s+nua|tuan\s+sau|tuan\s+toi|tuan\s+nay|tuan\s+truoc|sap\s+toi|nay|toi"

_RE_ISO = re.compile(rf"{_L}(\d{{4}})-(\d{{1,2}})-(\d{{1,2}}){_R}")
_RE_RANGE_SHARED = re.compile(
    rf"{_L}(?:ngay\s+)?(\d{{1,2}})\s*(?:den|toi|-|–)\s*(?:ngay\s+)?"
    rf"(\d{{1,2}})(?:[/-]|\s+thang\s+)(\d{{1,2}})(?:(?:[/-]|\s+nam\s+)(\d{{2,4}}))?{_R}"
)
# "18 và 19 tháng 1", "18, 19, 20/1": các ngày đứng trước dùng chung tháng với ngày cuối. "thứ 2, 4/1" thì không phải.
_RE_LIST_SHARED = re.compile(
    rf"{_L}(?<!thu)(?<!thu\s)(\d{{1,2}}(?:(?:\s*,\s*(?:va\s+)?|\s+va\s+)(?:ngay\s+)?\d{{1,2}})+)"
    rf"(?:[/-]|\s+thang\s+)(\d{{1,2}})(?:(?:[/-]|\s+nam\s+)(\d{{2,4}}))?{_R}"
)
_RE_DMY = re.compile(rf"{_L}(\d{{1,2}})[/-](\d{{1,2}})(?:[/-](\d{{2,4}}))?{_R}")
_RE_DMY_WORDS = re.compile(
    rf"{_L}ngay\s+(\d{{1,2}})\s+thang\s+(\d{{1,2}})(?:\s+(?:nam\s+)?(\d{{4}}))?{_R}"
)
_RE_WEEKDAY = re.compile(
    rf"{_L}(?:thu\s*(hai|ba|tu|nam|sau|bay|[2-7])|(chu\s+nhat|cn)|t([2-7]))"
    rf"(?:\s+({_WEEK_MOD}))?{_R}"
)
_RE_RELATIVE = re.compile(
    rf"{_L}(?:(?:buoi\s+)?(sang|chieu)\s+)?"
    rf"(hom\s+nay|ngay\s+mai|ngay\s+mot|ngay\s+kia|hom\s+qua|nay|mai|mot)"
    rf"(?:\s+(sang|chieu))?{_R}"
)
_RE_AMBIGUOUS = re.compile(
    rf"{_L}(dau\s+tuan(?:\s+sau|\s+toi)?|cuoi\s+tuan(?:\s+nay|\s+sau|\s+toi)?|"
    rf"dau\s+thang(?:\s+sau|\s+toi)?|giua\s+thang(?:\s+sau|\s+toi)?|"
    rf"cuoi\s+thang(?:\s+nay|\s+sau|\s+toi)?|thang\s+sau|thang\s+toi|"
    rf"dip\s+tet|nghi\s+tet|tet){_R}"
)
# "Tết dương lịch" là đúng một ngày, 01/01. "Tết", "nghỉ Tết" thì vẫn mơ hồ.
_RE_NEW_YEAR = re.compile(rf"{_L}(?:ngay\s+)?tet\s+(?:duong(?:\s+lich)?|tay)(?:\s+(?:nam\s+)?(\d{{4}}))?{_R}")
_RE_NOT_ON_THE_DAY = re.compile(r"(?:truoc|sau|gan|quanh|tu|den|het)\s+(?:dip\s+|le\s+)*$")
_RE_WEEK = re.compile(rf"{_L}(?:ca\s+)?tuan\s+(sau\s+nua|sau|toi|nay|truoc){_R}")
_RE_DAY_ONLY = re.compile(rf"{_L}ngay\s+(\d{{1,2}}){_R}")
_RE_DURATION = re.compile(
    rf"{_L}(\d{{1,2}}|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi|nua)\s+(?:ngay|hom){_R}(?!\s*\d)"
)

_GAP_SAME_DAY = re.compile(r"^[\s,(]*(?:ngay\s*)?$")
_GAP_LIST = re.compile(r"^\s*(?:va|,|den|toi|-|–|hoac)\s*$")
_GAP_RANGE = re.compile(r"^\s*(?:den|toi|-|–|~)\s*(?:het\s+)?(?:ngay\s+)?$")


@dataclass(frozen=True)
class DateMention:
    """Một cụm chỉ ngày trong câu, đã quy đổi."""

    text: str  # nguyên văn trong câu người dùng
    start: date
    end: date
    kind: str  # absolute | relative | weekday | week | range
    part: str | None = None  # am | pm | half (nửa ngày, chưa rõ buổi)
    pos: int = 0
    stop: int = 0
    weekday_mod: str | None = field(default=None, compare=False)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "date_from": self.start.isoformat(),
            "date_to": self.end.isoformat(),
            "kind": self.kind,
            "part": self.part,
        }


@dataclass
class NormalizedDates:
    """Kết quả chuẩn hóa một câu."""

    today: date
    mentions: list[DateMention]
    ambiguous: list[str]
    warnings: list[str]
    duration_days: float | None = None
    carried: bool = False  # True: câu hiện tại không nêu ngày, đây là ngày ở lượt trước (HTA-72)
    # "18/01 và 22/01": hai lần nghỉ rời nhau, gộp thành một khoảng thì xin thừa ngày ở giữa.
    separate: bool = False
    # "29/02/2027", "31/4": chữ là ngày nhưng lịch không có. Không hỏi lại thì mô hình tự lấy ngày gần đó (HTA-72).
    invalid: tuple[str, ...] = ()
    # Python đã tính lời sửa ("giảm bớt 1 ngày") vào khoảng đang nói: khoảng này đúng hơn ngày mô hình tự cộng trừ.
    edited: bool = False

    def span(self) -> tuple[date, date] | None:
        """Khoảng ngày bao trùm mọi cụm đã quy đổi; None nếu không có cụm nào."""
        if not self.mentions:
            return None
        return min(m.start for m in self.mentions), max(m.end for m in self.mentions)

    def matches(self, date_from: str | date, date_to: str | date) -> bool:
        """Ngày mô hình điền vào công cụ có khớp đúng khoảng đã quy đổi không.

        Trả True khi câu không có cụm ngày nào (không có gì để đối chiếu)."""
        span = self.span()
        if span is None:
            return True
        try:
            got = (_as_date(date_from), _as_date(date_to))
        except ValueError:
            return False
        return got == span

    def prompt_hint(self) -> str:
        """Đoạn văn chèn vào system prompt trước khi gọi mô hình. Rỗng nếu không có gì."""
        if self.invalid:
            names = ", ".join(f'"{text}"' for text in self.invalid)
            return (f"Người dùng nêu {names}, lịch không có ngày này. Không tự đổi sang ngày khác; nói rõ là lịch "
                    "không có ngày đó và hỏi lại.")
        if not self.mentions and not self.ambiguous:
            return ""
        lines = [
            f"Ngày người dùng nêu ở lượt trước, hệ thống đã tính sẵn (hôm nay {_fmt(self.today)}). Câu hiện tại "
            "nói tiếp việc đó thì dùng đúng các ngày này khi điền công cụ; sang việc khác thì bỏ qua:"
            if self.carried else
            f"Quy đổi ngày do hệ thống tính sẵn (hôm nay {_fmt(self.today)}). "
            "Dùng đúng các ngày này khi điền công cụ, không tự tính lại:"
        ]
        for m in self.mentions:
            when = _fmt(m.start) if m.start == m.end else f"{_fmt(m.start)} đến {_fmt(m.end)}"
            part = {"am": ", buổi sáng", "pm": ", buổi chiều", "half": ", nửa ngày"}.get(m.part or "", "")
            lines.append(f'- "{m.text}" → {when}{part}')
        if self.ambiguous:
            joined = ", ".join(f'"{a}"' for a in self.ambiguous)
            lines.append(
                f"Cụm ngày chưa rõ: {joined}.\n"
                "+ Câu hỏi chỉ để tra cứu (ngày lễ, lịch nghỉ của nhóm): gọi công cụ ngay với khoảng ngày bao trùm "
                "cụm đó, không hỏi lại, và nói rõ khoảng đã tra trong câu trả lời.\n"
                "+ Người dùng xin nghỉ hoặc kiểm tra ngày nghỉ của mình: phải hỏi lại, không tự đoán.")
        for w in self.warnings:
            lines.append(f"Lưu ý: {w}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        span = self.span()
        return {
            "today": self.today.isoformat(),
            "dates": [m.to_dict() for m in self.mentions],
            "date_from": span[0].isoformat() if span else None,
            "date_to": span[1].isoformat() if span else None,
            "duration_days": self.duration_days,
            "ambiguous": list(self.ambiguous),
            "warnings": list(self.warnings),
            "invalid": list(self.invalid),
        }


def normalize_dates(
    text: str,
    today: date,
    *,
    rest_days: frozenset[int] = DEFAULT_REST_DAYS,
) -> NormalizedDates:
    """Tìm và quy đổi mọi cụm chỉ ngày trong ``text`` theo ngày ``today``."""
    original = unicodedata.normalize("NFC", text or "")
    folded = _fold(original)
    taken: list[tuple[int, int]] = []
    mentions: list[DateMention] = []
    ambiguous: list[str] = []
    vague: list[tuple[int, int]] = []
    warnings: list[str] = []
    durations: list[tuple[int, int, float]] = []
    invalid: list[str] = []

    def reject(m: re.Match):
        a, b = m.span()
        taken.append((a, b))
        invalid.append(original[a:b])
        warnings.append(f'"{original[a:b]}" không phải ngày hợp lệ.')

    def free(m: re.Match) -> bool:
        a, b = m.span()
        if any(a < y and x < b for x, y in taken):
            return False
        taken.append((a, b))
        return True

    def add(m: re.Match, start: date, end: date, kind: str, part: str | None = None, mod: str | None = None):
        a, b = m.span()
        mentions.append(DateMention(original[a:b], start, end, kind, part, a, b, mod))

    # 1. ISO yyyy-mm-dd
    for m in _RE_ISO.finditer(folded):
        d = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d is None:
            reject(m)
        elif free(m):
            add(m, d, d, "absolute")

    # 2. "từ 28 đến 30/12": ngày đầu dùng chung tháng với ngày cuối
    for m in _RE_RANGE_SHARED.finditer(folded):
        d1, d2, mo, yr = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
        if not _is_free(m, taken):
            continue
        end = _resolve_dm(d2, mo, yr, today)
        start = _range_start(d1, end) if end else None
        if start is None:
            reject(m)
            continue
        if free(m):
            add(m, start, end, "range")

    for m in _RE_LIST_SHARED.finditer(folded):
        days = _resolve_list(re.findall(r"\d+", m.group(1)), int(m.group(2)), m.group(3), today)
        if not _is_free(m, taken):
            continue
        if not all(days):
            reject(m)
        else:
            free(m)
            for i, d in enumerate(days):
                # Các ngày cùng một cụm chữ; ``pos`` tăng dần để giữ thứ tự khi sắp xếp.
                mentions.append(DateMention(
                    original[m.start():m.end()], d, d, "absolute", None, m.start() + i, m.end()))

    # 3. dd/mm[/yyyy]; riêng "1/2 ngày" là nửa ngày, không phải mùng 1 tháng 2
    for m in _RE_DMY.finditer(folded):
        if not _is_free(m, taken):
            continue
        if m.group(0) == "1/2" and re.match(r"\s*(?:ngay|hom|buoi)", folded[m.end():]):
            taken.append(m.span())
            durations.append((m.start(), m.end(), 0.5))
            continue
        d = _resolve_dm(int(m.group(1)), int(m.group(2)), m.group(3), today)
        if d is None:
            reject(m)
            continue
        free(m)
        add(m, d, d, "absolute")

    # 4. "ngày 20 tháng 1 năm 2027"
    for m in _RE_DMY_WORDS.finditer(folded):
        if not _is_free(m, taken):
            continue
        d = _resolve_dm(int(m.group(1)), int(m.group(2)), m.group(3), today)
        if d is None:
            reject(m)
            continue
        free(m)
        add(m, d, d, "absolute")

    # 5. thứ trong tuần, có thể kèm "này / tuần sau / tới"
    for m in _RE_WEEKDAY.finditer(folded):
        wd = _weekday_from_match(m, original)
        if wd is None or not _is_free(m, taken):
            continue
        mod = _norm_mod(m.group(4))
        free(m)
        d = _resolve_weekday(wd, mod, today)
        add(m, d, d, "weekday", mod=mod)

    # 6. hôm nay, mai, mốt, hôm qua, sáng/chiều nay...
    for m in _RE_RELATIVE.finditer(folded):
        if not _is_free(m, taken):
            continue
        word = re.sub(r"\s+", " ", m.group(2))
        a2 = m.start(2)
        orig_word = original[a2:a2 + len(m.group(2))]
        part_word = m.group(1) or m.group(3)
        if word == "nay" and not part_word:
            continue  # "nay" đứng một mình dễ là "này"
        if word in ("mot", "ngay mot") and "mốt" not in orig_word.lower():
            continue  # "một" (số 1), không phải "mốt"
        if word == "mai" and _looks_like_name(original, a2):
            continue  # tên riêng "Mai"
        offset = {"hom nay": 0, "nay": 0, "mai": 1, "ngay mai": 1, "mot": 2,
                  "ngay mot": 2, "ngay kia": 2, "hom qua": -1}[word]
        part = {"sang": "am", "chieu": "pm"}.get(part_word or "")
        free(m)
        d = today + timedelta(days=offset)
        add(m, d, d, "relative", part)

    # "sau Tết dương lịch", "nghỉ 3 ngày Tết dương lịch", "Tết dương lịch từ 31/12 đến 04/01": không phải đúng ngày đó.
    for m in _RE_NEW_YEAR.finditer(folded):
        if not free(m):
            continue
        if _RE_NOT_ON_THE_DAY.search(folded[:m.start()]) or _names_a_length(folded, m):
            vague.append(m.span())
        elif not mentions:
            d = date(int(m.group(1)), 1, 1) if m.group(1) else _next_new_year(today)
            add(m, d, d, "absolute")

    # 7. cụm mơ hồ: không đoán, ghi lại để hỏi lại
    for m in _RE_AMBIGUOUS.finditer(folded):
        if free(m):
            vague.append(m.span())

    # 8. "tuần sau", "cả tuần này": các ngày làm việc của tuần đó
    for m in _RE_WEEK.finditer(folded):
        if not free(m):
            continue
        weeks = {"nay": 0, "sau": 1, "toi": 1, "sau nua": 2, "truoc": -1}[re.sub(r"\s+", " ", m.group(1))]
        monday = today - timedelta(days=today.weekday()) + timedelta(weeks=weeks)
        days = [monday + timedelta(days=i) for i in range(7) if (monday + timedelta(days=i)).weekday() not in rest_days]
        if days:
            add(m, days[0], days[-1], "week")

    # 9. "ngày 25": tháng này nếu chưa qua, không thì tháng sau
    for m in _RE_DAY_ONLY.finditer(folded):
        if not _is_free(m, taken):
            continue
        d = _resolve_day_only(int(m.group(1)), today)
        if d is None:
            reject(m)
            continue
        free(m)
        add(m, d, d, "absolute")

    # 10. "2 ngày", "hai hôm", "nửa ngày"
    for m in _RE_DURATION.finditer(folded):
        if not _is_free(m, taken):
            continue
        word = m.group(1)
        if folded[max(0, m.start() - 5):m.start()].endswith("phep "):
            continue  # "phép năm ngày 21/12": "năm" là phép năm, không phải số 5
        n = 0.5 if word == "nua" else float(word) if word.isdigit() else float(_NUMBER_WORDS[word])
        if 0 < n <= MAX_DURATION_DAYS:
            free(m)
            durations.append((m.start(), m.end(), n))

    mentions.sort(key=lambda x: x.pos)
    mentions = _drop_corrected(mentions, original)
    mentions = _merge_weekday_with_absolute(mentions, folded, original, ambiguous, warnings)
    mentions = _inherit_week_modifier(mentions, folded, today)
    pinned = bool(mentions) and all(_is_pinned(m) for m in mentions)
    mentions = _pair_ranges(mentions, folded, original, warnings)

    duration_days = None
    if durations:
        duration_days = durations[0][2]
        mentions = _apply_duration(mentions, durations[0], rest_days, warnings)

    open_start = duration_days is None and any(
        m.start == m.end and _RE_FROM.search(original[:m.pos].lower()) for m in mentions)
    ambiguous += [original[a:b] for a, b in vague
                  if not pinned or open_start or _is_leave_time(original, a, b, mentions)]

    for m in mentions:
        if m.end < today:
            warnings.append(f'"{m.text}" là ngày đã qua ({_fmt(m.end)}).')
        elif m.start == m.end and m.start.weekday() in rest_days and m.kind != "relative":
            warnings.append(f'"{m.text}" rơi vào {WEEKDAY_NAMES[m.start.weekday()]}, ngày nghỉ hằng tuần.')

    return NormalizedDates(today, mentions, ambiguous, warnings, duration_days,
                           separate=_are_separate(mentions, original, rest_days), invalid=tuple(invalid))


# ---------------------------------------------------------------- câu nối tiếp (HTA-72)

# "đến thứ tư": câu chỉ nêu ngày cuối. So trên chữ có dấu vì "tới" bỏ dấu thì trùng "tôi".
_RE_ONLY_END = re.compile(r"(?:^|\s)(?:đến|tới|den)\s+(?:hết\s+|het\s+)?(?:ngày\s+|ngay\s+)?$")
# "còn 5 ngày", "được 12 ngày": đang nói số dư, không phải số ngày muốn nghỉ.
_RE_NOT_A_LENGTH = re.compile(r"(?<!\w)(?:còn|đã|được|duoc|mấy|bao nhiêu|mỗi)(?!\w)|(?<!\w)con\s*$")


# Lý do nghỉ ở câu sau: "phép năm, về quê ăn Tết". Có ý đổi ngày thì không tính là lý do.
_RE_REASON = re.compile(r"(?<!\w)(?:lý do|lí do|ly do|vì|vi|do|để|de|về|ve|ăn|an|đón|don|đi|di|chơi|choi)(?!\w)")
# "kéo dài thêm 1 ngày", "nghỉ 2 ngày nữa": cộng vào khoảng đang nói, không phải nghỉ tổng cộng ngần ấy ngày.
_RE_MORE_BEFORE = re.compile(r"(?<!\w)(?:thêm|them)\s+(?:khoảng\s+|khoang\s+)?$")
_RE_MORE_AFTER = re.compile(r"^\s*(?:nữa|nua)(?!\w)")
_RE_CHANGE = re.compile(r"(?<!\w)(?:đổi|doi|dời|chuyển|chuyen|lùi|lui|sang|thay)(?!\w)")


def _only_a_reason(text: str) -> bool:
    """Câu nối tiếp không nêu ngày, chỉ có cụm mơ hồ nằm trong lý do (HTA-80)."""
    original = unicodedata.normalize("NFC", text)
    lowered = original.lower()
    if _RE_CHANGE.search(lowered):
        return False
    spans = [m.span() for m in _RE_AMBIGUOUS.finditer(_fold(original))]
    return bool(spans) and all(
        _RE_REASON.search(lowered[:a]) and not _is_leave_time(original, a, b, [], after_date=True) for a, b in spans)


def continue_dates(previous: NormalizedDates | None, current: NormalizedDates, text: str,
                   is_holiday: IsHoliday = no_holidays) -> NormalizedDates:
    """Ngày đang nói tới sau câu ``text``, khi ở các lượt trước đã có ``previous``.

    Lập đơn qua nhiều câu thì mỗi câu thường chỉ nêu một phần: "nghỉ thứ hai tuần sau", rồi "phép năm",
    rồi "đến thứ tư". Nếu chỉ xét câu cuối thì không còn gì để đối chiếu với ngày mô hình điền. Chỉ ghép
    khi chắc ý; còn lại lấy ngày của câu mới, mô hình điền khác thì trợ lý hỏi lại."""
    length = _requested_length(current, text)
    current = replace(current, duration_days=length)
    if current.invalid:
        return current
    edited = _apply_edit(previous, current, text, is_holiday)
    if edited is not None:
        return edited
    if previous is None:
        return current

    if current.mentions:
        only = current.mentions[0] if len(current.mentions) == 1 else None
        if only is None or only.start != only.end:
            return current
        if previous.mentions:
            if not _RE_ONLY_END.search(_before(text, only)):
                return current
            start, end = previous.span()[0], only.end
            while end < start and only.kind == "weekday" and only.weekday_mod is None:
                end += timedelta(days=7)
            if end < start:
                return current
            said = f"{previous.mentions[0].text} đến {only.text}"
            return replace(current, mentions=[replace(only, text=said, start=start, end=end, kind="range")])
        pending = previous.duration_days  # "nghỉ 2 ngày" rồi "thứ hai tuần sau"
        if length is None and pending:
            return _with_length(current, only, pending)
        return current

    if current.ambiguous and previous.mentions and not previous.ambiguous and _only_a_reason(text):
        current = replace(current, ambiguous=[])
    if current.ambiguous:
        return replace(current, duration_days=length or previous.duration_days)
    if length is None:
        return replace(previous, today=current.today, carried=True)
    if previous.mentions and length == int(length) and _asks_for_more(text):
        return _extend(replace(previous, today=current.today), int(length))
    if len(previous.mentions) == 1 and previous.mentions[0].kind != "week":  # "nghỉ thứ hai" rồi "2 ngày"
        only = previous.mentions[0]
        return _with_length(replace(previous, today=current.today), replace(only, end=only.start), length)
    if previous.mentions:
        return replace(previous, today=current.today, carried=True)
    return replace(current, ambiguous=previous.ambiguous)


def exact_dates(today: date, start: date, end: date) -> NormalizedDates:
    """Một khoảng ngày Python đã biết chắc: đã áp lời sửa, người dùng vừa xác nhận, hoặc lấy từ thẻ trước."""
    text = f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    mention = DateMention(text, start, end, "absolute" if start == end else "range")
    return NormalizedDates(today, [mention], [], [], edited=True)


def _apply_edit(previous: NormalizedDates | None, current: NormalizedDates, text: str,
                is_holiday: IsHoliday) -> NormalizedDates | None:
    """Khoảng sau lời sửa; None khi câu không sửa gì. Câu tự nêu cả khoảng ("đơn từ 04/01 đến 08/01, giảm còn 4 ngày")
    thì sửa trên khoảng đó, không thì sửa trên khoảng của lượt trước."""
    if current.ambiguous or current.separate or len(current.mentions) > 1:
        return None
    only = current.mentions[0] if current.mentions else None
    week_only = only is not None and only.kind == "week"  # "dời sang tuần sau"
    if only is not None and not week_only and only.start != only.end:
        new = edited_range(text, only.start, only.end, current.today, is_holiday)
    elif previous is None or not previous.mentions or previous.ambiguous or previous.separate:
        return None
    else:
        start, end = previous.span()
        if only is None or week_only:
            new = edited_range(text, start, end, current.today, is_holiday)
        else:
            before, day = _before(text, only), only.start
            if only.kind == "weekday" and only.weekday_mod is None:  # "bỏ thứ sáu" là thứ Sáu của đơn đang nói
                ahead = start + timedelta(days=(day.weekday() - start.weekday()) % 7)
                day = ahead if ahead <= end else day
            if drops_a_day_inside(before, day, start, end):
                return replace(current, separate=True)
            new = edited_by_a_day(before, day, start, end, is_holiday)
    return None if new is None else exact_dates(current.today, *new)


def _names_a_length(folded: str, new_year: re.Match) -> bool:
    """Câu có nói nghỉ mấy ngày không. "phép năm ngày Tết dương lịch": "năm" là phép năm, không phải số 5."""
    rest = f"{folded[:folded.index('tet', new_year.start())]}# {folded[new_year.end():]}"
    return any(not rest[:m.start()].endswith("phep ") for m in _RE_DURATION.finditer(rest))


def _next_new_year(today: date) -> date:
    return today if (today.month, today.day) == (1, 1) else date(today.year + 1, 1, 1)


def _before(text: str, mention: DateMention) -> str:
    return unicodedata.normalize("NFC", text)[:mention.pos].lower()


def _requested_length(dates: NormalizedDates, text: str) -> float | None:
    """Số ngày muốn nghỉ nêu trong câu; None khi con số đó đang nói về số dư hay quy định."""
    if dates.duration_days is None:
        return None
    original = unicodedata.normalize("NFC", text)
    found = _RE_DURATION.search(_fold(original))
    before = original[:found.start()].lower() if found else original.lower()
    return None if _RE_NOT_A_LENGTH.search(before) else dates.duration_days


def _asks_for_more(text: str) -> bool:
    original = unicodedata.normalize("NFC", text)
    found = _RE_DURATION.search(_fold(original))
    lowered = original.lower()
    return bool(found) and bool(
        _RE_MORE_BEFORE.search(lowered[:found.start()]) or _RE_MORE_AFTER.search(lowered[found.end():]))


def _extend(dates: NormalizedDates, days: int) -> NormalizedDates:
    """Kéo dài khoảng đang nói thêm ``days`` ngày làm việc."""
    start, end = dates.span()
    while days:
        end += timedelta(days=1)
        if end.weekday() not in DEFAULT_REST_DAYS:
            days -= 1
    text = f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"
    mention = replace(dates.mentions[0], text=text, start=start, end=end, kind="range")
    return replace(dates, mentions=[mention], separate=False, duration_days=None)


def _with_length(dates: NormalizedDates, mention: DateMention, days: float) -> NormalizedDates:
    warnings = list(dates.warnings)
    mentions = _apply_duration([mention], (0, 0, days), DEFAULT_REST_DAYS, warnings)
    text = f"{mention.text}, {days:g} ngày"
    return replace(dates, mentions=[replace(mentions[0], text=text)], warnings=warnings, duration_days=days)


# ---------------------------------------------------------------- hậu xử lý


# Nối cụm mơ hồ với ngày thành một khoảng hay một danh sách. So trên chữ có dấu vì "tới" bỏ dấu thì trùng "tôi".
_RE_FROM = re.compile(r"(?<!\w)(?:từ|tu)\s+(?:ngày\s+|ngay\s+)?$")
_RE_LEADS_TO = re.compile(r"(?<!\w)(?:đến|den|tới|toi|hết|het|sang|qua)\s+(?:hết\s+|het\s+|tận\s+|tan\s+)?$")
_RE_GOES_ON = re.compile(r"^\s*(?:đến|den|tới|toi|-|–)\s*(?:hết\s+|het\s+)?(?:ngày\s+|ngay\s+)?$")
_RE_AND = re.compile(r"^[\s,]*(?:và|va|với|voi|hoặc|hoac|hay|cùng|cung)\s+(?:cả\s+|ca\s+|ngày\s+|ngay\s+)*$")
_RE_TAKES_OFF = re.compile(r"(?<!\w)(?:nghỉ|nghi)\s+(?:vào\s+|vao\s+|cả\s+|ca\s+|thêm\s+|them\s+)*$")


def _is_pinned(mention: DateMention) -> bool:
    """Cụm ngày tự nó chỉ đúng một ngày. "ngày 5" và "thứ hai" thì chưa: "ngày 5 tháng sau", "thứ hai đầu tháng sau"
    còn phụ thuộc cụm mơ hồ đi kèm."""
    if mention.kind in ("weekday", "week"):
        return mention.kind == "weekday" and mention.weekday_mod is not None
    return not _RE_DAY_ONLY.fullmatch(_fold(mention.text))


def _is_leave_time(original: str, start: int, stop: int, mentions, after_date: bool = False) -> bool:
    """Cụm mơ hồ ở ``start:stop`` là một phần thời gian xin nghỉ, không phải lý do hay lời kể.

    "từ 28/12 đến Tết", "28/12 và cuối tuần sau", "không nghỉ 28/12 nữa, nghỉ cuối tuần sau" đều phải hỏi lại."""
    lowered = original.lower()
    before = lowered[:start]
    if _RE_LEADS_TO.search(before):
        return True
    is_tet = _fold(original[start:stop]).endswith("tet")  # "nghỉ Tết" là lý do, không phải mốc ngày
    if not is_tet and _RE_TAKES_OFF.search(before) and (after_date or any(m.stop <= start for m in mentions)):
        return True
    for m in mentions:
        if m.stop <= start:
            gap = lowered[m.stop:start]
            if _RE_AND.match(gap) or (gap.strip() == "," and not lowered[stop:].strip(" .!?")):
                return True
        elif m.pos >= stop:
            gap = lowered[stop:m.pos]
            if _RE_AND.match(gap) or _RE_GOES_ON.match(gap):
                return True
    return False


def _merge_weekday_with_absolute(mentions, folded, original, ambiguous, warnings):
    """"thứ hai ngày 22/12" hoặc "22/12 (thứ hai)": giữ ngày cụ thể, báo nếu lệch thứ."""
    out: list[DateMention] = []
    skip = set()
    for i, m in enumerate(mentions):
        if i in skip:
            continue
        nxt = mentions[i + 1] if i + 1 < len(mentions) else None
        if nxt and {m.kind, nxt.kind} == {"weekday", "absolute"} and _GAP_SAME_DAY.match(folded[m.stop:nxt.pos]):
            wd_m, abs_m = (m, nxt) if m.kind == "weekday" else (nxt, m)
            said = _weekday_of_text(wd_m.text)
            if said is not None and said != abs_m.start.weekday():
                ambiguous.append(original[m.pos:nxt.stop])
                warnings.append(
                    f"{abs_m.start.isoformat()} là {WEEKDAY_NAMES[abs_m.start.weekday()]}, "
                    f"không phải {WEEKDAY_NAMES[said]} như người dùng nói."
                )
            out.append(replace(abs_m, text=original[m.pos:nxt.stop], pos=m.pos, stop=nxt.stop))
            skip.add(i + 1)
        else:
            out.append(m)
    return out


def _inherit_week_modifier(mentions, folded, today):
    """"thứ năm và thứ sáu tuần này": thứ đứng trước nhận "tuần này" của thứ đứng sau."""
    out = list(mentions)
    for i in range(len(out) - 2, -1, -1):
        cur, nxt = out[i], out[i + 1]
        if (cur.kind == "weekday" and nxt.kind == "weekday" and cur.weekday_mod is None
                and nxt.weekday_mod is not None and _GAP_LIST.match(folded[cur.stop:nxt.pos])):
            d = _resolve_weekday(cur.start.weekday(), nxt.weekday_mod, today)
            out[i] = replace(cur, start=d, end=d, weekday_mod=nxt.weekday_mod)
    return out


def _pair_ranges(mentions, folded, original, warnings):
    """Hai ngày nối bằng "đến / tới / -" thành một khoảng."""
    out: list[DateMention] = []
    i = 0
    while i < len(mentions):
        m = mentions[i]
        nxt = mentions[i + 1] if i + 1 < len(mentions) else None
        if (nxt and m.start == m.end and nxt.start == nxt.end
                and m.kind != "week" and nxt.kind != "week"
                and _GAP_RANGE.match(folded[m.stop:nxt.pos])):
            start, end = m.start, nxt.end
            if end < start and nxt.kind == "absolute" and not re.search(r"\d{4}", nxt.text):
                end = _safe_date(end.year + 1, end.month, end.day) or end
            pos = m.pos - 3 if folded[max(0, m.pos - 3):m.pos] == "tu " else m.pos
            text = original[pos:nxt.stop]
            if end < start:
                warnings.append(f'"{text}": ngày kết thúc trước ngày bắt đầu.')
            out.append(DateMention(text, start, end, "range", m.part or nxt.part, pos, nxt.stop))
            i += 2
            continue
        out.append(m)
        i += 1
    return out


# "08/03, à không, 09/03": ngày trước đã bị chính người dùng bỏ. So trên chữ có dấu.
_RE_CORRECTED = re.compile(
    r"(?<!\w)(?:à không|à nhầm|a khong|a nham|nhầm|nham|nói lại|sửa lại|sửa thành|đổi lại|đổi thành|đổi sang|"
    r"ý tôi là|ý mình là|ý em là|đúng ra là|chính xác là|mà là)(?!\w)")
_RE_CHANGED_FROM = re.compile(r"(?<!\w)(?:đổi|doi|dời|chuyển|chuyen)(?!\w)[^.;!?\n]*$")
_RE_CHANGED_TO = re.compile(r"^[^.;!?\n]*?(?<!\w)(?:sang|thành|thanh|qua)(?!\w)")
# Có một trong các chữ này ở giữa thì hai ngày là hai đầu của một khoảng.
_RE_ONE_RANGE = re.compile(r"(?<!\w)(?:đến|den|tới|hết|het|kết thúc|ket thuc|quay lại|đi làm lại)(?!\w)")
_RE_NEXT_LEAVE = re.compile(r"^\s*(?:[,;.]|(?:và|va|rồi|roi|hoặc|hoac|hay|còn)(?!\w))")
# "phép năm 08/03 và nghỉ ốm 09/03": hai ngày liền nhau nhưng là hai loại phép, tức hai đơn.
_RE_OTHER_TYPE = re.compile(r"(?<!\w)(?:phép|phep|ốm|om|bù|không lương|khong luong|cưới|kết hôn|thai sản)(?!\w)")


def _drop_corrected(mentions, original):
    """Bỏ các ngày đứng trước lời đính chính: "08/03, à không, 09/03", "đổi từ 08/03 sang 09/03"."""
    lowered = original.lower()
    kept = list(mentions)
    for i in range(len(mentions) - 1, 0, -1):
        before, after = mentions[i - 1], mentions[i]
        gap = lowered[before.stop:after.pos]
        moved = _RE_CHANGED_FROM.search(lowered[:before.pos]) and _RE_CHANGED_TO.search(gap)
        if _RE_CORRECTED.search(gap) or moved:
            kept = list(mentions[i:])
            break
    return kept


def _are_separate(mentions, original, rest_days) -> bool:
    """Có hai lần nghỉ nối bằng "và", dấu phẩy, "hoặc" mà ở giữa còn ngày làm việc không."""
    lowered = original.lower()
    for cur, nxt in zip(mentions, mentions[1:]):
        same_phrase = nxt.pos < cur.stop  # "18, 20/1" là một cụm chữ
        gap = lowered[cur.stop:nxt.pos]
        if not same_phrase and (not _RE_NEXT_LEAVE.match(gap) or _RE_ONE_RANGE.search(gap)):
            continue
        if not same_phrase and _RE_OTHER_TYPE.search(gap):
            return True
        between = cur.end + timedelta(days=1)
        while between < nxt.start:
            if between.weekday() not in rest_days:
                return True
            between += timedelta(days=1)
    return False


def _apply_duration(mentions, duration, rest_days, warnings):
    """"thứ hai tuần sau nghỉ 2 ngày": kéo dài ngày gần nhất thành N ngày làm việc."""
    pos, _stop, n = duration
    singles = [m for m in mentions if m.start == m.end and m.kind != "week"]
    if len(singles) != 1 or any(m.start != m.end for m in mentions):
        return mentions  # đã có khoảng, hoặc nhiều ngày: không đoán
    target = singles[0]
    if n == 0.5:
        idx = mentions.index(target)
        mentions[idx] = replace(target, part=target.part or "half")
        return mentions
    if n != int(n):
        warnings.append("Số ngày lẻ chưa hỗ trợ; trợ lý cần hỏi lại.")
        return mentions
    if target.start.weekday() in rest_days:
        warnings.append(f"Ngày bắt đầu {_fmt(target.start)} là ngày nghỉ hằng tuần.")
    end, count, d = target.start, 0, target.start
    while count < int(n):
        if d.weekday() not in rest_days:
            count += 1
            end = d
        d += timedelta(days=1)
    idx = mentions.index(target)
    mentions[idx] = replace(target, end=end, kind="range")
    return mentions


# ---------------------------------------------------------------- tiện ích


def _fold(text: str) -> str:
    """Bỏ dấu, chữ thường, giữ nguyên độ dài để vị trí khớp với câu gốc."""
    out = []
    for ch in text:
        if ch in "đĐ":
            out.append("d")
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        out.append(base.lower() if len(base.lower()) == 1 else base)
    return "".join(out)


def _is_free(m: re.Match, taken) -> bool:
    a, b = m.span()
    return not any(a < y and x < b for x, y in taken)


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _as_date(v: str | date) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v))


def _fmt(d: date) -> str:
    return f"{WEEKDAY_NAMES[d.weekday()]} {d.isoformat()}"


def _resolve_dm(day: int, month: int, year: str | None, today: date) -> date | None:
    if year:
        y = int(year)
        y = 2000 + y if y < 100 else y
        return _safe_date(y, month, day)
    best = None
    for y in (today.year - 1, today.year, today.year + 1):
        d = _safe_date(y, month, day)
        if d is None:
            continue
        key = (abs((d - today).days), d < today)
        if best is None or key < best[0]:
            best = (key, d)
    return best[1] if best else None


def _range_start(day: int, end: date) -> date | None:
    """Ngày đầu của "từ 28 đến 30/12". "từ 28 đến 3/1" thì 28 thuộc tháng trước; cách hơn hai tuần thì không đoán."""
    start = _safe_date(end.year, end.month, day)
    if start and start <= end:
        return start
    last_month = end.replace(day=1) - timedelta(days=1)
    start = _safe_date(last_month.year, last_month.month, day)
    return start if start and end - start <= timedelta(days=14) else None


def _resolve_list(days: list[str], month: int, year: str | None, today: date) -> list[date | None]:
    """Các ngày dùng chung tháng với ngày cuối. "31 và 1/1" thì 31 thuộc tháng trước, là hôm liền trước mùng 1.

    Chỉ lùi một tháng khi hai ngày cách nhau không quá một tuần: "20 và 18/1" là hai ngày cùng tháng nói ngược."""
    found = [_resolve_dm(int(days[-1]), month, year, today)]
    for day in reversed(days[:-1]):
        after = found[0]
        if after is None:
            return [None]
        d = _safe_date(after.year, after.month, int(day))
        if d is None or d > after:
            last_month = after.replace(day=1) - timedelta(days=1)
            before = _safe_date(last_month.year, last_month.month, int(day))
            if before and after - before <= timedelta(days=7):
                d = before
        found.insert(0, d)
    return found


def _resolve_day_only(day: int, today: date) -> date | None:
    if day >= today.day:
        d = _safe_date(today.year, today.month, day)
        if d:
            return d
    y, mo = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return _safe_date(y, mo, day)


def _weekday_from_match(m: re.Match, original: str) -> int | None:
    word, sunday, short = m.group(1), m.group(2), m.group(3)
    if sunday:
        return 6
    digit = word if word and word.isdigit() else short
    if digit:
        return int(digit) - 2
    wd, accepted = _WEEKDAY_WORDS[word]
    a = m.start(1)
    if original[a:a + len(word)].lower() not in accepted:
        return None  # ví dụ "thứ tự"
    return wd


def _weekday_of_text(text: str) -> int | None:
    m = _RE_WEEKDAY.search(_fold(text))
    return _weekday_from_match(m, unicodedata.normalize("NFC", text)) if m else None


def _norm_mod(mod: str | None) -> str | None:
    if not mod:
        return None
    mod = re.sub(r"\s+", " ", mod)
    return {"tuan toi": "tuan sau", "toi": "toi", "sap toi": "toi", "nay": "tuan nay"}.get(mod, mod)


def _resolve_weekday(wd: int, mod: str | None, today: date) -> date:
    monday = today - timedelta(days=today.weekday())
    weeks = {"tuan nay": 0, "tuan sau": 1, "tuan sau nua": 2, "tuan truoc": -1}.get(mod or "")
    if weeks is not None:
        return monday + timedelta(weeks=weeks, days=wd)
    ahead = (wd - today.weekday()) % 7 or 7  # lần gần nhất sau hôm nay
    return today + timedelta(days=ahead)


def _looks_like_name(original: str, pos: int) -> bool:
    """"Mai" viết hoa giữa câu là tên người; đầu câu hoặc viết thường là "ngày mai"."""
    if not original[pos:pos + 1].isupper():
        return False
    before = original[:pos].rstrip()
    return bool(before) and before[-1] not in ".!?\n:"
