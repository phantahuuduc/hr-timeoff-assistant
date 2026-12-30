"""Cài đặt cổng ``LeaveWriter`` bằng ``hr.leave`` (HTA-24, HTA-25, SDS 2.4, 3.3.7).

Truy vết: HTA-24 → REQ-FUNC-05, REQ-LEAVE-01, BR-02, BR-09 → SDS 2.4, 3.3.7, 7.4 → T-FUNC-04, T-FUNC-06.
HTA-25 → REQ-FUNC-07, DEC-09 → SDS 7.3 → T-FUNC-10, T-FUNC-11.

Tạo đơn bằng chính quyền người bấm nút, không ``sudo()``, không ghi đè ``create`` của ``hr.leave``: mọi kiểm
tra số dư, trùng lịch và quyền vẫn do Odoo làm như đơn nhập tay.
"""

from __future__ import annotations

from ..ports.leave_writer import CreatedLeave, LeaveRefused, LeaveWriter
from .odoo_leave import OdooLeave

# Màn hình đơn của tôi trong Odoo 19: action ``hr_leave_action_new_request``.
MY_LEAVES_URL = "/odoo/time-off"


class OdooLeaveWriter(LeaveWriter):
    def __init__(self, env):
        self.env = env

    def create(self, draft):
        from odoo.exceptions import UserError  # gồm cả ValidationError và AccessError

        # Nhân viên và loại phép kiểm lại theo người bấm nút, không tin dữ liệu trên bản nháp: người dùng
        # tự sửa được bản nháp của mình qua RPC.
        port = OdooLeave(self.env)
        employee = port._employee()
        leave_type = port._usable_leave_type(employee, draft.leave_type_id)
        values = {
            "employee_id": employee.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": draft.date_from,
            "request_date_to": draft.date_to,
            "request_date_from_period": "am",
            "request_date_to_period": "pm",
            "name": draft.reason or False,
            "assistant_origin": True,
            "assistant_conversation_id": draft.conversation_id or False,
        }
        try:
            with self.env.cr.savepoint():
                leave = self.env["hr.leave"].create(values)
        except UserError as exc:
            mandatory = bool(self.env["hr.leave"].new(values).has_mandatory_day)
            raise LeaveRefused(mandatory_day=mandatory) from exc
        return CreatedLeave(id=leave.id, state=leave.state, url=self.url(leave.id))

    def withdraw(self, leave_id):
        """Odoo 19 không "hủy" được đơn chờ duyệt mà phải xóa (POC-11b). ``unlink`` của hr_holidays tự kiểm tra
        trạng thái, ngày nghỉ đã qua và quyền, nên ở đây không nới gì thêm."""
        from odoo.exceptions import UserError

        try:
            with self.env.cr.savepoint():
                self.env["hr.leave"].browse(leave_id).unlink()
        except UserError as exc:
            raise LeaveRefused from exc

    def url(self, leave_id):
        return f"{MY_LEAVES_URL}/{leave_id}"
