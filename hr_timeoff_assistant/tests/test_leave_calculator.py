"""HTA-54: ``OdooLeave.duration`` hỏi Odoo trên bản ghi ảo (T-LEAVE-02, REQ-LEAVE-03, POC-16).

Mọi ca chạy bằng quyền của chính nhân viên (``with_user``), không ``sudo()``, đúng như lớp
công cụ sẽ gọi. Ngày chọn trong tháng 3/2027: 01/03 là thứ Hai, 05/03 là thứ Sáu.
Lịch làm việc là lịch mặc định của công ty, ``resource.resource_calendar_std``
(thứ Hai–thứ Sáu, 8–12 giờ và 13–17 giờ).
"""
from datetime import date

from odoo.tests import TransactionCase, new_test_user, tagged

from ..services.adapters.odoo_leave import OdooLeave
from ..services.domain.leave_request import LeaveCalculatorError, validate_request


def compute_leave_duration(env, leave_type_id, *dates, **periods):
    return OdooLeave(env).duration(leave_type_id, validate_request(*dates, **periods))


@tagged("post_install", "-at_install", "hta_leave_calc")
class TestLeaveCalculator(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login="hta_calc_user", groups="base.group_user")
        # Múi giờ cố định để ngày lễ tạo bằng giờ UTC bên dưới rơi đúng vào ngày địa phương.
        cls.employee = cls.env["hr.employee"].create({
            "name": "Nhân viên tính ngày", "user_id": cls.user.id, "tz": "UTC"})
        LeaveType = cls.env["hr.leave.type"]
        cls.type_day = LeaveType.create({
            "name": "HTA tính theo ngày", "requires_allocation": False, "request_unit": "day"})
        cls.type_half = LeaveType.create({
            "name": "HTA tính theo nửa ngày", "requires_allocation": False, "request_unit": "half_day"})

    def _days(self, leave_type, date_from, date_to, from_period="am", to_period="pm", user=None):
        env = self.env(user=user or self.user)
        return compute_leave_duration(env, leave_type.id, date_from, date_to, from_period, to_period)

    # --- T-LEAVE-02: ba ca bắt buộc ----------------------------------------------

    def test_weekdays_only(self):
        result = self._days(self.type_day, "2027-03-01", "2027-03-03")  # thứ Hai → thứ Tư
        self.assertEqual(result.number_of_days, 3.0)
        self.assertEqual(result.number_of_hours, 24.0)
        self.assertEqual(result.request_unit, "day")
        self.assertFalse(result.half_day_applied)

    def test_spanning_weekend(self):
        # Đúng ca POC-16: thứ Sáu 08/01 → thứ Hai 11/01/2027 ra 2 ngày.
        self.assertEqual(self._days(self.type_day, "2027-01-08", "2027-01-11").number_of_days, 2.0)

    def test_public_holiday_is_not_counted(self):
        # Ngày lễ toàn công ty (resource_id rỗng) rơi vào thứ Tư 03/03.
        self.env["resource.calendar.leaves"].create({
            "name": "Ngày lễ thử nghiệm HTA",
            "date_from": "2027-03-03 00:00:00",
            "date_to": "2027-03-03 23:59:59",
            "resource_id": False,
            "calendar_id": False,
            "company_id": self.employee.company_id.id,
        })
        result = self._days(self.type_day, "2027-03-01", "2027-03-05")  # thứ Hai → thứ Sáu
        self.assertEqual(result.number_of_days, 4.0)

    def test_does_not_create_leave(self):
        Leave = self.env["hr.leave"].sudo()
        before = Leave.search_count([])
        self._days(self.type_day, "2027-03-01", "2027-03-05")
        self._days(self.type_half, "2027-03-01", "2027-03-01", "am", "am")
        self.assertEqual(Leave.search_count([]), before)

    # --- nửa ngày, theo cách Odoo 19 làm ----------------------------------------

    def test_half_day_morning(self):
        result = self._days(self.type_half, "2027-03-01", "2027-03-01", "am", "am")
        self.assertEqual(result.number_of_days, 0.5)
        self.assertEqual(result.request_unit, "half_day")
        self.assertTrue(result.half_day_applied)

    def test_half_day_afternoon(self):
        self.assertEqual(self._days(self.type_half, "2027-03-01", "2027-03-01", "pm", "pm").number_of_days, 0.5)

    def test_half_day_across_several_days(self):
        # Chiều thứ Hai → hết chiều thứ Tư: 0,5 + 1 + 1.
        self.assertEqual(self._days(self.type_half, "2027-03-01", "2027-03-03", "pm", "pm").number_of_days, 2.5)

    def test_periods_ignored_for_day_based_type(self):
        # Loại phép tính theo ngày thì Odoo bỏ qua buổi. Thẻ xác nhận dựa vào cờ này để
        # báo người dùng, thay vì lặng lẽ tính cả ngày khi họ nói "nghỉ buổi chiều".
        result = self._days(self.type_day, "2027-03-01", "2027-03-01", "pm", "pm")
        self.assertEqual(result.number_of_days, 1.0)
        self.assertFalse(result.half_day_applied)

    # --- khoảng dài ------------------------------------------------------------

    def test_about_one_month(self):
        # Thứ Hai 01/03 → thứ Sáu 26/03/2027: bốn tuần làm việc.
        self.assertEqual(self._days(self.type_day, "2027-03-01", "2027-03-26").number_of_days, 20.0)

    # --- đầu vào sai bị chặn trước khi chạm ORM ---------------------------------

    def test_invalid_input_raises_before_orm(self):
        with self.assertRaises(LeaveCalculatorError) as ctx:
            self._days(self.type_day, "2027-03-05", "2027-03-01")
        self.assertEqual(ctx.exception.code, "DATE_RANGE_INVERTED")

    def test_user_without_employee(self):
        lonely = new_test_user(self.env, login="hta_calc_no_employee", groups="base.group_user")
        with self.assertRaises(LeaveCalculatorError) as ctx:
            self._days(self.type_day, "2027-03-01", "2027-03-01", user=lonely)
        self.assertEqual(ctx.exception.code, "NO_EMPLOYEE")

    def test_runs_as_plain_employee(self):
        # Người dùng chỉ có base.group_user, không có quyền trên hr.employee: vẫn tính được
        # nhờ Odoo 19 tự chuyển sang hr.employee.public. Nếu ca này đỏ, lớp công cụ sẽ
        # phải sudo() — điều AGENTS.md cấm — nên cần biết sớm.
        self.assertFalse(self.user.has_group("hr.group_hr_user"))
        self.assertEqual(self._days(self.type_day, "2027-03-01", "2027-03-01").number_of_days, 1.0)

    def test_accepts_date_objects(self):
        self.assertEqual(
            self._days(self.type_day, date(2027, 3, 1), date(2027, 3, 1)).number_of_days, 1.0)

    # --- loại phép không dùng được (góp ý của Đô sau khi merge PR #24) -------------

    def assertInvalidType(self, leave_type_id, env=None):
        env = env or self.env(user=self.user)
        with self.assertRaises(LeaveCalculatorError) as ctx:
            compute_leave_duration(env, leave_type_id, "2027-03-01", "2027-03-01")
        self.assertEqual(ctx.exception.code, "INVALID_LEAVE_TYPE")
        # Câu lỗi đi thẳng tới người dùng: không được lộ tên model (AGENTS.md 6.2).
        self.assertNotIn("hr.leave.type", str(ctx.exception))

    def test_missing_leave_type(self):
        # Trước bản sửa, None vẫn ra 1 ngày, không báo lỗi.
        self.assertInvalidType(None)

    def test_unknown_leave_type_id(self):
        # Trước bản sửa, ID không tồn tại ném MissingError kèm tên model.
        unknown = self.env["hr.leave.type"].with_context(active_test=False).search(
            [], order="id desc", limit=1).id + 1000
        self.assertInvalidType(unknown)

    def test_archived_leave_type(self):
        archived = self.env["hr.leave.type"].create({
            "name": "HTA loại đã lưu trữ", "requires_allocation": False, "request_unit": "day"})
        archived.active = False
        self.assertInvalidType(archived.id)

    def test_leave_type_of_company_user_cannot_see(self):
        # Record rule đa công ty ẩn loại phép này với người dùng chỉ thuộc công ty chính.
        other = self.env["res.company"].create({"name": "HTA công ty khác"})
        foreign = self.env["hr.leave.type"].create({
            "name": "HTA loại của công ty khác", "requires_allocation": False,
            "request_unit": "day", "company_id": other.id})
        self.assertInvalidType(foreign.id)

    def test_leave_type_of_other_company_even_when_allowed(self):
        # Người dùng được chọn cả hai công ty nên record rule cho đọc, nhưng nhân viên thuộc
        # công ty chính: Odoo vẫn tính ra số, hàm phải tự chặn.
        other = self.env["res.company"].create({"name": "HTA công ty thứ hai"})
        self.user.company_ids |= other
        foreign = self.env["hr.leave.type"].create({
            "name": "HTA loại của công ty thứ hai", "requires_allocation": False,
            "request_unit": "day", "company_id": other.id})
        companies = [self.employee.company_id.id, other.id]
        env = self.env(user=self.user, context={"allowed_company_ids": companies})
        self.assertTrue(env["hr.leave.type"].search([("id", "=", foreign.id)]))
        self.assertInvalidType(foreign.id, env=env)

    def test_leave_type_of_own_company(self):
        own = self.env["hr.leave.type"].create({
            "name": "HTA loại của công ty mình", "requires_allocation": False,
            "request_unit": "day", "company_id": self.employee.company_id.id})
        self.assertEqual(self._days(own, "2027-03-01", "2027-03-01").number_of_days, 1.0)

    def test_weekend_only_gives_zero(self):
        # Thứ Bảy 06/03 → Chủ nhật 07/03/2027: Odoo trả 0, không báo lỗi. HTA-23 xử lý con số này.
        self.assertEqual(self._days(self.type_day, "2027-03-06", "2027-03-07").number_of_days, 0.0)
