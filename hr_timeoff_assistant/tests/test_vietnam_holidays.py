"""Kiểm thử HTA-65: nạp ngày lễ Việt Nam vào lịch công ty (T-FUNC-08; REQ-LEAVE-03, BR-14, DEC-12)."""
from datetime import date
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.service.model import call_kw
from odoo.tests import tagged

from ..models import resource_calendar_leaves
from ..services.adapters.odoo_leave import OdooLeave
from ..services.domain.leave_request import validate_request
from .common import AssistantCase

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

    def setUp(self):
        super().setUp()
        patcher = patch.object(resource_calendar_leaves, "announced_years", lambda today: [2027])
        patcher.start()
        self.addCleanup(patcher.stop)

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
        leave = self._new_leave(self.employee_a, "2027-07-27")
        self.assertEqual((leave.number_of_days, leave.state), (1, "confirm"))
        longer = self._new_leave(self.employee_b, "2027-11-24")
        longer.request_date_to = "2027-11-25"
        self._load()
        self.assertEqual((longer.number_of_days, longer.state), (1, "confirm"))
        self.assertEqual((leave.number_of_days, leave.state), (0, "confirm"))  # Odoo giữ đơn, không trừ phép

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
