"""Kiểm thử HTA-26: get_pending_approvals trên dữ liệu thật của hr_holidays (T-APPR-01; REQ-APPR-02, DEC-10).

Trọng tâm: danh sách đúng bằng những đơn mà Odoo cho người hỏi duyệt lúc này. Câu chữ và việc họ tên
không tới mô hình kiểm ở ``services/tests/test_approvals.py``.
"""
from datetime import date, timedelta

from odoo.tests import new_test_user, tagged

from ..services.adapters.odoo_approvals import APPROVAL_URL, OdooApprovals
from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

NAME = "get_pending_approvals"
MON = date(2027, 3, 8)
TUE, WED, THU, FRI = (MON + timedelta(days=i) for i in range(1, 5))


@tagged("post_install", "-at_install", "hta_approvals")
class TestPendingApprovals(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login="hta_ql", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.emp_manager = cls.env["hr.employee"].create({"name": "Quản lý", "user_id": cls.manager.id})
        cls.employee_a.leave_manager_id = cls.manager  # Odoo tự thêm nhóm responsible (POC-00b)
        cls.by_manager, cls.by_hr, cls.by_both = (
            cls.env["hr.leave.type"].create({
                "name": f"Loại {kind}", "requires_allocation": False, "request_unit": "day",
                "leave_validation_type": kind})
            for kind in ("manager", "hr", "both"))

    def _leave(self, employee, day, leave_type=None, end=None):
        leave = self.env["hr.leave"].with_user(employee.user_id).create({
            "employee_id": employee.id, "holiday_status_id": (leave_type or self.by_manager).id,
            "name": "Đi khám bệnh riêng tư", "request_date_from": day, "request_date_to": end or day})
        self.assertEqual(leave.state, "confirm")
        return leave

    def _env(self, user):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env(user=user)

    def _pending(self, user=None):
        return OdooApprovals(self._env(user or self.manager)).pending()

    def _urls(self, user=None):
        return [p.url for p in self._pending(user)]

    @staticmethod
    def _url(leave):
        return f"{APPROVAL_URL}/{leave.id}"

    def test_manager_sees_only_the_team(self):
        later = self._leave(self.employee_a, WED)
        first = self._leave(self.employee_a, MON, end=TUE)
        self._leave(self.employee_b, MON)  # không phải cấp dưới
        self._leave(self.emp_manager, MON)  # đơn của chính quản lý
        self.assertFalse(self.manager.has_group("hr_holidays.group_hr_holidays_user"))  # DEC-10
        self.assertEqual(self._urls(), [self._url(first), self._url(later)])
        found = self._pending()[0]
        self.assertEqual(
            (found.employee_name, found.leave_type, found.date_from, found.date_to, found.number_of_days,
             found.second_approval),
            (self.employee_a.name, "Loại manager", MON, TUE, 2.0, False))

    def test_answer_has_no_reason(self):
        leave = self._leave(self.employee_a, MON)
        answer = registry.dispatch(tool_context(self._env(self.manager)), NAME, {})["answer"]
        self.assertIn(self.employee_a.name, answer)
        self.assertIn(f"[Mở đơn]({self._url(leave)})", answer)
        self.assertNotIn("khám bệnh", answer)

    def test_plain_employee_may_not_use_the_tool(self):
        self._leave(self.employee_a, MON)
        ctx = tool_context(self._env(self.user_b))
        self.assertNotIn(NAME, [declared["name"] for declared in registry.declarations(ctx)])
        with self.assertRaises(ToolError) as caught:
            registry.dispatch(ctx, NAME, {})
        self.assertEqual(caught.exception.code, "TOOL_NOT_ALLOWED")
        self.assertEqual(self._pending(self.user_b), [])  # cổng cũng không lộ gì

    def test_leave_approved_by_hr_is_not_waiting_for_the_manager(self):
        leave = self._leave(self.employee_a, MON, self.by_hr)
        self.assertEqual(leave.with_user(self.manager).employee_id, self.employee_a)  # đọc được, không duyệt được
        self.assertEqual(self._urls(), [])
        self.assertIn(self._url(leave), self._urls(self.user_hr))

    def test_two_step_leave_moves_from_manager_to_hr(self):
        leave = self._leave(self.employee_a, MON, self.by_both)
        self.assertEqual(self._urls(), [self._url(leave)])
        leave.with_user(self.manager).action_approve()
        self.assertEqual(leave.state, "validate1")
        self.assertEqual(self._urls(), [])
        waiting = [p for p in self._pending(self.user_hr) if p.url == self._url(leave)]
        self.assertEqual([p.second_approval for p in waiting], [True])

    def test_decided_leaves_are_gone(self):
        approved, refused = self._leave(self.employee_a, MON), self._leave(self.employee_a, TUE)
        self.assertEqual(len(self._urls()), 2)
        approved.with_user(self.manager).action_approve()
        refused.with_user(self.manager).action_refuse()
        self.assertEqual((approved.state, refused.state), ("validate", "refuse"))
        self.assertEqual(self._urls(), [])

    def test_own_leave_counts_only_for_one_who_approves_oneself(self):
        emp_hr = self.env["hr.employee"].create({"name": "HR", "user_id": self.user_hr.id})
        own = self._leave(emp_hr, MON)
        self.assertTrue(own.with_user(self.user_hr).can_validate)  # Odoo cho phép, nhưng không phải việc đang chờ
        self.assertNotIn(self._url(own), self._urls(self.user_hr))
        emp_hr.leave_manager_id = self.user_hr
        self.assertIn(self._url(own), self._urls(self.user_hr))

    def test_request_day_follows_the_manager_timezone(self):
        leave = self._leave(self.employee_a, MON)
        self.env.flush_all()
        # 23:30 ngày 21 theo UTC là 6:30 sáng ngày 22 ở Việt Nam.
        self.env.cr.execute("UPDATE hr_leave SET create_date = %s WHERE id = %s", ["2026-12-21 23:30:00", leave.id])
        self.assertEqual([p.requested_on for p in self._pending()], [date(2026, 12, 22)])

    def test_link_points_at_the_odoo_approval_screen(self):
        action = self.env.ref("hr_holidays.hr_leave_action_action_approve_department")
        self.assertEqual((f"/odoo/{action.path}", action.res_model), (APPROVAL_URL, "hr.leave"))
