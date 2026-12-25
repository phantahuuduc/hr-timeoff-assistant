"""Tóm tắt ngữ cảnh 4 chỉ số cho người duyệt đơn nghỉ phép (HTA-27, HTA-76; SDS 3.2, 5.4.2).

Truy vết: HTA-27 → REQ-APPR-01 → SDS 3.2, 5.4.2 → T-APPR-02.

Lõi Python thuần: không import odoo, không truy vấn ORM.
Dùng chung giữa ghi chú chatter (HTA-27) và công cụ ``summarize_leave_request`` (HTA-76).
"""

from __future__ import annotations

from html import escape

from ..ports.approvals import SUMMARY_MARKER, ApprovalSummary

__all__ = [
    "ApprovalSummary",
    "SUMMARY_MARKER",
    "format_approval_summary",
    "format_approval_summary_html",
    "summary_as_dict",
    "summary_lines",
]


def summary_lines(summary: ApprovalSummary) -> list[str]:
    """Bốn dòng tiếng Việt rõ ràng, không lộ lý do nghỉ của đồng nghiệp (BR-08)."""
    unit_label = "giờ" if summary.request_unit == "hour" else "ngày"
    if summary.requires_allocation and summary.remaining_balance is not None:
        balance_line = (
            f"Số dư phép còn lại sau đơn này ({summary.leave_type}): "
            f"{summary.remaining_balance:g} {unit_label}."
        )
    else:
        balance_line = f"Loại phép ({summary.leave_type}): không yêu cầu cấp phép trước."

    lines = [
        balance_line,
        f"Số lần nghỉ đã duyệt trong 90 ngày gần nhất: {summary.recent_approved_count}.",
        f"Số đồng nghiệp cùng phòng nghỉ trùng ngày: {summary.overlapping_colleagues_count}.",
    ]
    if summary.is_late_notice:
        lines.append(
            f"Cảnh báo nộp muộn: nộp trước {summary.actual_notice_days} ngày "
            f"(yêu cầu tối thiểu {summary.min_notice_days} ngày)."
        )
    elif summary.min_notice_days > 0:
        lines.append(
            f"Thời gian báo trước: đạt yêu cầu ({summary.actual_notice_days}/{summary.min_notice_days} ngày)."
        )
    else:
        lines.append("Cảnh báo nộp muộn: không có.")
    return lines


def format_approval_summary(summary: ApprovalSummary) -> str:
    """Định dạng văn bản thuần để lưu/gửi lại qua công cụ hoặc chat."""
    return "\n".join([SUMMARY_MARKER, *[f"- {line}" for line in summary_lines(summary)]])


def format_approval_summary_html(summary: ApprovalSummary) -> str:
    """Định dạng HTML an toàn để đăng lên chatter Odoo bằng ``message_post``."""
    items = "".join(f"<li>{escape(line)}</li>" for line in summary_lines(summary))
    return f"<p><strong>{escape(SUMMARY_MARKER)}</strong></p><ul>{items}</ul>"


def summary_as_dict(summary: ApprovalSummary) -> dict:
    """Dạng dict gọn cho công cụ ``summarize_leave_request`` (HTA-76)."""
    return {
        "leave_type": summary.leave_type,
        "request_unit": summary.request_unit,
        "requires_allocation": summary.requires_allocation,
        "remaining_balance": summary.remaining_balance,
        "recent_approved_count": summary.recent_approved_count,
        "overlapping_colleagues_count": summary.overlapping_colleagues_count,
        "min_notice_days": summary.min_notice_days,
        "actual_notice_days": summary.actual_notice_days,
        "is_late_notice": summary.is_late_notice,
    }
