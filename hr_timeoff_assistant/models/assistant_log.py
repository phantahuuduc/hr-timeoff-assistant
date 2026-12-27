"""Nhật ký gọi công cụ và gọi mô hình (HTA-04, SDS 3.3.5, 4.7).

Chỉ lưu loại thao tác, tên, tham số ĐÃ LỌC, kết quả và số đo; không lưu nguyên văn câu hỏi
(BR-11). Việc lọc tham số là của ``odoo_call_log`` (HTA-29).
"""
from odoo import api, fields, models

KINDS = [
    ("tool", "Gọi công cụ"),
    ("llm", "Gọi mô hình"),
    ("embed", "Sinh embedding"),
    ("rate_limited", "Vượt hạn mức"),
    ("provider_error", "Lỗi nhà cung cấp"),
    # HTA-52: quản trị đọc dữ liệu hội thoại của người khác (SDS 8.2.1, REQ-SEC-03).
    ("admin_read", "Quản trị đọc hội thoại"),
]


class AssistantLog(models.Model):
    _name = "hr.timeoff.assistant.log"
    _description = "Nhật ký gọi công cụ và gọi mô hình"
    _order = "create_date desc, id desc"
    _rec_name = "operation"

    user_id = fields.Many2one("res.users", string="Người dùng", required=True, index=True)
    conversation_id = fields.Many2one(
        "hr.timeoff.assistant.conversation", string="Phiên hội thoại",
        ondelete="set null", index=True)
    # Cột hiện trên màn hình (HTA-53). Cán bộ nhân sự không có quyền mở phiên của người khác, nên xuất tệp
    # với conversation_id sẽ báo lỗi quyền. Cột này chỉ ghi số phiên.
    conversation_label = fields.Char(string="Số phiên hội thoại", compute="_compute_conversation_label")
    kind = fields.Selection(KINDS, string="Loại", required=True, index=True)
    operation = fields.Char(string="Tên thao tác", required=True, index=True)
    arguments = fields.Json(string="Tham số đã lọc")
    success = fields.Boolean(string="Thành công", default=True, index=True)
    error_code = fields.Char(string="Mã lỗi")
    duration_ms = fields.Integer(string="Thời lượng (ms)", default=0)
    token_in = fields.Integer(string="Token đầu vào", default=0)
    token_out = fields.Integer(string="Token đầu ra", default=0)

    @api.depends("conversation_id")
    def _compute_conversation_label(self):
        for log in self:
            log.conversation_label = f"Phiên #{log.conversation_id.id}" if log.conversation_id else False
