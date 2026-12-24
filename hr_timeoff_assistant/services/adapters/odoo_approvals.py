"""Cài đặt cổng ``ApprovalPort`` bằng ``hr_holidays`` (HTA-26, SDS 2.1.2).

Truy vết: HTA-26 → REQ-APPR-02, DEC-10 → SDS 5.4.2 → T-APPR-01. Căn cứ POC-00b, POC-07.

Chạy bằng quyền người hỏi, không ``sudo()``, chỉ đọc.
"""

from __future__ import annotations

from ..ports.approvals import ApprovalPort, PendingApproval

# Màn hình duyệt đơn của Odoo 19: action ``hr_leave_action_action_approve_department``.
APPROVAL_URL = "/odoo/time-off-approval"


class OdooApprovals(ApprovalPort):
    def __init__(self, env):
        self.env = env

    def pending(self):
        """Record rule của ``hr_holidays`` chỉ cho quản lý đọc đơn của người mà họ là ``leave_manager_id``,
        còn cán bộ nhân sự đọc được mọi đơn (DEC-10). Đọc được chưa chắc duyệt được: loại phép do nhân sự
        duyệt, hoặc đơn đã qua lần duyệt đầu, không còn chờ quản lý. Vì vậy hỏi thẳng ``can_approve``
        (duyệt lần đầu của đơn hai cấp) và ``can_validate`` của Odoo.

        Odoo cho cán bộ nhân sự duyệt cả đơn của chính mình; đơn đó không tính là đơn chờ họ duyệt."""
        import pytz  # có sẵn trong Odoo

        user = self.env.user
        tz = pytz.timezone(user.tz or "UTC")
        leaves = self.env["hr.leave"].search(
            [("state", "in", ("confirm", "validate1"))], order="request_date_from, id")
        return [
            PendingApproval(
                employee_name=leave.employee_id.name,
                leave_type=leave.holiday_status_id.name,
                date_from=leave.request_date_from,
                date_to=leave.request_date_to,
                number_of_days=leave.number_of_days,
                requested_on=pytz.utc.localize(leave.create_date).astimezone(tz).date(),
                second_approval=leave.state == "validate1",
                url=f"{APPROVAL_URL}/{leave.id}",
            )
            for leave in leaves
            if (leave.can_approve or leave.can_validate)
            and (leave.employee_id.user_id != user or leave.employee_id.leave_manager_id == user)
        ]
