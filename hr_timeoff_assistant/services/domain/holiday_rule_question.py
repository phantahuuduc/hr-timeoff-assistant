"""Nhận ra câu hỏi chung "ngày lễ có bị trừ phép không" (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-INT-01, REQ-RAG-04, BR-04, BR-14 → SDS 5.2 → T-RAG-01.

Hỏi một ngày hay một dịp lễ cụ thể thì tra lịch công ty. Hỏi chung thì phải trả lời từ quy chế, có nguồn, nhưng mô
hình hay xếp nhầm cả hai loại vào nhánh tra lịch.
"""

from __future__ import annotations

import re
import unicodedata

HOLIDAY_RULE_QUESTION = "Ngày lễ có bị trừ vào phép năm không?"

# Mọi chữ trong câu phải nằm ở đây. Có chữ lạ ("01/01", "Tết", "đó", "tạo đơn") thì để mô hình phân loại.
_WORDS = frozenset(
    "a ai anh bi cac chi cho chung co cong cua da dai duoc em gi giua hay hoi khi khong ko ky la le luon minh moi "
    "mat nam nao neu ngay nghi nhan nhung nhu o phep roi the thi tinh toi trong tru trung ty va vao vay vien xin"
    .split())
_ABOUT_HOLIDAYS = re.compile(r"\b(?:ngay|nghi) le\b")
_TAKES_LEAVE = re.compile(r"\b(?:tru|tinh|mat)\b.*\bphep\b")
_ASKS = re.compile(r"\b(?:khong|ko)\b")


def asks_holiday_rule(text: str) -> bool:
    plain = _plain(text)
    return (set(plain.split()) <= _WORDS
            and all(pattern.search(plain) for pattern in (_ABOUT_HOLIDAYS, _TAKES_LEAVE, _ASKS)))


def _plain(text: str) -> str:
    """Bỏ dấu, bỏ dấu câu, để nhận cả câu gõ không dấu."""
    letters = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    kept = "".join(ch for ch in letters if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[?!.,;:\"'()…-]+", " ", kept).split())
