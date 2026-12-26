"""Kiểm thử HTA-74: cảnh báo nhiều người cùng phòng nghỉ một ngày (T-LEAVE-03; REQ-LEAVE-05, BR-08).

Phòng ban mười người, ngưỡng 30%: ba người nghỉ thì chưa vượt, người thứ tư thì vượt.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.tests import Form, new_test_user, tagged

from ..models.res_config_settings import PARAM_TEAM_ABSENCE
from ..services.adapters.odoo_approvals import OdooApprovals
from ..services.domain.team_absence_warning import WARNING_MARKER
from .common import AssistantCase, future_monday

SECRET = "Lý do riêng tư không được lộ"


@tagged("post_install", "-at_install", "hta_team_warning")
class TestTeamAbsenceWarning(AssistantCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday()
        cls.dept = cls.env["hr.department"].create({"name": "HTA Phòng mười người"})
        cls.manager = new_test_user(cls.env, login="hta_mgr_crowd", groups="base.group_user",
                                    notification_type="inbox")
        cls.employee_a.write({"department_id": cls.dept.id, "leave_manager_id": cls.manager.id})
        cls.colleagues = cls.env["hr.employee"].create([
            {"name": f"Đồng nghiệp HTA {n}", "department_id": cls.dept.id} for n in range(9)])
        # Đơn phải qua quản lý, để có trạng thái chờ duyệt thật.
        cls.leave_type.leave_validation_type = "manager"

    def _off(self, employees, first=None, last=None, **values):
        first = first or self.monday
        return self.env["hr.leave"].create([{
            "name": SECRET,
            "employee_id": employee.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": first,
            "request_date_to": last or first,
            **values,
        } for employee in employees])

    def _ask(self, first=None, last=None, user=None, leave_type=None):
        """A tự gửi đơn bằng quyền nhân viên thường, đọc lại từ cơ sở dữ liệu."""
        first = first or self.monday
        leave = self.env["hr.leave"].with_user(user or self.user_a).create({
            "name": "A xin nghỉ",
            "employee_id": self.employee_a.id,
            "holiday_status_id": (leave_type or self.leave_type).id,
            "request_date_from": first,
            "request_date_to": last or first,
        })
        self.env.invalidate_all()
        return leave

    def _notes(self, leave):
        return leave.sudo().message_ids.filtered(lambda m: WARNING_MARKER in (m.body or ""))

    def _day(self, offset=0):
        return f"{self.monday + timedelta(days=offset):%d/%m/%Y}"

    # --- ngưỡng ---------------------------------------------------------------

    def test_at_the_threshold_nothing_happens(self):
        self._off(self.colleagues[:2])
        leave = self._ask()
        self.assertFalse(leave.team_absence_warning)
        self.assertFalse(self._notes(leave))

    def test_over_the_threshold_labels_the_leave_and_tells_the_manager(self):
        self._off(self.colleagues[:3])
        leave = self._ask()
        self.assertEqual(leave.state, "confirm", "chỉ cảnh báo, không chặn tạo đơn")
        self.assertIn(f"{self._day()} có 4/10 người (40%)", leave.team_absence_warning)
        note = self._notes(leave)
        self.assertEqual(len(note), 1)
        self.assertEqual(note.notified_partner_ids, self.manager.partner_id)
        self.assertEqual(note.notification_ids.mapped("notification_type"), ["inbox"],
                         "quản lý chọn nhận thông báo trong Odoo thì thấy ở hộp thư đến")
        self.assertEqual(note.author_id, self.user_a.partner_id)
        self.assertEqual(note.subtype_id, self.env.ref("mail.mt_note"))
        for text in (leave.team_absence_warning, note.body):
            self.assertNotIn(SECRET, text)
            self.assertNotIn("Đồng nghiệp HTA", text)
            self.assertNotIn(self.leave_type.name, text)

    def test_threshold_comes_from_settings(self):
        params = self.env["ir.config_parameter"].sudo()
        self._off(self.colleagues[:3])
        params.set_param(PARAM_TEAM_ABSENCE, "40")
        leave = self._ask()
        self.assertFalse(leave.team_absence_warning)
        self.assertFalse(self._notes(leave))
        for odd in ("abc", "0", "-5", "500"):
            params.set_param(PARAM_TEAM_ABSENCE, odd)
            self.env.invalidate_all()
            self.assertIn("Ngưỡng cảnh báo: 30%", leave.team_absence_warning)

    def test_settings_page_saves_and_rejects_bad_values(self):
        Settings = self.env["res.config.settings"]
        self.assertEqual(Settings.create({}).hta_team_absence_percent, 30)
        Settings.create({"hta_team_absence_percent": 50}).execute()
        self.assertEqual(Settings.create({}).hta_team_absence_percent, 50)
        for bad in (0, 101):
            with self.assertRaises(ValidationError):
                Settings.create({"hta_team_absence_percent": bad})

    # --- đếm ai, ngày nào -----------------------------------------------------

    def test_only_active_leaves_of_current_colleagues_count(self):
        refused, archived, moved = self._off(self.colleagues[:3])
        refused.action_refuse()
        archived.employee_id.active = False
        moved.employee_id.department_id = self.env["hr.department"].create({"name": "HTA Phòng khác"})
        self._off(self.colleagues[3])
        leave = self._ask()
        # Còn 8 người trong phòng, 2 người nghỉ: 25%.
        self.assertFalse(leave.team_absence_warning)
        self._off(self.colleagues[4])
        self.env.invalidate_all()
        self.assertIn("có 3/8 người (37,5%)", leave.team_absence_warning)

    def test_two_leaves_of_one_colleague_count_once(self):
        half = {"request_unit_half": True}
        self.leave_type.request_unit = "half_day"
        for period in ("am", "pm"):
            self._off(self.colleagues[0], request_date_from_period=period, request_date_to_period=period, **half)
        self._off(self.colleagues[1])
        self.assertFalse(self._ask().team_absence_warning)

    def test_only_crowded_working_days_are_named(self):
        # Ba đồng nghiệp nghỉ thứ Sáu tới thứ Hai tuần sau, A nghỉ thứ Năm tới thứ Ba. Thứ Hai là ngày lễ.
        self.env["resource.calendar.leaves"].create({
            "name": "Ngày lễ HTA",
            "calendar_id": False,
            "company_id": self.env.company.id,
            "date_from": f"{self.monday + timedelta(days=7)} 00:00:00",
            "date_to": f"{self.monday + timedelta(days=7)} 23:59:59",
        })
        self._off(self.colleagues[:3], self.monday + timedelta(days=4), self.monday + timedelta(days=8))
        text = self._ask(self.monday + timedelta(days=3), self.monday + timedelta(days=9)).team_absence_warning
        for offset, crowded in ((3, False), (4, True), (5, False), (6, False), (7, False), (8, True), (9, False)):
            self.assertEqual(self._day(offset) in text, crowded, f"ngày thứ {offset}")

    def test_vietnam_timezone_does_not_shift_the_day(self):
        everyone = self.employee_a | self.colleagues
        everyone.tz = "Asia/Ho_Chi_Minh"
        everyone.resource_calendar_id.tz = "Asia/Ho_Chi_Minh"
        self._off(self.colleagues[:3], self.monday + timedelta(days=1))
        text = self._ask(self.monday, self.monday + timedelta(days=2)).team_absence_warning
        self.assertIn(self._day(1), text)
        self.assertNotIn(self._day(0), text)
        self.assertNotIn(self._day(2), text)

    def test_small_team_and_no_department(self):
        self.employee_b.department_id = self.env["hr.department"].create({"name": "HTA Phòng một người"})
        alone = self._off(self.employee_b)
        self.assertFalse(alone.team_absence_warning)
        self.employee_b.department_id = False
        nobody = self._off(self.employee_b, self.monday + timedelta(days=1))
        self.assertFalse(nobody.team_absence_warning)
        self.assertFalse(self._notes(alone | nobody))

    # --- lúc nào báo, ai thấy -------------------------------------------------

    def test_label_follows_the_data(self):
        off = self._off(self.colleagues[:3])
        leave = self._ask()
        self.assertTrue(leave.team_absence_warning)
        off[0].unlink()
        self.env.invalidate_all()
        self.assertFalse(leave.team_absence_warning)

    def test_manager_is_told_once_through_the_approval_flow(self):
        self.leave_type.leave_validation_type = "both"
        self._off(self.colleagues[:3])
        leave = self._ask()
        leave.with_user(self.manager).action_approve()
        self.assertEqual(leave.state, "validate1")
        leave.with_user(self.user_hr).action_approve()
        self.assertEqual(leave.state, "validate")
        leave.with_user(self.user_hr).action_back_to_approval()
        self.assertEqual(leave.state, "confirm")
        self.assertEqual(len(self._notes(leave)), 1)

    def test_approving_an_older_leave_does_not_warn_late(self):
        first = self._ask()
        self._off(self.colleagues[:3])
        first.with_user(self.manager).action_approve()
        self.assertFalse(self._notes(first), "chỉ đơn mới mới báo quản lý")

    def test_leave_type_without_approval_still_warns(self):
        free = self.env["hr.leave.type"].create({
            "name": "HTA không cần duyệt", "requires_allocation": False, "leave_validation_type": "no_validation"})
        self._off(self.colleagues[:3])
        leave = self._ask(leave_type=free)
        self.assertEqual(leave.state, "validate")
        self.assertEqual(len(self._notes(leave)), 1)

    def test_every_role_reads_the_label_on_the_form(self):
        self._off(self.colleagues[:3])
        leave = self._ask()
        for user in (self.user_a, self.manager, self.user_hr):
            with self.subTest(user=user.login):
                self.env.invalidate_all()
                self.assertIn("4/10", Form(leave.with_user(user)).team_absence_warning)

    def test_hr_files_the_leave_for_someone_else(self):
        self._off(self.colleagues[:3])
        leave = self._ask(user=self.user_hr)
        self.assertEqual(self._notes(leave).notified_partner_ids, self.manager.partner_id)

    def test_department_head_is_told_when_no_approver_is_set(self):
        boss = self.env["hr.employee"].create({"name": "Trưởng phòng HTA", "user_id": self.manager.id})
        self.employee_a.write({"parent_id": boss.id, "leave_manager_id": False})
        self._off(self.colleagues[:3])
        self.assertEqual(self._notes(self._ask()).notified_partner_ids, self.manager.partner_id)

    def test_a_failure_never_blocks_the_leave(self):
        self._off(self.colleagues[:3])
        with patch.object(OdooApprovals, "post_team_warning", side_effect=RuntimeError(SECRET)), \
                self.assertLogs("odoo.addons.hr_timeoff_assistant.services.bootstrap", "ERROR") as logs:
            leave = self._ask()
        self.assertEqual(leave.state, "confirm")
        self.assertFalse(self._notes(leave))
        self.assertNotIn(SECRET, "\n".join(logs.output))
