"""Luật kiểm tra xung đột và cảnh báo trên thẻ xác nhận tạo đơn (HTA-73).

Truy vết: HTA-73 → REQ-LEAVE-02, REQ-LEAVE-04, REQ-FUNC-03, BR-08 → SDS 5.4.2, 7.4.

Lõi Python thuần (DEC-14): không import odoo, không biết cổng hay ORM.
Lưu ý nghiệp vụ của nhóm trưởng:
- **Đơn trùng ngày của chính mình** là lỗi chặn: báo **"Không gửi được"**, không tạo bản nháp.
- **Vượt số dư**, **nộp muộn hơn ``min_notice_days``**, **trùng ngày lễ**, **đồng nghiệp cùng phòng
  nghỉ trùng** là cảnh báo không chặn (Odoo quyết định cuối cùng khi tạo đơn).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from .leave_request import LEAVE_STATE_LABELS

UNIT_LABELS = {"day": "ngày", "hour": "giờ"}


def _fmt_num(value: float) -> str:
    return f"{round(float(value), 2):g}".replace(".", ",")


def _fmt_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _fmt_range(date_from: date, date_to: date) -> str:
    if date_from == date_to:
        return _fmt_date(date_from)
    return f"{_fmt_date(date_from)}–{_fmt_date(date_to)}"


def own_overlap_message(overlapping: Sequence) -> str:
    """Thông báo chặn khi người dùng đã có đơn nghỉ trùng ngày của chính mình."""
    parts = [
        f"{leave.leave_type} ({LEAVE_STATE_LABELS.get(leave.state, leave.state)}) "
        f"ngày {_fmt_range(leave.date_from, leave.date_to)}"
        for leave in overlapping
    ]
    detail = "; ".join(parts)
    return (
        f"Không gửi được: anh/chị đã có đơn nghỉ trùng ngày ({detail}). "
        "Vui lòng chọn khoảng ngày khác hoặc rút đơn cũ đang chờ duyệt."
    )


def mandatory_day_message(days: Sequence) -> str:
    """Odoo chắc chắn không nhận đơn này, nên nói ngay thay vì hiện thẻ rồi báo lỗi lúc bấm gửi."""
    detail = "; ".join(f"{day.name} {_fmt_range(day.date_from, day.date_to)}" for day in days)
    return (
        f"Không lập được đơn: khoảng ngày này có ngày công ty yêu cầu đi làm ({detail}). "
        "Anh/chị chọn ngày khác, hoặc trao đổi với quản lý hay phòng Nhân sự nếu thật sự cần nghỉ giúp nhé."
    )


def build_draft_warnings(
    *,
    date_from: date,
    today: date,
    requires_allocation: bool,
    balance_before: float | None,
    balance_after: float | None,
    balance_unit: str = "day",
    requested_amount: float = 0.0,
    min_notice_days: int = 0,
    holidays: Sequence = (),
    colleagues_off: int = 0,
) -> list[dict]:
    """Trả danh sách cảnh báo ``[{"code", "text"}]`` khớp khuôn ``ConfirmationCard`` (SDS 6.3, 7.4)."""
    warnings: list[dict] = []

    if requires_allocation and balance_before is not None and balance_after is not None and balance_after < 0:
        unit = UNIT_LABELS.get(balance_unit, "ngày")
        missing = abs(balance_after)
        warnings.append({
            "code": "OVER_BALANCE",
            "text": (
                f"Vượt số dư phép: hiện còn {_fmt_num(balance_before)} {unit}, "
                f"xin nghỉ {_fmt_num(requested_amount)} {unit} (thiếu {_fmt_num(missing)} {unit})."
            ),
        })

    actual_notice = (date_from - today).days
    if actual_notice < 0:
        warnings.append({
            "code": "PAST_DATE",
            "text": f"Ngày bắt đầu {_fmt_date(date_from)} đã qua. Anh/chị kiểm tra lại ngày trước khi gửi.",
        })
    elif actual_notice < min_notice_days:
        warnings.append({
            "code": "LATE_NOTICE",
            "text": (
                f"Nộp muộn: loại phép này yêu cầu báo trước tối thiểu {min_notice_days} ngày "
                f"(hiện còn {actual_notice} ngày)."
            ),
        })

    if holidays:
        labels = ", ".join(f"{h.name} ({_fmt_range(h.date_from, h.date_to)})" for h in holidays)
        warnings.append({
            "code": "PUBLIC_HOLIDAY",
            "text": f"Khoảng ngày nghỉ có ngày lễ: {labels} (ngày lễ không bị trừ phép).",
        })

    if colleagues_off > 0:
        warnings.append({
            "code": "TEAM_CONFLICT",
            "text": f"Có {colleagues_off} đồng nghiệp cùng phòng cũng nghỉ trong khoảng ngày này.",
        })

    return warnings
