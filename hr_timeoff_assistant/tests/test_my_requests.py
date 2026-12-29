"""Kiểm thử HTA-21: get_my_leave_requests trên dữ liệu thật của hr_holidays (T-FUNC-07; REQ-FUNC-06).

Gọi qua sổ công cụ thật bằng quyền nhân viên thường. Nhãn của năm trạng thái kiểm thêm ở
``test_functions_leave_approval_ops.py``, câu chữ ở ``services/tests/test_my_requests.py``.
"""
from datetime import timedelta

from odoo.tests import tagged

from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import HtaCommon, future_monday


@tagged("post_install", "-at_install", "hta_my_requests")
class TestMyLeaveRequests(HtaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday(20)
        cls.lt_both = cls.env["hr.leave.type"].create({
            "name": "Duyệt hai lần (test)", "requires_allocation": False, "leave_validation_type": "both",
            "request_unit": "day", "responsible_ids": [(6, 0, cls.u_hr.ids)]})

    def _leave(self, employee, week, leave_type=None, days=1):
        start = self.monday + timedelta(weeks=week)
        return self.new_leave(employee, leave_type or self.lt_alloc, start, start + timedelta(days=days - 1))

    def _port(self, user=None):
        self.env.flush_all()
        self.env.invalidate_all()
        return OdooLeave(self.env(user=user or self.u_a))

    def _ids(self, *args, user=None):
        return [r.id for r in self._port(user).my_requests(*(args or ((), None, None, 11)))]

    def test_plain_employee_sees_who_is_approving(self):
        leave = self._leave(self.emp_a, 0, days=2)
        answer = registry.dispatch(tool_context(self._port().env), "get_my_leave_requests", {})["answer"]
        self.assertIn(f"Đơn số {leave.id}: Phép năm (test), ", answer)
        self.assertIn("2 ngày, chờ duyệt (người duyệt: ql)", answer.replace(self.u_ql.name, "ql"))
        self.assertIn(f"[Mở đơn](/odoo/time-off/{leave.id})", answer)

    def test_approver_follows_the_step(self):
        leave = self._leave(self.emp_a, 0, self.lt_both)
        [first] = self._port().my_requests((), None, None, 11)
        self.assertEqual((first.state, first.waiting_for), ("confirm", (self.u_ql.name,)))
        leave.with_user(self.u_ql).action_approve()
        [second] = self._port().my_requests((), None, None, 11)
        self.assertEqual((second.state, second.waiting_for), ("validate1", (self.u_hr.name,)))
        leave.with_user(self.u_hr).action_approve()
        [done] = self._port().my_requests((), None, None, 11)
        self.assertEqual((done.state, done.waiting_for), ("validate", ()))

    def test_only_own_leaves_whatever_the_role(self):
        mine, other = self._leave(self.emp_hr, 0, self.lt_free), self._leave(self.emp_a, 0)
        self.assertTrue(other.with_user(self.u_hr).has_access("read"))  # nhân sự đọc được đơn của A
        self.assertEqual(self._ids(user=self.u_hr), [mine.id])
        self.assertEqual(self._ids(user=self.u_ql), [])

    def test_order_filters_and_limit(self):
        first, second, third = (self._leave(self.emp_a, week, self.lt_free) for week in (0, 1, 2))
        waiting = self._leave(self.emp_a, 3)
        self.assertEqual(self._ids(), [waiting.id, third.id, second.id, first.id])
        self.assertEqual(self._ids((), None, None, 2), [waiting.id, third.id])
        self.assertEqual(self._ids(("confirm", "validate1"), None, None, 11), [waiting.id])
        day = second.request_date_from
        self.assertEqual(self._ids((), day, day, 11), [second.id])
        self.assertEqual(self._ids((), None, day, 11), [second.id, first.id])
        self.assertEqual(self._ids((), day + timedelta(days=1), None, 11), [waiting.id, third.id])
