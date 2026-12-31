"""Dấu vết của đơn nghỉ đã rút (HTA-25, SDS 3.3.9, DEC-22).

Odoo 19 rút đơn đang chờ bằng cách xóa hẳn bản ghi ``hr.leave``. Không giữ lại gì thì nhân sự hỏi "có đơn nào đã rút
chưa", trợ lý trả lời là không có, dù nhân viên vừa rút xong. Ghi ở đây cho mọi cách xóa: trong khung chat lẫn trên màn
hình Time Off.

Không lưu lý do nghỉ. Quyền đọc giống ``hr.leave``: nhân viên thấy đơn của mình, quản lý thấy đơn của người mình phụ
trách, nhân sự thấy hết.
"""
from odoo import api, fields, models


class AssistantWithdrawal(models.Model):
    _name = "hr.timeoff.assistant.withdrawal"
    _description = "Đơn nghỉ đã rút"
    _order = "id desc"

    employee_id = fields.Many2one(
        "hr.employee", string="Nhân viên", required=True, readonly=True, index=True, ondelete="cascade")
    holiday_status_id = fields.Many2one(
        "hr.leave.type", string="Loại nghỉ phép", required=True, readonly=True, ondelete="cascade")
    company_id = fields.Many2one("res.company", string="Công ty", readonly=True)
    leave_ref = fields.Integer(string="Số đơn cũ", readonly=True, aggregator=None)
    request_date_from = fields.Date(string="Nghỉ từ ngày", required=True, readonly=True)
    request_date_to = fields.Date(string="Đến ngày", required=True, readonly=True)
    number_of_days = fields.Float(string="Số ngày", readonly=True)
    was_approved = fields.Boolean(string="Đã duyệt trước khi xóa", readonly=True)
    user_id = fields.Many2one(
        "res.users", string="Người rút", required=True, readonly=True, default=lambda self: self.env.user)
    create_date = fields.Datetime(string="Rút lúc", readonly=True)

    @api.depends("employee_id", "request_date_from")
    def _compute_display_name(self):
        for trace in self:
            trace.display_name = f"{trace.employee_id.name}, {trace.request_date_from:%d/%m/%Y}" \
                if trace.request_date_from else trace.employee_id.name

    @api.model
    def _keep(self, leaves):
        """Gọi ngay trước khi Odoo xóa ``leaves``. Đơn bị từ chối hay đã hủy thì không còn là "đang xin nghỉ" nữa:
        nhân sự dọn các đơn đó không phải là rút đơn."""
        return self.create([{
            "employee_id": leave.employee_id.id,
            "holiday_status_id": leave.holiday_status_id.id,
            "company_id": leave.company_id.id,
            "leave_ref": leave.id,
            "request_date_from": leave.request_date_from,
            "request_date_to": leave.request_date_to,
            "number_of_days": leave.number_of_days,
            "was_approved": leave.state == "validate",
        } for leave in leaves if leave.state in ("confirm", "validate1", "validate")])
