"""Bản quy chế nào đang áp dụng, bản nào chờ tới ngày, bản nào đã bị thay. Python thuần, không biết gì về Odoo.

Truy vết: REQ-DOC-03, BR-10, DEC-21 → SDS 2.5, 3.3.3, 5.3.3 → T-DOC-02, T-DOC-04.

Mỗi danh mục chỉ có một bản áp dụng tại một thời điểm: bản có ngày hiệu lực mới nhất trong các bản **đã tới ngày**.
Tải bản mới lên trước vài tuần thì nhân viên vẫn được trả lời theo bản cũ cho tới đúng ngày. Tải nhầm một bản có ngày
hiệu lực cũ hơn thì nó không đẩy được bản đang dùng.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .question_text import plain_text


@dataclass(frozen=True)
class PolicyVersion:
    id: int
    category: str
    effective_date: date
    order: tuple = ()  # hai bản cùng ngày hiệu lực thì bản trợ lý đọc sau được dùng


def _rank(version: PolicyVersion) -> tuple:
    return version.effective_date, version.order, version.id


def in_force(versions: Iterable[PolicyVersion], today: date) -> dict[str, PolicyVersion]:
    """Bản đang áp dụng của từng danh mục."""
    current: dict[str, PolicyVersion] = {}
    for version in versions:
        held = current.get(version.category)
        if version.effective_date <= today and (held is None or _rank(version) > _rank(held)):
            current[version.category] = version
    return current


def superseded(versions: Iterable[PolicyVersion], today: date) -> list[PolicyVersion]:
    """Các bản đã tới ngày nhưng có bản mới hơn thay rồi. Bản chờ tới ngày thì không tính."""
    versions = list(versions)
    kept = {version.id for version in in_force(versions, today).values()}
    return [version for version in versions if version.effective_date <= today and version.id not in kept]


def upcoming(versions: Iterable[PolicyVersion], today: date) -> list[PolicyVersion]:
    """Các bản đã đọc xong, chờ tới ngày hiệu lực; bản tới ngày sớm đứng trước."""
    return sorted((version for version in versions if version.effective_date > today), key=_rank)


# ---------------------------------------------------------------- người dùng hỏi về chính các bản quy chế

_POLICY = r"(?:quy che|quy dinh|noi quy|chinh sach|tai lieu)(?: (?:nghi phep|cong ty|cua cong ty|nhan su))*"
_WHICH = re.compile(
    rf"\b{_POLICY} (?:hien tai|hien nay|hien hanh|moi nhat|dang (?:ap dung|dung|co hieu luc))\b.*\b(?:nao|gi|khi nao|"
    rf"bao gio|may|bao nhieu|tu ngay)\b"
    rf"|\b(?:dang|hien) (?:ap dung|dung|theo|co) (?:theo )?(?:nhung |cac |ban )?{_POLICY}(?: (?:nghi phep|cong ty))? "
    r"(?:nao|gi|phien ban nao|ban nao)\b"
    rf"|\b{_POLICY}(?: (?:moi|nay|do))? (?:la |dang la |o )?(?:ban|phien ban) (?:nao|may|bao nhieu)\b"
    rf"|\bco (?:ban )?{_POLICY}(?: ban)? moi (?:nao )?(?:khong|ko|chua|hay chua|hay khong)\b"
    rf"|\bco (?:thay doi|cap nhat|sua doi) (?:gi )?(?:ve |trong |o )?{_POLICY}\b"
    rf"|\b{_POLICY}(?: moi)? (?:co |bat dau |duoc )?(?:hieu luc|ap dung)(?: (?:tu|vao))? (?:khi nao|bao gio|ngay nao"
    r"|luc nao|tu khi nao|tu bao gio|tu ngay nao)\b"
    rf"|\b(?:khi nao|bao gio|ngay nao) (?:thi )?(?:ap dung )?{_POLICY} moi\b"
    rf"|\b{_POLICY} moi (?:co gi )?(?:khac|thay doi)(?: (?:gi|nao|sao|the nao))?\b"
    rf"|\b{_POLICY} (?:da |vua |moi )?(?:duoc )?(?:cap nhat|thay doi|doi)(?: (?:chua|khi nao|luc nao|gi))\b")
# Hỏi nội dung của một điều ("quy chế mới cho nghỉ cưới mấy ngày") thì vẫn phải tra điều đó.
_TOPIC = re.compile(
    r"\b(?:nghi (?!phep\b)\w+|cuoi|ket hon|om|benh|tang|thai san|sinh con|khong luong|le|tet|bao truoc|duyet|tu choi|"
    r"giay to|thu viec|nua ngay|chuyen sang nam|cong don|phep nam)\b")
_COMPARE = re.compile(r"\b(?:khac|so sanh|so voi|thay doi (?:gi|nao|nhung gi|the nao)|doi (?:gi|nhung gi))\b")
_NEW_RULES = re.compile(rf"\b(?:{_POLICY}|ban)(?: (?:nghi phep|ban))? (?:moi|sap (?:toi|ap dung|co hieu luc))\b")
_OLD_RULES = re.compile(rf"\b(?:{_POLICY}|ban) (?:cu|truoc|truoc day|truoc do|nam ngoai|nam truoc|het hieu luc)\b")


def asks_which_policy(text: str) -> bool:
    """"Đang áp dụng quy chế nào", "có quy chế mới chưa", "quy chế mới áp dụng từ khi nào"."""
    plain = plain_text(text)
    return bool(_WHICH.search(plain)) and not _TOPIC.search(plain)


def asks_to_compare(text: str) -> bool:
    """"Quy chế mới có gì khác quy chế cũ": trợ lý chỉ giữ bản đang áp dụng nên phải nói rõ là không so sánh được."""
    return bool(_COMPARE.search(plain_text(text)))


def names_new_policy(text: str) -> bool:
    return bool(_NEW_RULES.search(plain_text(text)))


def names_old_policy(text: str) -> bool:
    return bool(_OLD_RULES.search(plain_text(text)))
