"""Nhân sự đổi cấu hình thì câu hỏi ngay sau đó đã theo cấu hình mới, không cần khởi động lại hay nạp lại gì (DEC-22).

Truy vết: REQ-LEAVE-03, REQ-FUNC-01, REQ-FUNC-03, REQ-FUNC-08, BR-07, BR-14 → SDS 5.4.2 → T-FUNC-02, T-FUNC-08,
T-FUNC-14.
"""
from datetime import datetime, time, timedelta

import pytz
from odoo.exceptions import UserError
from odoo.tests import tagged

from ..models.resource_calendar_leaves import PARAM_BUILTIN
from ..services.application.tool_registry import ToolError
from .common import HtaCommon, call_tool, future_monday


@tagged("post_install", "-at_install", "hta_configuration")
class TestNewestConfiguration(HtaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday(14)
        cls.span = {"date_from": str(cls.monday), "date_to": str(cls.monday + timedelta(days=1))}
        cls.Mandatory = cls.env["hr.leave.mandatory.day"]

    def ask(self, tool, user=None, **arguments):
        self.env.flush_all()
        return call_tool(self.env(user=user or self.u_a), tool, **arguments)

    def refused(self, tool, user=None, **arguments):
        with self.assertRaises(ToolError) as caught:
            self.ask(tool, user, **arguments)
        return caught.exception.code, caught.exception.message

    def mandatory(self, **values):
        return self.Mandatory.create({
            "name": "Kiểm kê cuối quý", "start_date": self.monday, "end_date": self.monday,
            "company_id": self.env.company.id, **values})

    def holiday(self, day, name="Ngày lễ mới theo luật"):
        tz = pytz.timezone(self.emp_a.tz)
        start, end = (tz.localize(datetime.combine(day, at)).astimezone(pytz.utc).replace(tzinfo=None)
                      for at in (time.min, time(23, 59, 59)))
        return self.env["resource.calendar.leaves"].create({
            "name": name, "company_id": self.env.company.id, "date_from": start, "date_to": end})

    # --- ngày bắt buộc đi làm ---------------------------------------------------

    def test_mandatory_day_is_told_before_the_card(self):
        self.assertIn("draft_id", self.ask("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span))
        day = self.mandatory()
        code, message = self.refused("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span)
        self.assertEqual(code, "MANDATORY_DAY")
        self.assertIn(f"Kiểm kê cuối quý {self.monday:%d/%m/%Y}", message)
        found = self.ask("check_leave_conflict", **self.span)
        self.assertIn("mandatory_day", [row["type"] for row in found["conflicts"]])
        self.assertTrue(any("yêu cầu đi làm" in text for text in found["warnings"]))
        self.assertEqual([row["name"] for row in self.ask("get_public_holidays", **self.span)["mandatory_days"]],
                         ["Kiểm kê cuối quý"])
        day.unlink()
        self.assertIn("draft_id", self.ask("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span))

    def test_mandatory_day_of_another_group_is_ignored(self):
        """Công cụ và Odoo phải cùng kết luận: chỗ này cho qua thì đơn gửi được."""
        other = self.env["hr.department"].create({"name": "Kho (test)"})
        # Chưa khai chức danh thì Odoo tính cả ngày bắt buộc dành riêng cho một chức danh.
        self.emp_a.job_id = self.env["hr.job"].create({"name": "Kế toán viên (test)"})
        self.mandatory(department_ids=[(6, 0, other.ids)])
        self.mandatory(job_ids=[(6, 0, self.env["hr.job"].create({"name": "Thủ kho (test)"}).ids)],
                       name="Kiểm kho")
        found = self.ask("check_leave_conflict", **self.span)
        self.assertNotIn("mandatory_day", [row["type"] for row in found["conflicts"]])
        self.assertIn("draft_id", self.ask("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span))
        self.assertTrue(self.new_leave(self.emp_a, self.lt_alloc, self.monday, self.monday))

    def test_mandatory_day_of_the_right_department(self):
        self.mandatory(department_ids=[(6, 0, self.dept.ids)])
        self.assertEqual(self.refused("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span)[0],
                         "MANDATORY_DAY")

    def test_hr_is_not_stopped_because_odoo_does_not_stop_them(self):
        self.mandatory()
        self.assertIn("draft_id", self.ask("prepare_leave_request", self.u_hr, leave_type_name=self.lt_free.name,
                                           **self.span))

    # --- ngày lễ, loại nghỉ, phép được cấp ---------------------------------------

    def test_new_holiday_counts_at_once(self):
        self.assertEqual(self.ask("check_leave_conflict", **self.span)["working_days"], 2)
        added = self.holiday(self.monday)
        self.assertEqual(self.ask("check_leave_conflict", **self.span)["working_days"], 1)
        self.assertIn("Ngày lễ mới theo luật",
                      [row["name"] for row in self.ask("get_public_holidays", **self.span)["holidays"]])
        card = self.ask("prepare_leave_request", leave_type_name=self.lt_alloc.name, **self.span)["pending_action"]
        self.assertEqual(card["summary"]["number_of_days"], 1)
        added.unlink()
        self.assertEqual(self.ask("check_leave_conflict", **self.span)["working_days"], 2)

    def test_leave_type_changes_count_at_once(self):
        soon = {"date_from": str(self.monday), "date_to": str(self.monday)}
        self.lt_alloc.write({"name": "Phép thường niên (test)", "min_notice_days": 400})
        card = self.ask("prepare_leave_request", leave_type_name="Phép thường niên (test)", **soon)["pending_action"]
        self.assertIn("LATE_NOTICE", [warning["code"] for warning in card["warnings"]])
        self.lt_alloc.min_notice_days = 0
        card = self.ask("prepare_leave_request", leave_type_name="Phép thường niên (test)", **soon)["pending_action"]
        self.assertNotIn("LATE_NOTICE", [warning["code"] for warning in card["warnings"]])
        self.lt_alloc.active = False
        self.assertNotIn("Phép thường niên (test)", str(self.ask("get_leave_types")))

    def test_more_days_granted_count_at_once(self):
        def left():
            return next(row for row in self.ask("check_leave_conflict", **self.span)["balances"]
                        if row["name"] == self.lt_alloc.name)["remaining_before"]

        self.assertEqual(left(), 5)
        self.env["hr.leave.allocation"].create({
            "name": "Thêm phép theo luật mới", "holiday_status_id": self.lt_alloc.id, "employee_id": self.emp_a.id,
            "number_of_days": 3, "allocation_type": "regular"}).action_approve()
        self.assertEqual(left(), 8)

    def test_accrual_plan_change_counts_at_once(self):
        """Ngày nghỉ → Cấu hình → Kế hoạch tích lũy: tăng số ngày của một mốc thì số phép dự tính tăng theo."""
        plan = self.env["hr.leave.accrual.plan"].create({
            "name": "Tích lũy (test)", "level_ids": [(0, 0, {
                "start_count": 0, "start_type": "day", "added_value": 1, "added_value_type": "day",
                "frequency": "monthly", "cap_accrued_time": False, "action_with_unused_accruals": "all"})]})
        self.env["hr.leave.allocation"].create({
            "name": "Tích lũy", "holiday_status_id": self.lt_alloc.id, "employee_id": self.emp_a.id,
            "number_of_days": 0, "allocation_type": "accrual", "accrual_plan_id": plan.id,
            "date_from": self.monday - timedelta(days=200)}).action_approve()

        def left():
            return next(row for row in self.ask("check_leave_conflict", **self.span)["balances"]
                        if row["name"] == self.lt_alloc.name)["remaining_before"]

        before = left()
        plan.level_ids.added_value = 2
        self.assertGreater(left(), before)

    # --- luật đổi ngày lễ ---------------------------------------------------------

    def test_hr_calendar_wins_when_the_law_changes(self):
        """Luật bỏ một ngày lễ: tắt bảng có sẵn rồi xóa ngày đó, trợ lý và Odoo coi là ngày làm việc bình thường."""
        Leaves = self.env["resource.calendar.leaves"]
        self.env.company.country_id = self.env.ref("base.vn")
        year = self.monday.year + 1
        day = next(d for d in (self.monday.replace(year=year, month=5, day=1), self.monday.replace(
            year=year, month=4, day=30)) if d.weekday() < 5)
        Leaves.search([("resource_id", "=", False), ("date_from", "<=", datetime.combine(day, time.max)),
                       ("date_to", ">=", datetime.combine(day, time.min))]).unlink()
        span = {"date_from": str(day), "date_to": str(day)}
        code, message = self.refused("check_leave_conflict", **span)
        self.assertEqual(code, "HOLIDAYS_NOT_LOADED")
        self.assertIn("Dùng bảng ngày lễ Việt Nam có sẵn", message)

        settings = self.env["res.config.settings"].create({"hta_builtin_holidays": False})
        settings.set_values()
        self.assertFalse(self.env["res.config.settings"].create({}).hta_builtin_holidays)  # mở lại vẫn tắt
        self.assertEqual(self.ask("check_leave_conflict", **span)["working_days"], 1)
        count = Leaves.search_count([])
        Leaves._auto_load_vietnam_holidays()
        self.assertEqual(Leaves.search_count([]), count)  # không tự thêm lại ngày theo luật cũ
        with self.assertRaises(UserError):
            Leaves.action_load_vietnam_holidays()
        self.assertEqual(Leaves._vietnam_holiday_problem(self.env.company), "")

        self.env["ir.config_parameter"].set_param(PARAM_BUILTIN, "True")
        self.assertEqual(self.refused("check_leave_conflict", **span)[0], "HOLIDAYS_NOT_LOADED")
