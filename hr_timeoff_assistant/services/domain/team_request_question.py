"""Nhận ra câu người duyệt hỏi về đơn của nhân viên: đơn nào đã rút, đã duyệt, bị từ chối. Python thuần.

Truy vết: HTA-25, HTA-72 → REQ-APPR-02 → SDS 5.4.2 → T-APPR-01.

Trong buổi demo cho mentor ngày 31/12/2026, nhân sự hỏi "có đơn nào đã được rút chưa", mô hình đem tra đơn
của chính nhân sự rồi trả lời là không có.

Người không có quyền duyệt hỏi câu này thì vẫn đi đường bình thường: tra đơn của chính họ.
"""

from __future__ import annotations

import re

from .approval_question import asks_about_own_requests
from .name_context import OTHER
from .question_text import plain_text

WITHDRAWN, REFUSED, APPROVED = "withdrawn", "refused", "approved"

# "Đơn nào", "nhân viên nào", "ai", "danh sách đơn", hoặc nêu tên một đồng nghiệp.
_WHO_OR_WHICH = re.compile(
    rf"\b(?:ai|nao|nhung ai|nhan vien|dong nghiep|cap duoi|cac don|nhung don|danh sach|liet ke|thong ke|tong hop"
    rf"|(?:bao nhieu|may) (?:\w+ )?(?:don|nguoi|nhan vien)|phong|cong ty|{plain_text(OTHER)})\b")
_WITHDRAW = r"(?:rut|huy|thu hoi)"
_WITHDRAWN = re.compile(rf"\b{_WITHDRAW}\b(?: (?:lai|bo))?(?: \w+)?? ?(?:don|phep|nghi)?\b")
# "Đơn đã rút chưa", "vừa rút đơn": không có chữ "nào" mà vẫn rõ là hỏi việc đã xảy ra.
_ALREADY = re.compile(rf"\b(?:da|vua|moi|bi|duoc)(?: (?:da|vua|moi|bi|duoc|tu))* {_WITHDRAW}\b")
_REFUSED = re.compile(r"\b(?:bi |da |vua )?(?:tu choi|khong (?:duoc )?duyet)\b")
_APPROVED = re.compile(r"\b(?:da|vua|moi|duoc)(?: (?:da|vua|moi|duoc|phe))* duyet\b|\bduyet (?:roi|xong)\b")
_REQUEST = re.compile(r"\bdon\b|\b(?:rut|huy) (?:phep|nghi)\b")
# Nhờ làm hoặc hỏi cách làm, hỏi quy định: không phải hỏi tình hình.
_NOT_STATUS = re.compile(
    r"\b(?:cach|the nao|nhu the nao|lam sao|lam gi|tai sao|vi sao|quy dinh|quy che|co the|muon|can|phai|neu"
    r"|khi nao duoc|giup|gium|ho|nho|duoc khong|duoc ko|cho (?:toi|minh|em)(?! (?:biet|hoi|xem|danh sach)))\b"
    r"|\b(?:rut|huy) duoc\b|\bcho (?:toi|minh|em) (?:rut|huy)\b"
    r"|\b(?:tao|lam|lap|viet|gui|xin) (?:lai |cho |mot )*(?:\w+ )?don\b|^(?:rut|huy)\b|\bco duoc (?:rut|huy)\b")
_OWN_WITHDRAWAL = re.compile(r"(?<!phong )(?<!nhom )\b(?:toi|minh|em) (?:da |vua |moi |co |tung )*(?:rut|huy)\b")
_WHO_DECIDES = re.compile(r"\b(?:ai|nguoi nao) (?:la nguoi |se |phai |co quyen )?(?:phe )?duyet\b|\bnguoi duyet\b")


def team_request_state(marked: str) -> str | None:
    """Trạng thái đang được hỏi, None nếu câu này không hỏi tình hình đơn của nhân viên.

    ``marked``: câu hỏi đã qua ``People.names_replaced``, tên đồng nghiệp thay bằng ``OTHER``."""
    plain = plain_text(marked)
    if not _REQUEST.search(plain) or _NOT_STATUS.search(plain) or asks_about_own_requests(marked):
        return None
    if _OWN_WITHDRAWAL.search(plain):
        return None
    if _WITHDRAWN.search(plain) and (_WHO_OR_WHICH.search(plain) or _ALREADY.search(plain)):
        return WITHDRAWN
    if not _WHO_OR_WHICH.search(plain) or _WHO_DECIDES.search(plain):
        return None
    if _REFUSED.search(plain):
        return REFUSED
    return APPROVED if _APPROVED.search(plain) else None
