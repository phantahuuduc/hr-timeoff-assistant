"""Kiểm thử HTA-25 trong Odoo thật: ``cancel_leave_request`` và ``chat/withdraw`` (T-FUNC-10, T-FUNC-11, T-FUNC-12;
REQ-FUNC-07, REQ-SEC-03, BR-01, BR-02, DEC-09).

Chạy bằng quyền nhân viên thường. Các bước với cổng giả ở ``services/tests/test_cancel_request.py`` và
``services/tests/test_leave_service.py``.
"""
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from ..services.adapters.odoo_leave_writer import OdooLeaveWriter
from ..services.application.chat_service import ChatError
from ..services.application.tool_registry import ToolError
from ..services.bootstrap import leave_request_service
from ..services.ports.leave_writer import LeaveRefused
from .common import HtaCommon, HtaHttpCommon, call_tool, future_monday, odoo_balance

TOOL = "cancel_leave_request"
WITHDRAW = "/hr_timeoff_assistant/chat/withdraw"
HISTORY = "/hr_timeoff_assistant/chat/history"


class WithdrawCase(HtaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday(14)
        cls.lt_both = cls.env["hr.leave.type"].create({
            "name": "Duyệt hai lần (test)", "requires_allocation": False, "leave_validation_type": "both",
            "request_unit": "day", "responsible_ids": [(6, 0, cls.u_hr.ids)]})
        cls.conversation = cls.env["hr.timeoff.assistant.conversation"].create({"user_id": cls.u_a.id})

    def _leave(self, employee=None, leave_type=None, start=None, days=2):
        start = start or self.monday
        return self.new_leave(employee or self.emp_a, leave_type or self.lt_alloc, start,
                              start + timedelta(days=days - 1))

    def _approve(self, leave):
        leave.with_user(self.u_ql).action_approve()
        return leave


@tagged("post_install", "-at_install", "hta_withdraw")
class TestWithdraw(WithdrawCase):

    def tool(self, user=None, **arguments):
        self.env.flush_all()
        self.env.invalidate_all()
        return call_tool(self.env(user=user or self.u_a), TOOL, **arguments)

    def withdraw(self, leave, user=None):
        self.env.flush_all()
        self.env.invalidate_all()
        return leave_request_service(self.env(user=user or self.u_a)).withdraw(leave.id)

    def refused(self, code, error, call, *args, **kwargs):
        with self.assertRaises(error) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.message

    def test_tool_proposes_and_button_deletes(self):
        """T-FUNC-10."""
        leave = self._leave()
        before = self.leave_count()
        card = self.tool(date_from=str(self.monday), date_to=str(self.monday))["pending_action"]
        self.assertEqual(card, {"kind": "withdraw_leave", "leave_id": leave.id, "summary": {
            "leave_type": self.lt_alloc.name, "date_from": str(self.monday),
            "date_to": str(self.monday + timedelta(days=1)), "number_of_days": 2}})
        self.assertTrue(leave.exists())
        self.assertEqual(odoo_balance(self.emp_a, self.lt_alloc), 3)

        self.assertEqual(self.withdraw(leave), {"leave_id": leave.id, "withdrawn": True})
        self.assertFalse(leave.exists())
        self.assertEqual(self.leave_count(), before - 1)
        self.env.invalidate_all()
        self.assertEqual(odoo_balance(self.emp_a, self.lt_alloc), 5)
        self.assertIn("không tìm thấy", self.refused("FORBIDDEN", ChatError, self.withdraw, leave))

    def test_waiting_for_the_second_approval(self):
        leave = self._approve(self._leave(leave_type=self.lt_both))
        self.assertEqual(leave.state, "validate1")
        self.assertEqual(self.tool()["leave_id"], leave.id)
        self.assertTrue(self.withdraw(leave)["withdrawn"])

    def test_approved_leave_stays(self):
        """T-FUNC-11."""
        leave = self._approve(self._leave())
        self.assertEqual(leave.state, "validate")
        for message in (self.refused("LEAVE_NOT_WITHDRAWABLE", ToolError, self.tool, leave_id=leave.id),
                        self.refused("LEAVE_NOT_WITHDRAWABLE", ToolError, self.tool, date_from=str(self.monday)),
                        self.refused("LEAVE_NOT_WITHDRAWABLE", ChatError, self.withdraw, leave)):
            self.assertIn(f"[Mở đơn](/odoo/time-off/{leave.id})", message)
        self.assertEqual(leave.state, "validate")

    def test_someone_elses_leave_stays_whatever_the_role(self):
        """T-FUNC-12. Nhân sự và quản lý đọc được đơn của A nhưng cũng không rút hộ qua trợ lý."""
        leave = self._leave()
        self.assertTrue(leave.with_user(self.u_hr).has_access("unlink"))
        for user in (self.u_b, self.u_ql, self.u_hr):
            with self.subTest(user.login):
                self.refused("LEAVE_NOT_FOUND", ToolError, self.tool, user=user, leave_id=leave.id)
                self.refused("FORBIDDEN", ChatError, self.withdraw, leave, user=user)
        self.assertTrue(leave.exists())

    def test_odoo_has_the_last_word(self):
        """Luật của Odoo vẫn chặn dù lõi bỏ sót: đơn đã duyệt, và đơn có ngày nghỉ đã qua."""
        approved = self._approve(self._leave())
        past = self.env["hr.leave"].create({
            "employee_id": self.emp_a.id, "holiday_status_id": self.lt_both.id,
            "request_date_from": fields.Date.today() - timedelta(days=9),
            "request_date_to": fields.Date.today() - timedelta(days=5)})
        self.assertEqual(past.state, "confirm")
        for leave in (approved, past):
            with self.assertRaises(LeaveRefused):
                OdooLeaveWriter(self.env(user=self.u_a)).withdraw(leave.id)
            self.assertTrue(leave.exists())
        self.assertIn("đã qua", self.refused("LEAVE_NOT_WITHDRAWABLE", ChatError, self.withdraw, past))


@tagged("post_install", "-at_install", "hta_withdraw")
class TestWithdrawHttp(WithdrawCase, HtaHttpCommon):

    def call(self, route, login="nv_a", **params):
        self.authenticate(login, login)
        return self.rpc(route, **params)

    def test_withdraw_then_reload(self):
        leave = self._leave()
        denied = self.call(WITHDRAW, login="nv_b", leave_id=leave.id)
        self.assertEqual(denied["error"]["code"], "FORBIDDEN")
        self.assertTrue(leave.exists())
        self.assertEqual(self.call(WITHDRAW, leave_id=leave.id),
                         {"status": "ok", "data": {"leave_id": leave.id, "withdrawn": True}})
        self.env.invalidate_all()
        self.assertFalse(leave.exists())
        self.assertEqual(self.call(WITHDRAW, leave_id=leave.id)["error"]["code"], "FORBIDDEN")
        history = self.call(HISTORY)["data"]
        self.assertEqual([m["body"] for m in history["messages"]], ["Đã rút đơn nghỉ."])
        self.assertIsNone(history["pending_action"])
        logs = self.env["hr.timeoff.assistant.log"].search(
            [("operation", "=", "withdraw_leave_request")], order="id")
        self.assertEqual(logs.mapped("error_code"), ["FORBIDDEN", False, "FORBIDDEN"])
        self.assertNotIn(self.lt_alloc.name, str(logs.mapped("arguments")))

    def test_bad_id_is_forbidden(self):
        for bad in (None, "abc", -1, True, [1]):
            with self.subTest(bad):
                self.assertEqual(self.call(WITHDRAW, leave_id=bad)["error"]["code"], "FORBIDDEN")
