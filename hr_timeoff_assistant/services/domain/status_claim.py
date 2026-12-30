"""Nhận ra và bỏ câu mô hình tự nói một đơn đang chờ hay đã duyệt (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-FUNC-03, REQ-CHAT-04 → SDS 5.4.3 → T-CHAT-04.

Trạng thái đơn chỉ đáng tin khi vừa tra. Hỏi "đơn của tôi duyệt chưa" rồi hỏi số dư thì mô hình có lúc trả lời lại
cả câu trước, tự đoán đơn "đang chờ duyệt" trong khi đơn vừa được duyệt.
"""

from __future__ import annotations

import re

_STATUS = re.compile(
    r"(?<!\w)đơn(?!\w).*?(?<!\w)(?:chờ (?:được )?(?:phê )?duyệt|(?:đã|vừa|chưa) (?:được )?(?:phê )?duyệt|bị từ chối)"
    r"(?!\w)", re.IGNORECASE)
# Nói về một đơn cụ thể: có ngày, "của anh/chị", "đơn này". "Đơn đang chờ duyệt thì rút được" là lời giải thích chung.
_ONE_REQUEST = re.compile(
    r"\d{1,2}/\d{1,2}|của (?:anh|chị|bạn)(?!\w)"
    r"|(?<!\w)đơn(?: nghỉ| phép| nghỉ phép| phép năm)? (?:này|đó|kia|trên|vừa)(?!\w)", re.IGNORECASE)
# "Không có đơn nào", "các đơn đã duyệt", "sau khi gửi, đơn sẽ chờ duyệt": không khẳng định trạng thái của đơn nào.
_NOT_A_CLAIM = re.compile(
    r"(?<!\w)(?:(?:không|chưa)(?: còn| có)* đơn|đơn nào|(?:các|những|mọi) đơn|sẽ|sau khi|nếu)(?!\w)", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_HEADING = re.compile(r"(?<!\w)đơn(?!\w).*:\s*$", re.IGNORECASE)


def claims_status(sentence: str) -> bool:
    return bool(_STATUS.search(sentence) and _ONE_REQUEST.search(sentence) and not _NOT_A_CLAIM.search(sentence))


def without_status_claims(answer: str) -> str:
    """Bỏ các câu nói trạng thái của một đơn. Không có câu nào như vậy thì trả nguyên văn."""
    lines, dropped = [], False
    for line in answer.split("\n"):
        sentences = _SENTENCE_END.split(line)
        kept = [sentence for sentence in sentences if not claims_status(sentence)]
        if len(kept) == len(sentences):
            lines.append(line)
            continue
        dropped = True
        if kept:
            lines.append(" ".join(kept))
    if not dropped:
        return answer
    # Dòng mở đầu "Về đơn của anh/chị:" đứng trơ ra khi phần dưới đã bỏ.
    text = "\n".join(line for line in lines if not _HEADING.search(line))
    return re.sub(r"\n{3,}", "\n\n", text).strip()
