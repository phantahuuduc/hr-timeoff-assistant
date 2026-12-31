"""Nhận ra câu cần cả số liệu của người hỏi lẫn quy chế, và câu chỉ cần quy chế mà hay bị xếp nhầm (HTA-72).

Truy vết: HTA-72 → REQ-INT-02, REQ-FUNC-02, BR-04 → SDS 5.2, 5.4.2 → T-FUNC-01, T-RAG-01.

- Số phép của năm sau: phòng Nhân sự thường cấp phép vào đầu năm, nên cuối năm trước hệ thống chưa có con số. Phải
  nói số đang có, rồi nói quy chế cho bao nhiêu ngày và chuyển được bao nhiêu ngày.
- "Ai duyệt đơn của tôi": danh sách đơn có tên người đang chờ duyệt, quy chế nói ai duyệt khi chưa có đơn nào chờ.
- Luật chuyển phép sang năm sau: chỉ có trong quy chế. Xếp vào nhánh tra số dư thì câu trả lời mở đầu bằng "chưa hỗ
  trợ".
- "Nghỉ nửa ngày tính sao": hỏi luật, nhưng nhánh công cụ lại trả lời là chưa lập được đơn nửa ngày.
- "Thử việc thì sao?" hỏi ngay sau nghỉ tang: mô hình ghép thành thử việc và nghỉ tang, bỏ mất điều nói thử việc không
  có phép năm.
- "Lễ trùng cuối tuần thì nghỉ bù thế nào": hỏi luật chung, không nêu dịp nào. Tra lịch thì chỉ thấy dịp gần nhất.

Python thuần, không biết gì về Odoo.
"""

from __future__ import annotations

import re

from .question_text import plain_text

# Câu hỏi chuẩn cho nhánh quy chế, có dấu và đủ ý.
NEXT_YEAR_RULE_QUESTION = (
    "Mỗi năm được hưởng bao nhiêu ngày phép năm, và phép năm chưa dùng hết được chuyển sang năm sau bao nhiêu ngày?")
PROBATION_RULE_QUESTION = "Nhân viên đang thử việc có được hưởng phép năm không?"
APPROVER_RULE_QUESTION = "Ai xử lý đơn nghỉ phép và trong bao lâu?"

_NEXT_YEAR = re.compile(r"\b(?:nam sau|nam toi|sang nam|nam ke tiep|nam moi|next year)\b")
_YEAR = re.compile(r"\b(20\d\d)\b")
_AMOUNT = re.compile(
    r"\b(?:bao nhieu|bn|may|so)(?: ngay)? phep\b|\b(?:bao nhieu|bn|may) ngay\b|\bso du\b|\bphep\b.*\bbao nhieu\b")
# Xin nghỉ, hỏi ngày lễ, hỏi một đợt nghỉ mất mấy ngày: việc khác, đã có đường riêng.
_OTHER_TOPIC = re.compile(
    r"\b(?:chuyen|xin|tao|lap|dang ky|muon(?! (?:biet|hoi|xem))|dinh|tet|le|lich|bao truoc|tru|mat|ton|ket hon|cuoi|"
    r"om|thai san|sinh|khong luong|don|ai|dong nghiep)\b|\bcho toi nghi\b|\bnghi (?:tu|ngay|thu)\b")
_DATE = re.compile(r"\d\s*[/-]\s*\d")
_CARRY_OVER = re.compile(r"\b(?:chuyen|don|cong don|bao luu|de danh|gop)\b")
_WEEKEND = re.compile(r"\b(?:cuoi tuan|chu nhat|thu bay|ngay nghi hang tuan)\b")
_MY_REQUEST = r"don(?: xin)?(?: nghi)?(?: phep)? (?:cua )?(?:toi|minh|em|t)"
_OWN_APPROVER = re.compile(
    rf"\bai (?:se |la nguoi |la )?(?:phe )?duyet {_MY_REQUEST}\b|\b{_MY_REQUEST}(?: thi)?(?: do| can| se| dang cho)? "
    r"ai (?:se |la nguoi )?(?:phe )?duyet\b|\bnguoi (?:phe )?duyet (?:cho |cua )?(?:toi|minh|em)\b")


def asks_next_year_balance(text: str, year: int) -> bool:
    """``year``: năm hiện tại."""
    plain = plain_text(text)
    return bool(_about_later_year(plain, year) and "phep" in plain and _AMOUNT.search(plain)
                and not _OTHER_TOPIC.search(plain) and not _DATE.search(text))


def asks_carry_over_rule(text: str, year: int) -> bool:
    """"Phép còn dư có chuyển sang năm sau được không". Có ngày cụ thể thì có thể là đổi ngày của một đơn."""
    plain = plain_text(text)
    return bool(_about_later_year(plain, year) and "phep" in plain and _CARRY_OVER.search(plain)
                and not _DATE.search(text))


def asks_own_approver(text: str) -> bool:
    return bool(_OWN_APPROVER.search(plain_text(text)))


def asks_compensatory_rule(text: str) -> bool:
    """Hỏi luật nghỉ bù nói chung. Có con số hay tên một dịp lễ thì là hỏi lịch của dịp đó."""
    plain = plain_text(text)
    return bool(re.search(r"\ble\b.*\b(?:trung|roi)\b", plain) and _WEEKEND.search(plain)
                and re.search(r"\bbu\b|\b(?:sao|the nao|quy dinh)\b", plain)
                and not re.search(r"\d|\b(?:tet|quoc khanh|gio to|lao dong|nay|nam sau|toi)\b", plain))


def asks_about_probation(text: str) -> bool:
    """"Thử việc thì sao?" đứng một mình hay hỏi tiếp sau một loại nghỉ khác."""
    return bool(re.fullmatch(r"(?:con |the con |vay |neu )*(?:toi |nhan vien |nguoi )?(?:dang )?thu viec "
                             r"(?:thi )?(?:sao|the nao)", plain_text(text)))


def asks_half_day_rule(text: str) -> bool:
    """"Nghỉ nửa ngày tính sao?": hỏi luật. Xin nghỉ nửa ngày của một ngày cụ thể thì nhánh công cụ trả lời."""
    plain = plain_text(text)
    return bool(re.search(r"\bnua ngay\b", plain) and re.search(r"\b(?:tinh|tru|bao nhieu phep|quy dinh)\b", plain)
                and not re.search(r"\d|\b(?:cho (?:toi|minh|em)|mai|mot|hom nay|thu|tuan|chu nhat)\b", plain))


def _about_later_year(plain: str, year: int) -> bool:
    return bool(_NEXT_YEAR.search(plain)) or any(int(found) > year for found in _YEAR.findall(plain))
