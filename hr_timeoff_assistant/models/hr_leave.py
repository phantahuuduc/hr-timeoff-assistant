"""Đánh dấu đơn nghỉ do trợ lý tạo (HTA-06, SDS 3.3.6, DEC-11).

Chỉ THÊM trường, không ghi đè create/write/action_approve/_action_validate của hr_holidays:
mọi kiểm tra số dư, trùng lịch, phân quyền duyệt vẫn do Odoo làm như đơn tạo bằng tay.
"""
from odoo import fields, models


class HrLeave(models.Model):
    _inherit = "hr.leave"

    assistant_origin = fields.Boolean(
        string="Tạo từ trợ lý", default=False, readonly=True, copy=False)
    assistant_conversation_id = fields.Many2one(
        "hr.timeoff.assistant.conversation", string="Phiên hội thoại nguồn",
        readonly=True, copy=False, ondelete="set null")
