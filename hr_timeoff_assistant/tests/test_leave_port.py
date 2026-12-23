"""Cổng LeavePort đọc đúng số dư từ hr_holidays, và chỉ của người đang hỏi (REQ-FUNC-02)."""

from datetime import date

from odoo.tests import tagged

from ..services.adapters.odoo_leave import OdooLeave
from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_leave_port")
class TestOdooLeave(AssistantCase):
    def test_balances(self):
        kind = self.env["hr.leave.type"].create({"name": "Phép năm", "requires_allocation": True})
        a = self.env["hr.leave.allocation"].create({
            "name": "x", "employee_id": self.employee_a.id, "holiday_status_id": kind.id,
            "number_of_days": 5, "date_from": "2026-01-01"})
        if a.state != "validate":
            a.action_approve()
        mine = OdooLeave(self.env(user=self.user_a)).balances(date(2026, 12, 22))
        [b] = [b for b in mine if b.leave_type == "Phép năm"]
        self.assertEqual((b.allocated, b.taken, b.pending, b.remaining), (5, 0, 0, 5))
        self.assertEqual([x for x in OdooLeave(self.env(user=self.user_b)).balances(date(2026, 12, 22))
                          if x.leave_type == "Phép năm"], [])
