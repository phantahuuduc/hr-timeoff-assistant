"""Tách tài liệu quy chế thành đoạn để lập chỉ mục.

Truy vết: HTA-15 → REQ-RAG-01 → SDS 2.5, 4.5, 5.3.1 → T-RAG-03.

Thuần Python: nhận các khối văn bản đã trích từ DOCX (HTA-14), trả về các đoạn. Không đọc tệp, không gọi mạng.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Protocol

TARGET_TOKENS = 400
OVERLAP_TOKENS = 60
# Đo bằng bộ mã hóa của text-embedding-3-small trên 634 đoạn tiếng Việt trong tài liệu dự án: 1 token
# ứng với khoảng 2,2 ký tự, 90% số đoạn lệch dưới 18%. Mô hình nhận tới 8.191 token nên ước lượng là đủ,
# không cần thêm thư viện tiktoken vào ảnh Odoo.
CHARS_PER_TOKEN = 2.2
# Tiêu đề dài hơn mức này thì chỉ gắn phần đầu, để tiêu đề không chiếm hết chỗ của nội dung.
MAX_TITLE_TOKENS = 80

# Nhiều quy chế gõ "Điều 5. ..." bằng chữ đậm thay vì dùng kiểu Heading của Word.
_CLAUSE = re.compile(r"(Điều\s+\d+[a-zđ]?)\s*[.:]", re.IGNORECASE)
# Tiêu đề chỉ để gom nhóm, tự nó không phải quy định.
_CONTAINER = re.compile(r"(Phần|Chương|Mục)\s+([IVXLC]+|\d+)\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.;:!?…])\s+|\n")


class Block(Protocol):
    """Một khối văn bản của tài liệu, theo đúng thứ tự trong tệp."""

    kind: str  # "heading", "paragraph" hoặc "table"
    text: str


@dataclass(frozen=True)
class Chunk:
    index: int
    section_title: str
    content: str
    page: int = 0  # DOCX không lưu số trang; 0 nghĩa là không có
    # Đoạn bắt đầu bằng phần lặp lại từ cuối đoạn trước, dài bấy nhiêu ký tự.
    overlap: int = 0

    @property
    def index_text(self) -> str:
        """Nội dung đem tạo embedding: tiêu đề mục đứng đầu. "Được nghỉ 03 ngày" không có nghĩa nếu
        tách khỏi tiêu đề "Nghỉ việc riêng hưởng nguyên lương"."""
        if not self.section_title or self.content.startswith(self.section_title):
            return self.content
        return f"{self.section_title}\n{self.content}"

    @property
    def token_count(self) -> int:
        return estimate_tokens(self.index_text)


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def normalize(text: str) -> str:
    """Gộp khoảng trắng, giữ xuống dòng. Đưa dấu tiếng Việt về dạng dựng sẵn (NFC): "ế" gõ bằng hai kiểu
    khác nhau trông giống nhau nhưng cho ra embedding khác nhau."""
    text = unicodedata.normalize("NFC", text)
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def split(blocks: Iterable[Block], *, target: int = TARGET_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[Chunk]:
    """Cắt theo mục trước, theo đoạn văn sau, cuối cùng mới theo câu.

    - Một đoạn không bao giờ chứa hai mục, để trích dẫn luôn đúng điều khoản.
    - Mục dài hơn ``target`` thì cắt tiếp, đoạn sau lặp lại khoảng ``overlap`` token cuối đoạn trước.
    - Bảng cắt theo dòng và lặp lại dòng tiêu đề bảng thay cho phần chồng lấn.
    """
    chunks: list[Chunk] = []
    for title, body in _sections(blocks):
        room = target - (estimate_tokens(title) + 1 if title else 0)
        for content, repeated in _pack(body, room, overlap):
            chunks.append(Chunk(len(chunks), title, content, overlap=repeated))
    return chunks


# ------------------------------------------------------------------ chia mục


def _sections(blocks: Iterable[Block]) -> list[tuple[str, list[tuple[str, str]]]]:
    """Trả ``(tiêu đề, [(loại khối, nội dung)])``."""
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    title, body = "", []

    def close():
        if body:
            sections.append((title, body))
        elif title and not _CONTAINER.match(title):
            # "Điều 9. Quy chế có hiệu lực từ 01/01/2027" chỉ có một dòng: chính tiêu đề là quy định.
            sections.append((title, [("paragraph", title)]))

    for block in blocks:
        text = normalize(block.text)
        if not text:
            continue
        kind = block.kind
        clause = _CLAUSE.match(text) if kind == "paragraph" else None
        short = estimate_tokens(text) <= MAX_TITLE_TOKENS
        if kind == "heading" or (kind == "paragraph" and short and (clause or _CONTAINER.match(text))):
            close()
            text = text.replace("\n", " ")
            title, body = (text, []) if short else (_shorten(text), [("paragraph", text)])
        elif clause:
            # Cả điều khoản viết trong một đoạn dài: vẫn phải sang mục mới, không thì trích dẫn nhầm điều trước.
            close()
            title, body = clause.group(1), [("paragraph", text)]
        else:
            body.append((kind, text))
    close()
    return sections


def _shorten(text: str) -> str:
    return text[:int(MAX_TITLE_TOKENS * CHARS_PER_TOKEN)].rsplit(" ", 1)[0] + "…"


# ------------------------------------------------------------------ xếp vào từng đoạn


def _pack(body: list[tuple[str, str]], room: int, overlap: int) -> list[tuple[str, int]]:
    """Xếp các khối của một mục vào những đoạn không quá ``room`` token. Trả ``(nội dung, số ký tự lặp lại)``."""
    whole = "\n".join(text for _, text in body)
    if estimate_tokens(whole) <= room:
        return [(whole, 0)]

    # Chừa chỗ cho phần chồng lấn và dấu xuống dòng nối nó với nội dung mới.
    limit = max(room - overlap - 1, 1)
    pieces = []
    for kind, text in body:
        parts = _split_table(text, limit) if kind == "table" else _split_text(text, limit)
        pieces += [(kind, part) for part in parts]

    packed: list[tuple[str, int]] = []
    current, repeated, prose = "", 0, 0  # prose: vị trí bắt đầu phần văn xuôi cuối cùng trong current
    for kind, piece in pieces:
        joined = f"{current}\n{piece}" if current else piece
        if current and estimate_tokens(joined) > room:
            packed.append((current, repeated))
            # Dòng bảng đứng một mình thì vô nghĩa, nên chỉ lấy văn xuôi làm phần chồng lấn.
            tail = _tail(current[prose:], overlap)
            joined, repeated, prose = (f"{tail}\n{piece}" if tail else piece), len(tail), 0
        current = joined
        if kind == "table":
            prose = len(current) + 1
    packed.append((current, repeated))
    return packed


def _split_text(text: str, limit: int) -> list[str]:
    """Cắt theo câu; câu vẫn quá dài thì cắt theo từ."""
    if estimate_tokens(text) <= limit:
        return [text]
    units: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        units += [sentence] if estimate_tokens(sentence) <= limit else _split_words(sentence, limit)
    return _join_up_to(units, " ", limit)


def _split_words(text: str, limit: int) -> list[str]:
    size = max(int(limit * CHARS_PER_TOKEN), 1)
    words = [word[i:i + size] for word in text.split() for i in range(0, len(word), size)]
    return _join_up_to(words, " ", limit)


def _split_table(text: str, limit: int) -> list[str]:
    """Mỗi phần của bảng bắt đầu bằng dòng tiêu đề bảng, để "Nghỉ cưới | 3" vẫn biết 3 là số ngày."""
    header, *rows = text.split("\n")
    room = limit - estimate_tokens(header) - 1
    if estimate_tokens(text) <= limit:
        return [text]
    if not rows or room < limit // 2:
        return _split_text(text.replace("\n", " "), limit)
    units: list[str] = []
    for row in rows:
        units += [row] if estimate_tokens(row) <= room else _split_text(row, room)
    return [f"{header}\n{part}" for part in _join_up_to(units, "\n", room)]


def _join_up_to(units: list[str], glue: str, limit: int) -> list[str]:
    joined: list[str] = []
    for unit in units:
        if joined and estimate_tokens(joined[-1] + glue + unit) <= limit:
            joined[-1] += glue + unit
        else:
            joined.append(unit)
    return joined


def _tail(text: str, overlap: int) -> str:
    """Phần cuối đoạn trước để lặp lại, nguyên văn: bắt đầu ở đầu câu nếu được, không thì ở đầu một từ."""
    size = int(overlap * CHARS_PER_TOKEN)
    if size <= 0 or len(text) <= size:
        return text if size > 0 else ""
    window = text[-size:]
    sentence = _SENTENCE_END.search(window)
    # Câu cuối quá ngắn ("Trân trọng.") thì không đủ ngữ cảnh, lấy theo từ cho đủ độ dài.
    if sentence and size - sentence.end() >= size // 2:
        return window[sentence.end():]
    word = re.search(r"\s+", window)
    return window[word.end():] if word else window
