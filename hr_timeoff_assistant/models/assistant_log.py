"""Nhật ký gọi công cụ và gọi mô hình (HTA-04, SDS 3.3.5, 4.7).

Chỉ lưu loại thao tác, tên, tham số ĐÃ LỌC, kết quả và số đo; không lưu nguyên văn câu hỏi
(BR-11). Việc lọc tham số là của ``odoo_call_log`` (HTA-29).
"""
from odoo import api, fields, models

from ..services.domain.log_labels import ACTIVITIES, OUTCOMES, activity, details, outcome, reason

KINDS = [
    ("tool", "Việc trợ lý làm"),
    ("llm", "Trợ lý soạn câu trả lời"),
    ("embed", "Trợ lý đọc tài liệu"),
    ("rate_limited", "Hỏi quá nhiều trong một giờ"),
    ("provider_error", "Sự cố dịch vụ AI"),
    # HTA-52: quản trị đọc dữ liệu hội thoại của người khác (SDS 8.2.1, REQ-SEC-03).
    ("admin_read", "Quản trị xem hội thoại"),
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
    # Bốn cột bằng lời thường cho người làm nhân sự; câu chữ ở ``services/domain/log_labels.py``. Hai cột đầu lưu mã
    # vào cơ sở dữ liệu để lọc và nhóm được; đổi câu chữ thì dòng cũ cũng đổi theo.
    activity = fields.Selection(
        list(ACTIVITIES.items()), string="Việc", compute="_compute_activity", store=True, index=True,
        help="Người dùng nhờ trợ lý làm gì.")
    outcome = fields.Selection(
        list(OUTCOMES.items()), string="Kết quả", compute="_compute_outcome", store=True, index=True,
        help="Đã xong: trợ lý làm được.\n"
             "Đã hỏi lại: thiếu thông tin nên trợ lý hỏi lại, đây là chuyện bình thường.\n"
             "Chưa làm được: không hợp lệ, người dùng đã được báo lý do.\n"
             "Không được phép: trợ lý chặn vì người dùng không có quyền.\n"
             "Sự cố hệ thống: cần người quản trị xem.")
    reason = fields.Char(string="Giải thích", compute="_compute_reason", help="Vì sao chưa xong và cần làm gì tiếp.")
    details = fields.Char(string="Chi tiết", compute="_compute_details", help="Ngày nghỉ hoặc đơn được nhắc tới.")
    # Cột hiện trên màn hình (HTA-53). Cán bộ nhân sự không có quyền mở phiên của người khác, nên xuất tệp
    # với conversation_id sẽ báo lỗi quyền. Cột này chỉ ghi số phiên.
    conversation_label = fields.Char(string="Số phiên trò chuyện", compute="_compute_conversation_label")
    kind = fields.Selection(KINDS, string="Nhóm việc", required=True, index=True)
    operation = fields.Char(string="Tên kỹ thuật", required=True, index=True)
    arguments = fields.Json(string="Tham số đã lọc")
    success = fields.Boolean(string="Thành công", default=True, index=True)
    error_code = fields.Char(string="Mã lỗi")
    duration_ms = fields.Integer(string="Thời lượng (ms)", default=0)
    token_in = fields.Integer(string="Token đầu vào", default=0)
    token_out = fields.Integer(string="Token đầu ra", default=0)

    @api.depends("operation")
    def _compute_activity(self):
        for log in self:
            log.activity = activity(log.operation)

    @api.depends("success", "error_code")
    def _compute_outcome(self):
        for log in self:
            log.outcome = outcome(log.success, log.error_code)

    @api.depends("success", "error_code")
    def _compute_reason(self):
        for log in self:
            log.reason = reason(log.success, log.error_code)

    @api.depends("arguments", "kind")
    def _compute_details(self):
        for log in self:
            log.details = log._admin_read_details() if log.kind == "admin_read" else details(log.arguments)

    def _admin_read_details(self):
        """Quản trị đã xem hội thoại của ai, bao nhiêu mục."""
        found = self.arguments if isinstance(self.arguments, dict) else {}
        owner = found.get("owner_id")
        name = self.env["res.users"].browse(owner).exists().name if isinstance(owner, int) else ""
        count = len(found["record_ids"]) if isinstance(found.get("record_ids"), list) else 0
        return ", ".join(part for part in (f"Của {name}" if name else "", f"{count} mục" if count else "") if part)

    @api.depends("activity")
    def _compute_display_name(self):
        for log in self:
            log.display_name = ACTIVITIES[log.activity or activity(log.operation)]

    @api.depends("conversation_id")
    def _compute_conversation_label(self):
        for log in self:
            log.conversation_label = f"Phiên #{log.conversation_id.id}" if log.conversation_id else False
