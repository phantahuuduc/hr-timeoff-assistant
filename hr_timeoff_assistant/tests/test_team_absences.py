"""Kiểm thử HTA-64: get_team_absences trên dữ liệu thật của hr_holidays (T-FUNC-15; REQ-FUNC-08, BR-08).

Gọi qua sổ công cụ thật bằng quyền nhân viên thường. Câu chữ và việc họ tên không tới mô hình kiểm ở
``services/tests/test_team_absences.py``.
"""
from datetime import date, datetime, timedelta

from odoo.tests import new_test_user, tagged

from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

VN_TZ = "Asia/Ho_Chi_Minh"
MON = date(2027, 3, 8)
TUE, WED, THU, FRI = (MON + timedelta(days=i) for i in range(1, 5))


@tagged("post_install", "-at_install", "hta_team_absences")
class TestTeamAbsences(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dept, cls.other_dept = cls.env["hr.department"].create([
            {"name": "HTA Kế toán"}, {"name": "HTA Kho"}])
        calendar = cls.env.company.resource_calendar_id.copy({"name": "HTA lịch VN", "tz": VN_TZ})
        cls.employee_c = cls.env["hr.employee"].create({"name": "Nhân viên C"})
        (cls.employee_a + cls.employee_b + cls.employee_c).write({
            "department_id": cls.dept.id, "resource_calendar_id": calendar.id, "tz": VN_TZ})
        cls.leave_type.write({"name": "Nghỉ ốm bí mật", "leave_validation_type": "hr"})

    def _leave(self, employee, start, end=None, state="confirm"):
        leave = self.env["hr.leave"].create({
            "employee_id": employee.id, "holiday_status_id": self.leave_type.id, "name": "Đi khám bệnh riêng tư",
            "request_date_from": start, "request_date_to": end or start})
        if state == "validate":
            leave.action_approve()
        elif state == "refuse":
            leave.action_refuse()
        self.assertEqual(leave.state, state)
        return leave

    def _env(self, user=None):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env(user=user or self.user_a)

    def _absences(self, start=MON, end=FRI, user=None):
        return [(a.employee_name, a.date_from, a.date_to)
                for a in OdooLeave(self._env(user)).team_absences(start, end)]

    def _answer(self, start=MON, end=FRI, user=None):
        return registry.dispatch(tool_context(self._env(user)), "get_team_absences",
                                 {"date_from": start.isoformat(), "date_to": end.isoformat()})["answer"]

    def test_plain_employee_sees_names_and_dates_only(self):
        self._leave(self.employee_b, MON, TUE, state="validate")
        self._leave(self.employee_c, WED)
        self._leave(self.employee_a, FRI)  # chính người hỏi
        self.assertFalse(self.user_a.has_group("hr.group_hr_user"))
        self.assertEqual(self._absences(), [(self.employee_b.name, MON, TUE), ("Nhân viên C", WED, WED)])
        answer = self._answer()
        self.assertIn(f"- {self.employee_b.name}: từ 08/03/2027 đến 09/03/2027", answer)
        self.assertIn("- Nhân viên C: ngày 10/03/2027", answer)

    def test_officer_does_not_get_type_or_reason_either(self):
        self.env["hr.employee"].create({"name": "HR", "user_id": self.user_hr.id, "department_id": self.dept.id})
        self._leave(self.employee_b, MON)
        for user in (self.user_a, self.user_hr):
            with self.subTest(user=user.login):
                answer = self._answer(user=user)
                self.assertIn(self.employee_b.name, answer)
                self.assertNotIn("bí mật", answer)
                self.assertNotIn("khám bệnh", answer)

    def test_other_department_refused_and_archived_are_left_out(self):
        self.employee_c.department_id = self.other_dept
        self._leave(self.employee_c, MON)
        refused = self._leave(self.employee_b, MON, state="refuse")
        self.assertEqual(self._absences(), [])
        self.assertIn("Không có đồng nghiệp cùng phòng nào", self._answer())
        self.assertEqual(refused.state, "refuse")
        self.employee_c.department_id = self.dept
        self.assertEqual(len(self._absences()), 1)
        self.employee_c.active = False
        self.assertEqual(self._absences(), [])

    def test_only_leaves_touching_the_range_sorted_by_start(self):
        self._leave(self.employee_c, THU)
        self._leave(self.employee_b, MON, WED)
        self._leave(self.employee_b, FRI)
        self.assertEqual(self._absences(WED, THU), [(self.employee_b.name, MON, WED), ("Nhân viên C", THU, THU)])

    def test_dates_follow_the_employee_timezone(self):
        # Ca sáng từ 5 giờ ở Việt Nam bắt đầu lúc 22:00 hôm trước theo UTC.
        calendar = self.employee_b.resource_calendar_id
        calendar.attendance_ids.filtered(lambda line: line.day_period == "morning").hour_from = 5
        self.assertEqual(self._leave(self.employee_b, TUE).date_from, datetime(2027, 3, 8, 22))
        self.assertEqual(self._absences(), [(self.employee_b.name, TUE, TUE)])
        self.assertEqual(self._absences(MON, MON), [])

    def test_asker_without_department_or_employee(self):
        self._leave(self.employee_b, MON)
        self.employee_a.department_id = False
        lonely = new_test_user(self.env, login="hta_khong_ho_so", groups="base.group_user")
        for user, code in ((self.user_a, "NO_DEPARTMENT"), (lonely, "NO_EMPLOYEE")):
            with self.subTest(code), self.assertRaises(ToolError) as caught:
                self._answer(user=user)
            self.assertEqual(caught.exception.code, code)
