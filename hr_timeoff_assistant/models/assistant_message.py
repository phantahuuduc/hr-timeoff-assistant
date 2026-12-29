"""Tin nhắn trong một phiên hội thoại (HTA-04, SDS 3.3.2, 4.3, DEC-17).

Trường ``citations`` (bản chụp JSON, DEC-17) lưu nguồn trích dẫn của câu trả lời RAG (HTA-16),
không cần ``sudo()`` hay mở quyền đọc bảng ``chunk`` cho nhân viên thường.
"""
from odoo import api, fields, models

INTENTS = [
    ("policy_query", "Tra cứu chính sách"),
    ("data_action", "Thao tác dữ liệu"),
    ("out_of_scope", "Ngoài phạm vi"),
]


class AssistantMessage(models.Model):
    _name = "hr.timeoff.assistant.message"
    # HTA-52: quản trị đọc dữ liệu của người khác thì ghi nhật ký (SDS 8.2.1).
    _inherit = ["hr.timeoff.assistant.admin.read.audit"]
    # Trường mang nội dung: nhóm theo hoặc gộp trên chúng cũng phải ghi nhật ký.
    _audit_content_fields = ("content", "tool_calls")
    _description = "Tin nhắn trong phiên hội thoại"
    _order = "create_date asc, id asc"

    conversation_id = fields.Many2one(
        "hr.timeoff.assistant.conversation", string="Phiên hội thoại",
        required=True, ondelete="cascade", index=True)
    role = fields.Selection(
        [("user", "Người dùng"), ("assistant", "Trợ lý")],
        string="Vai trò", required=True)
    content = fields.Text(string="Nội dung", required=True)
    intent = fields.Selection(INTENTS, string="Ý định", index=True)
    confidence = fields.Float(string="Độ tin cậy phân loại", digits=(3, 2))
    citations = fields.Json(string="Trích dẫn")
    tool_calls = fields.Json(string="Công cụ đã gọi")
    draft_id = fields.Many2one(
        "hr.timeoff.assistant.draft", string="Bản nháp đính kèm", ondelete="set null")
    token_in = fields.Integer(string="Token đầu vào", default=0)
    token_out = fields.Integer(string="Token đầu ra", default=0)
    latency_ms = fields.Integer(string="Thời lượng (ms)", default=0)

    @api.model_create_multi
    def create(self, vals_list):
        messages = super().create(vals_list)
        # Mỗi tin nhắn mới làm phiên "còn sống": tác vụ định kỳ đóng phiên quá 24 giờ dựa vào đây.
        messages.conversation_id.write({"last_activity": fields.Datetime.now()})
        return messages

    # --- HTA-52: cho lớp ghi nhật ký biết phiên và chủ của bản ghi ---------------

    def _audit_conversation(self):
        return self.conversation_id

    def _audit_owner(self):
        return self.conversation_id.user_id
