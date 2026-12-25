"""Tính 4 chỉ số ngữ cảnh duyệt đơn từ ORM Odoo 19 và đăng chatter (HTA-27, SDS 3.2).

Truy vết: HTA-27 → REQ-APPR-01, DEC-07, DEC-08, BR-08 → SDS 3.2, 5.4.2 → T-APPR-02.

Tuân thủ AGENTS.md mục 6.1:
- Không ghi đè ``create``, ``write``, ``action_approve``, ``_action_validate`` của ``hr.leave``.
- Không dùng ``sudo()``: chạy bằng quyền của người đang thao tác.
- Số dư phép đọc qua ``hr.leave.type.get_allocation_data(employee, date)`` (DEC-07).
- Đồng nghiệp nghỉ trùng đọc từ ``hr.leave.report.calendar``, chỉ đếm số người (DEC-08, BR-08).
"""

from __future__ import annotations

from datetime import date, timedelta

from markupsafe import Markup

RECENT_WINDOW_DAYS = 90
SUMMARY_MARKER = "[Tóm tắt ngữ cảnh duyệt đơn]"


def compute_approval_metrics(leave, *, as_of: date | None = None) -> dict:
    """Tính 4 chỉ số ngữ cảnh của một bản ghi ``hr.leave`` (trả dict thuần).

    Không import tầng ``application/`` để giữ đúng quy tắc phụ thuộc hexagonal (DEC-14).
    ``bootstrap.py`` chuyển dict này thành ``ApprovalSummary`` để định dạng.
    """
    leave.ensure_one()
    env = leave.env
    employee = leave.employee_id
    leave_type = leave.holiday_status_id
    today = as_of or date.today()
    date_from = leave.request_date_from or (leave.date_from.date() if leave.date_from else today)

    # 1. Số dư phép còn lại qua API chính thức của Odoo 19 (DEC-07).
    remaining_balance = None
    if leave_type.requires_allocation:
        data = leave_type.get_allocation_data(employee, date_from).get(employee, [])
        if data:
            remaining_balance = float(data[0][1]["virtual_remaining_leaves"])
        else:
            remaining_balance = 0.0

    # 2. Số lần nghỉ đã duyệt trong 90 ngày gần nhất (không tính chính đơn này).
    window_start = date_from - timedelta(days=RECENT_WINDOW_DAYS)
    recent_approved_count = env["hr.leave"].search_count([
        ("employee_id", "=", employee.id),
        ("id", "!=", leave.id),
        ("state", "=", "validate"),
        ("request_date_to", ">=", window_start),
        ("request_date_from", "<=", date_from),
    ])

    # 3. Số đồng nghiệp cùng phòng nghỉ trùng ngày qua hr.leave.report.calendar (DEC-08, BR-08).
    # Flush trước khi đọc SQL view (_auto = False) để thấy các đơn vừa tạo trong cùng giao dịch.
    overlapping_colleagues_count = 0
    if employee.department_id and leave.date_from and leave.date_to:
        env["hr.employee"].flush_model()
        env["hr.leave"].flush_model()
        cal_domain = [
            ("employee_id", "!=", employee.id),
            ("department_id", "=", employee.department_id.id),
            ("state", "in", ("confirm", "validate1", "validate")),
            ("start_datetime", "<=", leave.date_to),
            ("stop_datetime", ">=", leave.date_from),
        ]
        overlaps = env["hr.leave.report.calendar"].search(cal_domain)
        overlapping_colleagues_count = len(set(overlaps.mapped("employee_id").ids))

    # 4. Cảnh báo nộp muộn theo min_notice_days trên hr.leave.type (HTA-06).
    min_notice_days = int(leave_type.min_notice_days or 0)
    submitted_date = leave.create_date.date() if leave.create_date else today
    actual_notice_days = (date_from - submitted_date).days

    return {
        "leave_type": leave_type.name,
        "requires_allocation": bool(leave_type.requires_allocation),
        "remaining_balance": remaining_balance,
        "recent_approved_count": recent_approved_count,
        "overlapping_colleagues_count": overlapping_colleagues_count,
        "min_notice_days": min_notice_days,
        "actual_notice_days": actual_notice_days,
    }


def has_approval_summary(leave) -> bool:
    """Tránh đăng trùng ghi chú tóm tắt lên cùng một đơn nghỉ."""
    return any(SUMMARY_MARKER in (msg.body or "") for msg in leave.message_ids)


def post_chatter_summary(leave, html_body: str) -> bool:
    """Đăng ghi chú tóm tắt lên chatter khi đơn đang ở trạng thái ``confirm``."""
    leave.ensure_one()
    if leave.state != "confirm" or has_approval_summary(leave):
        return False
    leave.message_post(
        body=Markup(html_body),
        subtype_xmlid="mail.mt_note",
    )
    return True
