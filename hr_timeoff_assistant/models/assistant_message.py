"""Tin nhắn trong một phiên hội thoại (HTA-04, SDS 3.3.2, 4.3).

Trường ``citation_ids`` (quan hệ tới đoạn văn bản đã trích dẫn) sẽ thêm ở HTA-15,
cùng lúc với model ``hr.timeoff.assistant.chunk`` của kho tri thức.
"""
from odoo import api, fields, models

INTENTS = [
    ("policy_query", "Tra cứu chính sách"),
    ("data_action", "Thao tác dữ liệu"),
    ("out_of_scope", "Ngoài phạm vi"),
]


class AssistantMessage(models.Model):
    _name = "hr.timeoff.assistant.message"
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
