"""Kiểm thử HTA-63: get_leave_types và get_public_holidays (T-FUNC-14; REQ-FUNC-02, REQ-FUNC-08).

Gọi qua sổ công cụ thật của module (``services.application.tools.registry``) với ``ToolContext`` dựng từ
``env`` của nhân viên thường (``bootstrap.tool_context``), qua cổng ``OdooLeave`` thật,
đúng đường mô hình sẽ gọi: kiểm tra tham số, quyền, savepoint. Không ``sudo()`` ở đâu trong công cụ,
nên mọi ca ở đây cũng là kiểm tra quyền đọc của nhân viên thường.
"""
from datetime import date, datetime

from odoo.tests import new_test_user, tagged

from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

VN_TZ = "Asia/Ho_Chi_Minh"


@tagged("post_install", "-at_install", "hta_info_tools")
class TestInfoTools(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        LeaveType = cls.env["hr.leave.type"]
        # Cần cấp phép, đã cấp cho A. no_validation: Odoo tự duyệt phân bổ lúc tạo.
        cls.type_allocated = LeaveType.create({
            "name": "HTA phép có phân bổ", "requires_allocation": True,
            "allocation_validation_type": "no_validation", "request_unit": "half_day"})
        cls.env["hr.leave.allocation"].create({
            "name": "HTA phân bổ cho A", "employee_id": cls.employee_a.id,
            "holiday_status_id": cls.type_allocated.id, "number_of_days": 5,
            "date_from": date(date.today().year, 1, 1)})
        cls.type_not_allocated = LeaveType.create({
            "name": "HTA phép chưa cấp", "requires_allocation": True, "request_unit": "day"})
        cls.type_archived = LeaveType.create({
            "name": "HTA phép đã lưu trữ", "requires_allocation": False, "request_unit": "hour"})
        cls.type_archived.active = False
        other_company = cls.env["res.company"].create({"name": "HTA công ty khác"})
        cls.type_other_company = LeaveType.create({
            "name": "HTA phép công ty khác", "requires_allocation": False, "company_id": other_company.id})

        # Lịch làm việc giờ Việt Nam cho A để kiểm tra quy đổi ngày theo múi giờ.
        cls.calendar_vn = cls.env.company.resource_calendar_id.copy({"name": "HTA lịch VN", "tz": VN_TZ})
        cls.employee_a.resource_calendar_id = cls.calendar_vn
        CalendarLeave = cls.env["resource.calendar.leaves"]
        # 01/01/2027 cả ngày theo giờ Việt Nam = 31/12/2026 17:00 đến 01/01/2027 16:59:59 theo UTC.
        cls.new_year = CalendarLeave.create({
            "name": "Tết Dương lịch", "date_from": datetime(2026, 12, 31, 17, 0, 0),
            "date_to": datetime(2027, 1, 1, 16, 59, 59), "calendar_id": False})
        cls.vn_only = CalendarLeave.create({
            "name": "HTA nghỉ riêng lịch VN", "date_from": datetime(2027, 1, 4, 1, 0, 0),
            "date_to": datetime(2027, 1, 4, 10, 0, 0), "calendar_id": cls.calendar_vn.id})
        other_calendar = cls.env.company.resource_calendar_id.copy({"name": "HTA lịch khác"})
        cls.other_calendar_only = CalendarLeave.create({
            "name": "HTA nghỉ của lịch khác", "date_from": datetime(2027, 1, 5, 1, 0, 0),
            "date_to": datetime(2027, 1, 5, 10, 0, 0), "calendar_id": other_calendar.id})

    def _as(self, user):
        return self.env(user=user)

    def _call(self, user, name, **arguments):
        return registry.dispatch(tool_context(self._as(user)), name, arguments)

    # --- đăng ký ----------------------------------------------------------------

    def test_both_tools_are_offered_to_a_plain_employee(self):
        names = [d["name"] for d in registry.declarations(tool_context(self._as(self.user_a)))]
        self.assertIn("get_leave_types", names)
        self.assertIn("get_public_holidays", names)
        # Tra ngày lễ không hỏi lại người dùng về khoảng ngày (góp ý của Đô ở PR #38).
        self.assertFalse(registry.get("get_public_holidays").exact_dates)

    # --- get_leave_types -------------------------------------------------------

    def test_leave_types_follow_odoo_form_filter(self):
        rows = {row["name"]: row for row in self._call(self.user_a, "get_leave_types")["leave_types"]}
        self.assertIn(self.leave_type.name, rows)          # không cần cấp phép
        self.assertIn(self.type_allocated.name, rows)      # cần cấp phép, A đã được cấp
        self.assertNotIn(self.type_not_allocated.name, rows)
        self.assertNotIn(self.type_archived.name, rows)
        self.assertNotIn(self.type_other_company.name, rows)
        self.assertEqual(rows[self.type_allocated.name], {
            "name": self.type_allocated.name, "unit": "nửa ngày", "requires_allocation": True})
        self.assertEqual(rows[self.leave_type.name]["unit"], "ngày")

    def test_allocation_of_next_year_is_usable_this_year(self):
        # HTA-72: cuối tháng 12 xin nghỉ cho tháng 1, phép năm sau đã cấp. Tìm loại phép không kèm ngày thì Odoo chỉ
        # xét năm hiện tại nên báo chưa được cấp.
        year = date.today().year + 1
        self.env["hr.leave.allocation"].create({
            "name": "HTA năm sau", "employee_id": self.employee_a.id, "holiday_status_id": self.type_not_allocated.id,
            "number_of_days": 12, "date_from": date(year, 1, 1), "date_to": date(year, 12, 31)}).action_approve()
        leave, name = tool_context(self._as(self.user_a)).leave, self.type_not_allocated.name

        def names(types):
            return [leave_type.name for leave_type in types]

        this_year, next_year = date.today(), date(year, 3, 8)
        self.assertIn(name, names(leave.leave_types()))
        self.assertIn(name, names(leave.leave_types(next_year, next_year)))
        self.assertNotIn(name, names(leave.ungranted_types(next_year, next_year)))
        self.assertNotIn(name, names(leave.leave_types(this_year, this_year)))
        self.assertIn(name, names(leave.ungranted_types(this_year, this_year)))
        self.assertNotIn(self.type_other_company.name, names(leave.ungranted_types(this_year, this_year)))

    def test_allocation_of_someone_else_does_not_count(self):
        names = [row["name"] for row in self._call(self.user_b, "get_leave_types")["leave_types"]]
        self.assertNotIn(self.type_allocated.name, names)
        self.assertIn(self.leave_type.name, names)

    def test_user_without_employee(self):
        lonely = new_test_user(self.env, login="hta_khong_ho_so", groups="base.group_user")
        for name, args in (("get_leave_types", {}), ("get_public_holidays", {"date_from": "2027-01-01",
                                                                              "date_to": "2027-01-02"})):
            with self.subTest(tool=name), self.assertRaises(ToolError) as ctx:
                self._call(lonely, name, **args)
            self.assertEqual(ctx.exception.code, "NO_EMPLOYEE")

    # --- get_public_holidays ---------------------------------------------------

    def test_holiday_is_reported_in_local_dates(self):
        out = self._call(self.user_a, "get_public_holidays", date_from="2027-01-01", date_to="2027-01-01")
        self.assertEqual(out["holidays"], [{"name": "Tết Dương lịch", "date_from": "2027-01-01",
                                            "date_to": "2027-01-01"}])

    def test_only_global_and_own_calendar_holidays(self):
        out = self._call(self.user_a, "get_public_holidays", date_from="2027-01-01", date_to="2027-01-10")
        self.assertEqual([h["name"] for h in out["holidays"]], ["Tết Dương lịch", "HTA nghỉ riêng lịch VN"])

    def test_range_without_holiday(self):
        out = self._call(self.user_a, "get_public_holidays", date_from="2027-01-02", date_to="2027-01-03")
        self.assertEqual(out["holidays"], [])

    def test_invalid_ranges_are_business_errors(self):
        for args, code in ((("2027-01-10", "2027-01-01"), "DATE_RANGE_INVERTED"),
                           (("2027-01-01", "2028-06-01"), "RANGE_TOO_LONG")):
            with self.subTest(code=code), self.assertRaises(ToolError) as ctx:
                self._call(self.user_a, "get_public_holidays", date_from=args[0], date_to=args[1])
            self.assertEqual(ctx.exception.code, code)
            self.assertTrue(ctx.exception.message)
            self.assertNotIn("resource.calendar", ctx.exception.message)

    def test_dates_must_be_real_dates(self):
        with self.assertRaises(ToolError) as ctx:
            self._call(self.user_a, "get_public_holidays", date_from="2027-02-30", date_to="2027-03-01")
        self.assertEqual(ctx.exception.code, "INVALID_ARGUMENTS")
