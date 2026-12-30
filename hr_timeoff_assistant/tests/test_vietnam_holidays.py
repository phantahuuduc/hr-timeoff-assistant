"""Kiểm thử HTA-65: nạp ngày lễ Việt Nam vào lịch công ty (T-FUNC-08; REQ-LEAVE-03, BR-14, DEC-12)."""
from datetime import date, datetime
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import tagged

from ..models import resource_calendar_leaves
from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.tool_registry import ToolError
from ..services.domain.leave_request import validate_request
from .common import AssistantCase, call_tool

VN_TZ = "Asia/Ho_Chi_Minh"


@tagged("post_install", "-at_install", "hta_vn_holidays")
class TestVietnamHolidays(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Leaves = cls.env["resource.calendar.leaves"]
        cls.calendar = cls.env.company.resource_calendar_id
        cls.calendar.tz = VN_TZ
        (cls.employee_a + cls.employee_b).write({"tz": VN_TZ, "resource_calendar_id": cls.calendar.id})
        cls._holidays().unlink()
        cls._forget()

    def setUp(self):
        super().setUp()
        patcher = patch.object(resource_calendar_leaves, "years_to_load", lambda today: [2027])
        patcher.start()
        self.addCleanup(patcher.stop)

    @classmethod
    def _forget(cls):
        """Trở về như công ty chưa từng nạp ngày lễ."""
        cls.env["ir.config_parameter"].search([("key", "=like", "hr_timeoff_assistant.vn_holidays_loaded_%")]).unlink()

    @classmethod
    def _holidays(cls):
        return cls.Leaves.search([("resource_id", "=", False), ("company_id", "=", cls.env.company.id)])

    def _load(self, user=None):
        # Gọi đúng như nút trên danh sách: trình duyệt gửi kèm mã các dòng đang chọn.
        action = call_kw(self.Leaves.with_user(user or self.user_hr), "action_load_vietnam_holidays", [[]], {})
        self.env.invalidate_all()
        return action["params"]["message"]

    def _days(self, start, end):
        port = OdooLeave(self.env(user=self.user_a))
        return port.duration(self.leave_type.id, validate_request(start, end)).number_of_days

    def test_odoo_subtracts_the_holidays(self):
        """Ví dụ kiểm chứng tay ở docs/business: 30/8–06/9/2027 trừ 4 ngày. Tết: chỉ còn 03/02, 11/02 và 12/02."""
        self.assertEqual(self._days("2027-08-30", "2027-09-06"), 6)
        self.assertIn("Đã nạp 11 dòng", self._load())
        self.assertEqual(self._days("2027-08-30", "2027-09-06"), 4)
        self.assertEqual(self._days("2027-02-03", "2027-02-12"), 3)
        self.assertEqual(self._days("2027-05-03", "2027-05-03"), 0)  # nghỉ bù 1/5

    def test_employees_see_the_right_dates(self):
        self._load()
        found = OdooLeave(self.env(user=self.user_a)).public_holidays(date(2027, 2, 1), date(2027, 2, 28))
        self.assertEqual([(h.date_from, h.date_to) for h in found], [
            (date(2027, 2, 4), date(2027, 2, 8)), (date(2027, 2, 9), date(2027, 2, 9)),
            (date(2027, 2, 10), date(2027, 2, 10))])
        for asked, start, end, days in (("2027-02-04", "2027-02-04", "2027-02-10", 7),
                                        ("2027-04-30", "2027-04-30", "2027-05-03", 4)):
            out = call_tool(self.env(user=self.user_a), "get_public_holidays", date_from=asked, date_to=asked)
            [period] = out["consecutive_periods"]
            self.assertEqual((period["date_from"], period["date_to"], period["days"]), (start, end, days))

    def test_running_again_adds_nothing(self):
        self._load()
        before = self._holidays()
        self.assertIn("đã có đủ", self._load())
        self.assertEqual(self._holidays(), before)

    def test_holiday_entered_by_hand_is_kept(self):
        manual = self.Leaves.create({
            "name": "Quốc khánh nhập tay", "company_id": self.env.company.id,
            "date_from": "2027-09-01 17:00:00", "date_to": "2027-09-02 16:59:59"})  # đúng ngày 02/9 giờ Việt Nam
        self._load()
        september = self._holidays().filtered(lambda h: h.date_from.month == 9)
        self.assertIn(manual, september)
        self.assertEqual(len(september), 2)
        self.assertEqual(self._days("2027-09-01", "2027-09-03"), 1)

    def test_existing_leave_gets_its_day_back(self):
        """Đơn đã có từ trước khi nạp: Odoo giữ đơn và trả lại ngày phép."""
        old = {"leave_fast_create": True}  # đơn cũ, tạo khi chưa có phần chặn
        self.env = self.env(context={**self.env.context, **old})
        leave = self._new_leave(self.employee_a, "2027-07-27")
        self.assertEqual((leave.number_of_days, leave.state), (1, "confirm"))
        longer = self._new_leave(self.employee_b, "2027-11-24")
        longer.request_date_to = "2027-11-25"
        self._load()
        self.assertEqual((longer.number_of_days, longer.state), (1, "confirm"))
        self.assertEqual((leave.number_of_days, leave.state), (0, "confirm"))

    def test_wrong_time_zone_is_explained(self):
        self.calendar.tz = "UTC"
        with self.assertRaises(UserError) as caught:
            self._load()
        self.assertIn(VN_TZ, str(caught.exception))
        self.assertFalse(self._holidays())
        self.calendar.tz = "Asia/Saigon"  # tên cũ của cùng múi giờ, Odoo vẫn cho chọn
        self.assertIn("Đã nạp", self._load())

    def test_plain_employee_cannot_load(self):
        with self.assertRaises(AccessError):
            self._load(self.user_a)

    def test_button_is_for_time_off_officers(self):
        view = self.env.ref("hr_holidays.resource_calendar_leaves_tree_inherit")
        for user, shown in ((self.user_hr, True), (self.user_a, False)):
            arch = self.Leaves.with_user(user).get_view(view.id, "list")["arch"]
            self.assertEqual("action_load_vietnam_holidays" in arch, shown, user.login)

    # --- tự nạp ---------------------------------------------------------------

    def test_holidays_load_without_anyone_pressing_the_button(self):
        self.Leaves._auto_load_vietnam_holidays()
        self.assertEqual(self._days("2027-01-01", "2027-01-01"), 0)
        self.assertEqual(self._days("2026-12-31", "2027-01-04"), 2)
        before = self._holidays()
        self.Leaves._auto_load_vietnam_holidays()
        self.assertEqual(self._holidays(), before)

    def test_day_removed_by_hr_is_not_added_again(self):
        """Công ty bỏ ngày nghỉ bù thì hôm sau hệ thống không tự thêm lại; bấm nút thì có."""
        self.Leaves._auto_load_vietnam_holidays()
        self._holidays().filtered(lambda h: h.name.startswith("Nghỉ bù") and h.date_from.month == 5).unlink()
        self.Leaves._auto_load_vietnam_holidays()
        self.assertEqual(self._days("2027-05-03", "2027-05-03"), 1)
        self.assertEqual(self._new_leave(self.employee_a, "2027-05-03").number_of_days, 1)
        self._load()
        self.assertEqual(self._days("2027-05-03", "2027-05-03"), 0)

    def test_new_announcement_completes_the_year(self):
        with patch.object(resource_calendar_leaves, "is_announced", lambda year: False):
            self.Leaves._auto_load_vietnam_holidays()
        before = self._holidays()
        before[0].unlink()
        self.Leaves._auto_load_vietnam_holidays()
        self.assertEqual(len(self._holidays()), len(before))

    def test_auto_load_skips_other_countries_and_wrong_time_zones(self):
        self.calendar.tz = "UTC"
        with self.assertLogs(resource_calendar_leaves._logger, "WARNING"):
            self.Leaves._auto_load_vietnam_holidays()
        self.assertFalse(self._holidays())
        self.calendar.tz = VN_TZ
        self.env.company.country_id = self.env.ref("base.fr")
        with self.assertLogs(resource_calendar_leaves._logger, "WARNING"):
            self.Leaves._auto_load_vietnam_holidays()
        self.assertFalse(self._holidays())
        self.assertEqual(self._new_leave(self.employee_a, "2027-04-30").number_of_days, 1)

    def test_settings_say_why_the_holidays_are_missing(self):
        """Dữ liệu mẫu của Odoo khai United States: quản trị phải thấy lý do, không chỉ nằm trong log."""
        def problem():
            self.env.invalidate_all()
            return self.env["res.config.settings"].create({}).hta_holiday_problem

        self.assertFalse(problem())
        self.env.company.country_id = self.env.ref("base.us")
        self.assertIn("United States", problem())
        self.assertNotIn("múi giờ", problem())
        self.calendar.tz = "UTC"
        self.assertIn(VN_TZ, problem())
        self.calendar.tz = VN_TZ
        self.env.company.country_id = self.env.ref("base.vn")
        self.assertFalse(problem())
        self.Leaves._auto_load_vietnam_holidays()
        self.assertTrue(self._holidays())

    def test_daily_job_is_installed(self):
        cron = self.env.ref("hr_timeoff_assistant.cron_vietnam_holidays")
        self.assertTrue(cron.active)
        self.assertEqual((cron.interval_number, cron.interval_type), (1, "days"))
        cron.ir_actions_server_id.run()
        self.assertTrue(self._holidays())

    # --- chặn đơn -------------------------------------------------------------

    def _refused(self, day, last=None, user=None):
        with self.assertRaises(ValidationError) as caught, self.env.cr.savepoint():
            self.env["hr.leave"].with_user(user or self.user_a).create({
                "employee_id": self.employee_a.id, "holiday_status_id": self.leave_type.id,
                "request_date_from": day, "request_date_to": last or day})
        return str(caught.exception)

    def test_no_leave_on_a_holiday(self):
        """Lỗi mentor gặp: đơn 01/01/2027 vẫn tạo được và trừ phép năm."""
        self._load()
        for day, name in (("2027-01-01", "Tết Dương lịch"), ("2027-02-05", "Tết Âm lịch"), ("2027-04-30", "30"),
                          ("2027-05-03", "Nghỉ bù"), ("2027-09-02", "Quốc khánh")):
            with self.subTest(day):
                message = self._refused(day)
                self.assertIn(name, message)
                self.assertIn("không bị trừ phép", message)
        self.assertIn("nghỉ hằng tuần", self._refused("2027-01-09", "2027-01-10"))
        self.assertIn("không bị trừ phép", self._refused("2027-01-01", user=self.user_hr))  # nhân sự tạo hộ cũng vậy

    def test_holidays_inside_a_longer_leave_cost_nothing(self):
        self._load()
        leave = self._new_leave(self.employee_a, "2026-12-31")
        leave.request_date_to = "2027-01-04"
        self.assertEqual(leave.number_of_days, 2)

    def test_leave_is_refused_while_the_holiday_is_missing(self):
        message = self._refused("2027-01-01")
        self.assertIn("01/01/2027", message)
        self.assertIn("Nạp ngày lễ Việt Nam", message)
        self.assertIn("01/01/2027", self._refused("2026-12-31", "2027-01-04"))
        self.assertEqual(self._new_leave(self.employee_a, "2027-01-04").number_of_days, 1)

    def test_holiday_for_another_calendar_does_not_count(self):
        other = self.calendar.copy({"name": "HTA lịch khác"})
        self.Leaves.create({"name": "Tết Dương lịch", "company_id": self.env.company.id, "calendar_id": other.id,
                            "date_from": datetime(2026, 12, 31, 17), "date_to": datetime(2027, 1, 1, 16, 59, 59)})
        self.assertIn("01/01/2027", self._refused("2027-01-01"))

    def test_type_that_counts_holidays_is_left_alone(self):
        """Nghỉ thai sản tính cả ngày lễ theo luật: ngày lễ nằm trong kỳ nghỉ vẫn được tính."""
        self.leave_type.include_public_holidays_in_duration = True
        self.assertEqual(self._new_leave(self.employee_a, "2027-01-01").number_of_days, 1)

    def test_assistant_gives_the_same_answer(self):
        env = self.env(user=self.user_a)
        new_year = {"date_from": "2027-01-01", "date_to": "2027-01-01"}
        for name, more in (("prepare_leave_request", {"leave_type_name": self.leave_type.name}),
                           ("check_leave_conflict", {}), ("get_public_holidays", {})):
            with self.subTest(name), self.assertRaises(ToolError) as caught:
                call_tool(env, name, **new_year, **more)
            self.assertEqual(caught.exception.code, "HOLIDAYS_NOT_LOADED")
        self._load()
        with self.assertRaises(ToolError) as caught:
            call_tool(env, "prepare_leave_request", leave_type_name=self.leave_type.name, **new_year)
        self.assertEqual(caught.exception.code, "NO_WORKING_DAY")
        self.assertIn("Tết Dương lịch", caught.exception.message)
        self.assertFalse(self.env["hr.timeoff.assistant.draft"].search([("user_id", "=", self.user_a.id)]))
