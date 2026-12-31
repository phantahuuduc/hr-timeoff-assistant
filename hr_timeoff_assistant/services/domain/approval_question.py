"""Nhận ra câu hỏi chung "có đơn nào đang chờ duyệt không" (HTA-72). Python thuần, không biết gì về Odoo.

Truy vết: HTA-72 → REQ-APPR-02 → SDS 5.4.2 → T-APPR-01.

Người có quyền duyệt hỏi câu này là hỏi đơn chờ mình duyệt. Mô hình có lúc lại tra đơn của chính họ rồi báo không có đơn
nào, và một đơn đang chờ bị bỏ quên.
"""

from __future__ import annotations

import re
import unicodedata

_WAITING = re.compile(r"\b(?:cho|can|chua)(?: (?:duoc|phe|toi|minh|em))* duyet\b")
_REQUESTS = re.compile(r"\bdon\b")
# "Đơn của tôi", "đơn tôi gửi hôm qua", "tôi có đơn nào chờ duyệt không": đơn của chính người hỏi.
_OWN = re.compile(
    r"\bcua (?:chinh |rieng )?(?:toi|minh|em|anh|chi)\b|\bdon (?:nghi |phep |nghi phep )?(?:toi|minh|em)\b"
    r"|(?<!phong )(?<!nhom )(?<!phan )(?<!team )\b(?:toi|minh|em)"
    r" (?:da |vua |moi |con |dang )*(?:co|gui|nop|xin|tao|lap)\b"
    r"|\bduyet cho (?:toi|minh|em)\b")


def asks_about_own_requests(text: str) -> bool:
    return bool(_OWN.search(_plain(text)))


def asks_waiting_requests(text: str) -> bool:
    """Hỏi đơn đang chờ duyệt mà không nói là đơn của chính mình."""
    plain = _plain(text)
    return bool(_REQUESTS.search(plain) and _WAITING.search(plain) and not _OWN.search(plain))


def _plain(text: str) -> str:
    letters = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    kept = "".join(ch for ch in letters if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", kept))
