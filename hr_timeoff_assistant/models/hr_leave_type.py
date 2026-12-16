"""Số ngày báo trước tối thiểu cho từng loại nghỉ (SDS 3.3.6).

Trợ lý dùng để CẢNH BÁO trên thẻ xác nhận (HTA-23), không chặn nộp đơn.
"""
from odoo import fields, models


class HrLeaveType(models.Model):
    _inherit = "hr.leave.type"

    min_notice_days = fields.Integer(
        string="Số ngày báo trước tối thiểu", default=0,
        help="Số ngày nhân viên cần nộp đơn trước ngày nghỉ. "
             "Trợ lý cảnh báo khi đơn không đáp ứng, nhưng không chặn.")
