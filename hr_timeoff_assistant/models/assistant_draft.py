"""Bản nháp đơn nghỉ chờ người dùng xác nhận (HTA-04, SDS 3.3.4, 4.6).

Trợ lý không tạo ``hr.leave`` ngay: nó tạo bản nháp, người dùng xem thẻ xác nhận
rồi mới bấm Xác nhận (HTA-23, HTA-24). Bản nháp hết hạn sau 15 phút.
"""
from datetime import timedelta

from odoo import fields, models

DRAFT_LIFETIME = timedelta(minutes=15)


class AssistantDraft(models.Model):
    _name = "hr.timeoff.assistant.draft"
    # HTA-52: quản trị đọc dữ liệu của người khác thì ghi nhật ký (SDS 8.2.1).
    _inherit = ["hr.timeoff.assistant.admin.read.audit"]
    # Trường mang nội dung: nhóm theo hoặc gộp trên chúng cũng phải ghi nhật ký.
    _audit_content_fields = ("reason", "warnings")
    _description = "Bản nháp đơn nghỉ chờ người dùng xác nhận"
    _order = "create_date desc, id desc"

    user_id = fields.Many2one(
        "res.users", string="Người dùng", required=True, index=True,
        default=lambda self: self.env.user)
    employee_id = fields.Many2one("hr.employee", string="Nhân viên", required=True)
    conversation_id = fields.Many2one(
        "hr.timeoff.assistant.conversation", string="Phiên hội thoại", ondelete="cascade")
    holiday_status_id = fields.Many2one(
        "hr.leave.type", string="Loại nghỉ phép", required=True)
    date_from = fields.Datetime(string="Từ ngày", required=True)
    date_to = fields.Datetime(string="Đến ngày", required=True)
    number_of_days = fields.Float(string="Số ngày quy đổi")
    reason = fields.Char(string="Lý do")
    warnings = fields.Json(string="Danh sách cảnh báo")
    state = fields.Selection(
        [("pending", "Chờ xác nhận"), ("submitted", "Đã gửi"),
         ("cancelled", "Đã hủy"), ("expired", "Hết hạn")],
        string="Trạng thái", default="pending", required=True, index=True)
    expires_at = fields.Datetime(
        string="Hết hạn lúc", required=True, index=True,
        default=lambda self: fields.Datetime.now() + DRAFT_LIFETIME)
    leave_id = fields.Many2one(
        "hr.leave", string="Đơn đã tạo", readonly=True, ondelete="set null")

    # Odoo 19 bỏ qua _sql_constraints (POC-09): phải dùng models.Constraint.
    # Lớp chống tạo đơn trùng cuối cùng, kể cả khi hai yêu cầu xác nhận chạy cùng lúc.
    _one_leave_per_draft = models.Constraint(
        "UNIQUE(leave_id)",
        "Mỗi bản nháp chỉ được tạo ra tối đa một đơn nghỉ.",
    )

    # --- HTA-52: cho lớp ghi nhật ký biết phiên và chủ của bản ghi ---------------

    def _audit_conversation(self):
        return self.conversation_id

    def _audit_owner(self):
        return self.user_id
