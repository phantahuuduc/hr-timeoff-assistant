"""Phần thêm vào ``hr.leave``: đánh dấu đơn do trợ lý tạo (HTA-06, SDS 3.3.6, DEC-11) và cảnh báo nhiều
người cùng phòng nghỉ một ngày (HTA-74, SDS 3.3.8, DEC-19).

Không ghi đè create/write/action_approve/_action_validate của hr_holidays: mọi kiểm tra số dư, trùng lịch,
phân quyền duyệt vẫn do Odoo làm như đơn tạo bằng tay.
"""
from odoo import api, fields, models

from ..services.bootstrap import post_team_absence_warning, team_absence_warning


class HrLeave(models.Model):
    _inherit = "hr.leave"

    assistant_origin = fields.Boolean(
        string="Tạo từ trợ lý", default=False, readonly=True, copy=False)
    assistant_conversation_id = fields.Many2one(
        "hr.timeoff.assistant.conversation", string="Phiên hội thoại nguồn",
        readonly=True, copy=False, ondelete="set null")
    # Không lưu: đồng nghiệp rút đơn hay đổi ngày thì nhãn phải đổi theo.
    team_absence_warning = fields.Char(
        string="Cảnh báo nhiều người cùng nghỉ", compute="_compute_team_absence_warning")

    @api.depends("employee_id", "request_date_from", "request_date_to", "state")
    def _compute_team_absence_warning(self):
        for leave in self:
            # Đơn đang soạn trên form chưa có bản ghi: chưa phải đơn nên chưa cảnh báo.
            leave.team_absence_warning = team_absence_warning(leave._origin) if leave._origin else False

    def activity_update(self):
        """Odoo gọi hàm này ngay sau khi tạo đơn, để báo người duyệt. Đăng thêm cảnh báo ở đúng lúc đó, cho cả
        đơn tạo tay lẫn đơn do trợ lý tạo, mà không phải ghi đè ``create`` (DEC-19)."""
        result = super().activity_update()
        if not self.env.context.get("mail_activity_automation_skip"):
            # Loại phép không cần duyệt vào thẳng ``validate``, quản lý vẫn cần biết.
            submitted = self.filtered(lambda leave: leave.state == "confirm" or (
                leave.state == "validate" and leave.validation_type == "no_validation"))
            # Odoo gọi hàm này bằng sudo(): trả về quyền người dùng trước khi đọc lịch của người khác.
            for leave in submitted.sudo(False):
                post_team_absence_warning(leave)
        return result
