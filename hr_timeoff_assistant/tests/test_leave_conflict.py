"""Kiểm thử HTA-20: check_leave_conflict trên dữ liệu thật của hr_holidays (T-FUNC-02; REQ-FUNC-03, BR-08).

Gọi qua sổ công cụ thật với ``ToolContext`` dựng từ ``env`` của nhân viên thường, đúng đường mô hình
sẽ gọi. Phần ghép kết quả và cảnh báo kiểm ở ``services/tests/test_leave_conflict.py``.
"""
from datetime import date, datetime, timedelta

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged

from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from ..services.domain.leave_request import validate_request
from .common import AssistantCase

VN_TZ = "Asia/Ho_Chi_Minh"
MON = date(2027, 3, 8)
TUE, WED, THU, FRI, SAT, SUN, NEXT_MON = (MON + timedelta(days=i) for i in range(1, 8))


@tagged("post_install", "-at_install", "hta_leave_conflict")
class TestLeaveConflict(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dept, cls.other_dept = cls.env["hr.department"].create([
            {"name": "HTA Kế toán"}, {"name": "HTA Kho"}])
        cls.calendar_vn = cls.env.company.resource_calendar_id.copy({"name": "HTA lịch VN", "tz": VN_TZ})
        cls.user_c = new_test_user(cls.env, login="hta_user_c", groups="base.group_user")
        cls.employee_c = cls.env["hr.employee"].create({"name": "Nhân viên C", "user_id": cls.user_c.id})
        (cls.employee_a + cls.employee_b + cls.employee_c).write({
            "department_id": cls.dept.id, "resource_calendar_id": cls.calendar_vn.id, "tz": VN_TZ})
        cls.leave_type.leave_validation_type = "hr"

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

    def _port(self, user=None):
        self.env.flush_all()
        self.env.invalidate_all()
        return OdooLeave(self.env(user=user or self.user_a))

    def _call(self, start, end, user=None):
        env = self._port(user).env
        return registry.dispatch(tool_context(env), "check_leave_conflict",
                                 {"date_from": start.isoformat(), "date_to": end.isoformat()})

    # --- cả công cụ ---------------------------------------------------------

    def test_three_kinds_without_leaking_who_or_why(self):
        self._leave(self.employee_a, MON)
        self._leave(self.employee_b, WED)
        self.env["resource.calendar.leaves"].create({
            "name": "HTA lễ", "calendar_id": False,
            "date_from": datetime(2027, 3, 8, 17), "date_to": datetime(2027, 3, 9, 16, 59, 59)})  # thứ Ba, giờ VN
        before = self.env["hr.leave"].search_count([])
        result = self._call(MON, WED)
        self.assertEqual(result, {
            "date_from": "2027-03-08", "date_to": "2027-03-10", "working_days": 2.0,
            "conflicts": [
                {"type": "own_leave", "leave_type": self.leave_type.name, "date_from": "2027-03-08",
                 "date_to": "2027-03-08", "state": "chờ duyệt"},
                {"type": "public_holiday", "name": "HTA lễ", "date_from": "2027-03-09", "date_to": "2027-03-09"},
                {"type": "colleague", "count": 1},
            ],
            "balances": [],  # loại phép không quản lý bằng số dư
            "warnings": [],
        })
        self.assertNotIn(self.employee_b.name, repr(result))
        self.assertNotIn("khám bệnh", repr(result))
        self.assertEqual(self.env["hr.leave"].search_count([]), before)

    def test_user_without_employee(self):
        lonely = new_test_user(self.env, login="hta_khong_ho_so", groups="base.group_user")
        with self.assertRaises(ToolError) as caught:
            self._call(MON, TUE, user=lonely)
        self.assertEqual(caught.exception.code, "NO_EMPLOYEE")

    # --- số ngày làm việc ----------------------------------------------------

    def test_working_days_skip_the_weekend(self):
        port = self._port()
        self.assertEqual(port.working_days(FRI, NEXT_MON), 2.0)
        self.assertEqual(port.working_days(SAT, SUN), 0.0)

    def test_own_approved_leave_does_not_shrink_working_days(self):
        self._leave(self.employee_a, MON, TUE, state="validate")
        port = self._port()
        self.assertEqual(port.working_days(MON, WED), 3.0)
        # Thẻ xác nhận dùng duration(): phải cùng số, không ra 1 (hay 0 khi trùng trọn).
        self.assertEqual(port.duration(self.leave_type.id, validate_request(MON, WED)).number_of_days, 3.0)
        self.assertEqual(port.duration(self.leave_type.id, validate_request(MON, TUE)).number_of_days, 2.0)
        # Odoo từ chối đơn trùng chứ không trừ phần còn lại, nên 3 mới là con số đúng để báo.
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._leave(self.employee_a, MON, WED)

    def test_working_days_match_a_real_request(self):
        for start, end in ((MON, WED), (FRI, NEXT_MON)):
            with self.subTest(start=start):
                expected = self._port().working_days(start, end)
                self.assertEqual(self._leave(self.employee_a, start, end).number_of_days, expected)

    # --- đơn của chính mình --------------------------------------------------

    def test_own_leaves_only_active_and_touching_the_range(self):
        self._leave(self.employee_a, MON, TUE, state="validate")
        self._leave(self.employee_a, WED, state="refuse")
        self._leave(self.employee_a, FRI)
        found = [(lv.date_from, lv.date_to, lv.state) for lv in self._port().own_leaves(TUE, THU)]
        self.assertEqual(found, [(MON, TUE, "validate")])

    def test_officer_is_not_told_about_other_peoples_leaves_as_own(self):
        self.env["hr.employee"].create({"name": "HR", "user_id": self.user_hr.id, "department_id": self.other_dept.id})
        self._leave(self.employee_b, MON)
        port = self._port(self.user_hr)
        self.assertTrue(port.env["hr.leave"].search([("employee_id", "=", self.employee_b.id)]))
        self.assertEqual(port.own_leaves(MON, FRI), [])

    # --- đồng nghiệp ----------------------------------------------------------

    def test_each_colleague_counts_once(self):
        self._leave(self.employee_b, MON)
        self._leave(self.employee_b, WED, state="validate")
        self._leave(self.employee_c, TUE)
        self._leave(self.employee_a, FRI)  # chính người hỏi
        port = self._port()
        self.assertEqual(port.colleagues_off(MON, FRI), 2)
        self.assertEqual(port.colleagues_off(WED, THU), 1)
        self.assertFalse(port.env["hr.leave"].search([("employee_id", "=", self.employee_b.id)]))
        with self.assertRaises(AccessError):  # lý do nghỉ vẫn bị Odoo chặn với nhân viên thường
            port.env["hr.leave.report.calendar"].search([]).mapped("description")

    def test_refused_other_department_and_archived_do_not_count(self):
        self._leave(self.employee_b, MON, state="refuse")
        self.employee_c.department_id = self.other_dept
        self._leave(self.employee_c, MON)
        self.assertEqual(self._port().colleagues_off(MON, FRI), 0)
        self.employee_c.department_id = self.dept
        self.assertEqual(self._port().colleagues_off(MON, FRI), 1)
        self.employee_c.active = False
        self.assertEqual(self._port().colleagues_off(MON, FRI), 0)

    def test_no_department_means_no_colleague(self):
        (self.employee_a + self.employee_b).department_id = False
        self._leave(self.employee_b, MON)
        self.assertEqual(self._port().colleagues_off(MON, FRI), 0)

    def test_day_boundary_follows_the_employee_timezone(self):
        # Ca sáng từ 5 giờ ở Việt Nam bắt đầu lúc 22:00 hôm trước theo UTC.
        self.calendar_vn.attendance_ids.filtered(lambda line: line.day_period == "morning").hour_from = 5
        leave = self._leave(self.employee_b, TUE)
        self.assertEqual(leave.date_from, datetime(2027, 3, 8, 22))
        port = self._port()
        self.assertEqual(port.colleagues_off(MON, MON), 0)
        self.assertEqual(port.colleagues_off(TUE, TUE), 1)
