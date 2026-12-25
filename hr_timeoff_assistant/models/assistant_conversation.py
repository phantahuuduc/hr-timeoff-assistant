"""Phiên hội thoại giữa một người dùng và trợ lý (HTA-04, SDS 3.3.1, 4.2)."""
from odoo import api, fields, models

TITLE_LENGTH = 60


class AssistantConversation(models.Model):
    _name = "hr.timeoff.assistant.conversation"
    # HTA-52: quản trị đọc dữ liệu của người khác thì ghi nhật ký (SDS 8.2.1).
    _inherit = ["hr.timeoff.assistant.admin.read.audit"]
    # Trường mang nội dung: nhóm theo hoặc gộp trên chúng cũng phải ghi nhật ký.
    _audit_content_fields = ("name",)
    _description = "Phiên hội thoại trợ lý nghỉ phép"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Tiêu đề", compute="_compute_name", store=True)
    user_id = fields.Many2one(
        "res.users", string="Người dùng", required=True, ondelete="cascade",
        default=lambda self: self.env.user, index=True)
    employee_id = fields.Many2one(
        "hr.employee", string="Nhân viên", compute="_compute_employee", store=True)
    message_ids = fields.One2many(
        "hr.timeoff.assistant.message", "conversation_id", string="Tin nhắn")
    message_count = fields.Integer(
        string="Số tin nhắn", compute="_compute_message_count", store=True)
    state = fields.Selection(
        [("open", "Đang mở"), ("closed", "Đã đóng")],
        string="Trạng thái", default="open", required=True, index=True)
    last_activity = fields.Datetime(
        string="Hoạt động gần nhất", default=fields.Datetime.now,
        required=True, index=True)

    @api.depends("message_ids.content", "message_ids.role")
    def _compute_name(self):
        """Tiêu đề = 60 ký tự đầu của tin nhắn người dùng đầu tiên."""
        for conversation in self:
            first = conversation.message_ids.filtered(lambda m: m.role == "user")[:1]
            text = " ".join((first.content or "").split())
            if len(text) > TITLE_LENGTH:
                text = text[:TITLE_LENGTH].rstrip() + "…"
            conversation.name = text or "Phiên hội thoại mới"

    @api.depends("name", "user_id")
    @api.depends_context("uid")
    def _compute_display_name(self):
        """Tiêu đề là chữ người dùng gõ, nên chỉ chủ phiên thấy. Người khác thấy số phiên (HTA-53).

        Odoo đọc tên hiển thị của trường liên kết bằng quyền hệ thống. Ai đọc được nhật ký hay đơn nghỉ thì
        đọc được tên phiên gắn ở đó, dù không có quyền mở phiên."""
        for conversation in self:
            own = conversation.user_id == self.env.user
            conversation.display_name = conversation.name if own else f"Phiên #{conversation.id}"

    @api.depends("user_id")
    def _compute_employee(self):
        # employee_id của res.users là trường tính theo công ty đang chọn
        for conversation in self:
            conversation.employee_id = conversation.user_id.employee_id

    @api.depends("message_ids")
    def _compute_message_count(self):
        for conversation in self:
            conversation.message_count = len(conversation.message_ids)

    # --- HTA-52: cho lớp ghi nhật ký biết phiên và chủ của bản ghi ---------------

    def _audit_conversation(self):
        return self

    def _audit_owner(self):
        return self.user_id
