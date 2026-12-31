"""Kiểm thử HTA-25, DEC-22 trong Odoo thật: rút đơn xong thì người duyệt và chính nhân viên vẫn tra được.

Truy vết: REQ-FUNC-07, REQ-APPR-02, REQ-SEC-02, BR-03, DEC-22 → SDS 3.3.9, 5.4.2 → T-FUNC-10, T-APPR-01, T-SEC-06.
"""
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger

from ..services.application.tool_registry import ToolError
from ..services.bootstrap import leave_request_service
from .common import HtaCommon, call_tool, future_monday

TOOL = "get_team_leave_requests"


@tagged("post_install", "-at_install", "hta_withdraw")
class TestWithdrawalTrace(HtaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday(14)
        cls.Trace = cls.env["hr.timeoff.assistant.withdrawal"]
        cls.admin = new_test_user(
            cls.env, login="hta_quan_tri", groups="base.group_system,hr_holidays.group_hr_holidays_manager")
        # Quản lý khác, không phụ trách người có đơn trong các test dưới đây.
        cls.other_manager = new_test_user(
            cls.env, login="hta_ql_khac", groups="base.group_user,hr_holidays.group_hr_holidays_responsible")
        cls.emp_b.leave_manager_id = cls.other_manager  # không phụ trách ai thì Odoo tự gỡ nhóm người duyệt

    def leave(self, employee=None, start=None):
        start = start or self.monday
        return self.new_leave(employee or self.emp_a, self.lt_alloc, start, start + timedelta(days=1))

    def withdraw_in_chat(self, leave):
        self.env.flush_all()
        self.env.invalidate_all()
        return leave_request_service(self.env(user=leave.employee_id.user_id)).withdraw(leave.id)

    def ask(self, user, state="withdrawn", **arguments):
        self.env.flush_all()
        self.env.invalidate_all()
        return call_tool(self.env(user=user), TOOL, state=state, **arguments)["answer"]

    def test_withdrawn_in_the_chat(self):
        leave = self.leave()
        number = leave.id
        self.withdraw_in_chat(leave)
        self.assertFalse(leave.exists())
        trace = self.Trace.search([])
        self.assertEqual(
            (trace.employee_id, trace.holiday_status_id, trace.leave_ref, trace.request_date_from,
             trace.request_date_to, trace.number_of_days, trace.user_id, trace.was_approved),
            (self.emp_a, self.lt_alloc, number, self.monday, self.monday + timedelta(days=1), 2.0, self.u_a, False))
        for user in (self.u_hr, self.admin, self.u_ql):
            with self.subTest(user.login):
                answer = self.ask(user)
                self.assertIn(f"{self.emp_a.name}: {self.lt_alloc.name}", answer)
                self.assertIn("đã rút ngày", answer)
                self.assertIn(f"{self.monday:%d/%m/%Y}", answer)

    def test_deleted_on_the_time_off_screen(self):
        """Không qua trợ lý: nhân viên bấm xóa trên Time Off, hoặc nhân sự xóa giúp."""
        self.leave().with_user(self.u_a).unlink()
        self.leave(start=self.monday + timedelta(days=7)).with_user(self.u_hr).unlink()
        self.assertEqual(self.Trace.search([]).mapped("user_id"), self.u_a | self.u_hr)
        self.assertIn(f"bởi {self.u_hr.name}", self.ask(self.u_hr))

    def test_cancelled_after_approval(self):
        """Đơn đã duyệt thì Odoo cho hủy chứ không xóa: vẫn phải kể ra, và không ghi hai lần."""
        leave = self.leave()
        leave.with_user(self.u_ql).action_approve()
        leave.with_user(self.u_a)._action_user_cancel("Đổi kế hoạch")
        self.assertEqual((leave.state, self.Trace.search_count([])), ("cancel", 0))
        self.assertIn("đã hủy ngày", self.ask(self.u_hr))
        leave.with_user(self.admin).unlink()  # dọn đơn đã hủy thì không tính là rút đơn
        self.assertEqual(self.Trace.search_count([]), 0)

    def test_each_person_sees_what_odoo_lets_them_see(self):
        self.withdraw_in_chat(self.leave())
        for user, count in ((self.u_a, 1), (self.u_ql, 1), (self.u_hr, 1), (self.admin, 1),
                            (self.other_manager, 0), (self.emp_b.user_id, 0)):
            with self.subTest(user.login):
                self.assertEqual(self.Trace.with_user(user).search_count([]), count)
        self.assertIn("Chưa có đơn nghỉ nào", self.ask(self.other_manager))
        with self.assertRaises(ToolError) as caught:
            self.ask(self.u_a)
        self.assertEqual(caught.exception.code, "TOOL_NOT_ALLOWED")

    def test_nobody_can_change_the_trace(self):
        self.withdraw_in_chat(self.leave())
        trace = self.Trace.search([])
        for user in (self.u_a, self.u_hr, self.admin):
            with self.subTest(user.login), mute_logger("odoo.addons.base.models.ir_model"):
                with self.assertRaises(AccessError):
                    trace.with_user(user).write({"number_of_days": 9})
                with self.assertRaises(AccessError):
                    trace.with_user(user).unlink()
        with self.assertRaises(AccessError), mute_logger("odoo.addons.base.models.ir_rule"):
            self.Trace.with_user(self.emp_b.user_id).create({
                "employee_id": self.emp_a.id, "holiday_status_id": self.lt_alloc.id,
                "request_date_from": self.monday, "request_date_to": self.monday})

    def test_employee_finds_their_own_withdrawn_request(self):
        self.withdraw_in_chat(self.leave())
        self.env.invalidate_all()
        answer = call_tool(self.env(user=self.u_a), "get_my_leave_requests", state="cancelled")["answer"]
        self.assertIn("đã hủy hoặc đã rút", answer)
        self.assertIn("2 ngày, đã rút", answer)
        self.assertNotIn("[Mở đơn]", answer)  # đơn không còn để mở
        self.assertIn("không có đơn nghỉ nào", call_tool(self.env(user=self.u_a), "get_my_leave_requests")["answer"])

    def test_period(self):
        self.withdraw_in_chat(self.leave())
        far = str(self.monday + timedelta(days=300))
        self.assertIn("Chưa có", self.ask(self.u_hr, date_from=far, date_to=far))
        self.assertIn("Có 1", self.ask(self.u_hr, date_from=str(self.monday), date_to=str(self.monday)))

    def test_approved_and_refused(self):
        approved, refused = self.leave(), self.leave(start=self.monday + timedelta(days=7))
        approved.with_user(self.u_ql).action_approve()
        refused.with_user(self.u_ql).action_refuse()
        self.assertIn(f"đã duyệt ngày {approved.write_date:%d/%m/%Y}"[:9], self.ask(self.u_hr, "approved"))
        self.assertIn("bị từ chối ngày", self.ask(self.u_hr, "refused"))
        self.assertIn("Chưa có", self.ask(self.other_manager, "refused"))

    def test_withdrawing_leaves_no_trace_when_odoo_refuses(self):
        leave = self.leave()
        leave.with_user(self.u_ql).action_approve()
        with self.assertRaises(Exception), self.env.cr.savepoint():
            leave.with_user(self.u_a).unlink()
        self.assertEqual(self.Trace.search_count([]), 0)

    def test_list_view_opens(self):
        self.withdraw_in_chat(self.leave())
        self.Trace.with_user(self.u_hr).get_views([(False, "list"), (False, "search")])
        self.assertIn(self.emp_a.name, self.Trace.search([]).display_name)
