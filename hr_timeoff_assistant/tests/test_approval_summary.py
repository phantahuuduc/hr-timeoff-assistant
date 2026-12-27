"""Kiểm thử HTA-27: tóm tắt ngữ cảnh 4 chỉ số trên chatter đơn nghỉ phép (T-APPR-02).

Truy vết: HTA-27 → REQ-APPR-01, DEC-07, DEC-08, BR-08 → SDS 3.2, 5.4.2 → T-APPR-02.
"""

from datetime import date, datetime, timedelta

from odoo.tests import new_test_user, tagged

from ..services.application.approval_summary import SUMMARY_MARKER
from ..services.bootstrap import compute_approval_summary, post_approval_summary
from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_approval_summary")
class TestApprovalSummary(AssistantCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dept = cls.env["hr.department"].create({"name": "HTA Phòng Kỹ thuật"})
        cls.user_manager = new_test_user(
            cls.env,
            login="hta_mgr_summary",
            groups="base.group_user,hr_holidays.group_hr_holidays_responsible",
        )
        cls.employee_mgr = cls.env["hr.employee"].create({
            "name": "Quản lý HTA-27",
            "user_id": cls.user_manager.id,
            "department_id": cls.dept.id,
        })
        cls.employee_a.write({"department_id": cls.dept.id, "leave_manager_id": cls.user_manager.id})
        cls.employee_b.department_id = cls.dept

        cls.type_annual = cls.env["hr.leave.type"].create({
            "name": "HTA Phép năm báo trước",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "both",
            "min_notice_days": 30,
        })
        # Lùi date_from về 01/01 năm trước để past_mon (lùi 28 ngày) luôn hợp lệ kể cả đầu tháng 1.
        cls.env["hr.leave.allocation"].create({
            "name": "Cấp phép năm HTA-27",
            "employee_id": cls.employee_a.id,
            "holiday_status_id": cls.type_annual.id,
            "number_of_days": 10,
            "date_from": date(date.today().year - 1, 1, 1),
        })

    def _next_monday(self, weeks_ahead=1):
        today = date.today()
        return today + timedelta(days=(7 - today.weekday()) + 7 * (weeks_ahead - 1))

    def test_chatter_posts_four_metrics_without_leaking_colleague_reason(self):
        """T-APPR-02: đăng đủ 4 chỉ số, khớp ORM, không lộ lý do nghỉ đồng nghiệp, không trùng."""
        Leave = self.env["hr.leave"]
        # 1 đơn đã duyệt trong quá khứ gần (trong vòng 90 ngày).
        past_mon = self._next_monday(1) - timedelta(days=28)
        past_leave = Leave.create({
            "name": "Nghỉ cũ đã duyệt",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": past_mon,
            "request_date_to": past_mon,
        })
        while past_leave.state != "validate":
            past_leave.action_approve()

        # Đồng nghiệp cùng phòng nghỉ trùng ngày với lý do riêng tư.
        target_mon = self._next_monday(2)
        secret_reason = "Lý do riêng tư không được lộ"
        Leave.create({
            "name": secret_reason,
            "employee_id": self.employee_b.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })

        # Đơn chờ duyệt của nhân viên A (nộp sát ngày → cảnh báo nộp muộn vì min_notice_days=30).
        pending_leave = Leave.create({
            "name": "Xin nghỉ của A",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })
        self.assertEqual(pending_leave.state, "confirm")

        self.env.invalidate_all()
        summary = compute_approval_summary(pending_leave.with_user(self.user_hr))
        self.assertTrue(summary.requires_allocation)
        self.assertEqual(summary.recent_approved_count, 1)
        self.assertEqual(summary.overlapping_colleagues_count, 1)
        self.assertTrue(summary.is_late_notice)

        # Kiểm tra khớp 100% với get_allocation_data.
        expected_remaining = float(
            self.type_annual.get_allocation_data(self.employee_a, target_mon)[self.employee_a][0][1][
                "virtual_remaining_leaves"
            ]
        )
        self.assertEqual(summary.remaining_balance, expected_remaining)

        # Lần 1 đăng thành công; lần 2 không đăng trùng.
        self.assertTrue(post_approval_summary(pending_leave.with_user(self.user_hr)))
        self.assertFalse(post_approval_summary(pending_leave.with_user(self.user_hr)))

        notes = [m.body for m in pending_leave.message_ids if SUMMARY_MARKER in (m.body or "")]
        self.assertEqual(len(notes), 1)
        body = notes[0]
        self.assertIn("Số dư phép còn lại sau đơn này", body)
        self.assertIn(f"{expected_remaining:g} ngày", body)
        self.assertIn("90 ngày gần nhất: 1", body)
        self.assertIn("đồng nghiệp cùng phòng nghỉ trùng ngày: 1", body)
        self.assertIn("Cảnh báo nộp muộn", body)
        self.assertNotIn(secret_reason, body)

    def test_employee_and_manager_can_compute_and_post_without_access_error(self):
        """Nhân viên thường (HTA-24) và quản lý trực tiếp gọi đều không gặp AccessError."""
        target_mon = self._next_monday(3)
        Leave = self.env["hr.leave"]
        Leave.create({
            "name": "Đồng nghiệp nghỉ cùng ngày",
            "employee_id": self.employee_b.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })
        leave_a = Leave.with_user(self.user_a).create({
            "name": "A xin nghỉ",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })

        # Xóa bộ nhớ đệm ORM để đảm bảo không che lỗi quyền đọc hr.employee.
        self.env.invalidate_all()
        summary_by_emp = compute_approval_summary(leave_a.with_user(self.user_a))
        self.assertEqual(summary_by_emp.overlapping_colleagues_count, 1)

        self.env.invalidate_all()
        summary_by_mgr = compute_approval_summary(leave_a.with_user(self.user_manager))
        self.assertEqual(summary_by_mgr.overlapping_colleagues_count, 1)

        self.env.invalidate_all()
        self.assertTrue(post_approval_summary(leave_a.with_user(self.user_a)))

    def test_hourly_leave_type_reports_hours_in_chatter(self):
        """Loại phép tính theo giờ phải ghi đơn vị 'giờ' thay vì 'ngày'."""
        type_hour = self.env["hr.leave.type"].create({
            "name": "HTA Nghỉ bù theo giờ",
            "request_unit": "hour",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        self.env["hr.leave.allocation"].create({
            "name": "Cấp nghỉ bù giờ HTA-27",
            "employee_id": self.employee_a.id,
            "holiday_status_id": type_hour.id,
            "number_of_days": 2,
            "date_from": date(date.today().year - 1, 1, 1),
        })
        target_mon = self._next_monday(4)
        leave = self.env["hr.leave"].create({
            "name": "Nghỉ 2 giờ",
            "employee_id": self.employee_a.id,
            "holiday_status_id": type_hour.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
            "request_unit_hours": True,
            "request_hour_from": 8.0,
            "request_hour_to": 10.0,
        })
        summary = compute_approval_summary(leave.with_user(self.user_hr))
        self.assertEqual(summary.request_unit, "hour")
        self.assertTrue(post_approval_summary(leave.with_user(self.user_hr)))
        notes = [m.body for m in leave.message_ids if SUMMARY_MARKER in (m.body or "")]
        self.assertEqual(len(notes), 1)
        self.assertIn("giờ.", notes[0])
        self.assertNotIn("ngày.", notes[0].split("</li>")[0])

    def test_notice_days_uses_user_timezone_instead_of_utc(self):
        """Gửi đơn lúc 06:30 sáng giờ Việt Nam (23:30 UTC hôm trước), trước ngày nghỉ 2 ngày → nộp muộn."""
        type_notice = self.env["hr.leave.type"].create({
            "name": "HTA Phép báo trước 3 ngày",
            "requires_allocation": False,
            "leave_validation_type": "hr",
            "min_notice_days": 3,
        })
        self.user_hr.tz = "Asia/Ho_Chi_Minh"
        target_mon = self._next_monday(5)
        leave = self.env["hr.leave"].create({
            "name": "Đơn kiểm tra múi giờ",
            "employee_id": self.employee_a.id,
            "holiday_status_id": type_notice.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })
        # 23:30 UTC của (target_mon - 3 ngày) chính là 06:30 sáng giờ Việt Nam của (target_mon - 2 ngày).
        utc_create = datetime.combine(target_mon - timedelta(days=3), datetime.min.time()) + timedelta(
            hours=23, minutes=30
        )
        self.env.cr.execute("UPDATE hr_leave SET create_date = %s WHERE id = %s", (utc_create, leave.id))
        self.env.invalidate_all()

        summary = compute_approval_summary(leave.with_user(self.user_hr))
        self.assertEqual(summary.actual_notice_days, 2)
        self.assertTrue(summary.is_late_notice)

    def test_archived_colleague_is_not_counted_in_overlaps(self):
        """Đồng nghiệp đã nghỉ việc (active=False) không được tính vào số người trùng ngày."""
        archived_emp = self.env["hr.employee"].create({
            "name": "Nhân viên đã nghỉ việc HTA-27",
            "department_id": self.dept.id,
        })
        target_mon = self._next_monday(6)
        self.env["hr.leave"].create({
            "name": "Đơn của người sắp nghỉ việc",
            "employee_id": archived_emp.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })
        archived_emp.active = False

        leave_a = self.env["hr.leave"].create({
            "name": "Đơn của A kiểm tra active",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": target_mon,
            "request_date_to": target_mon,
        })
        self.env.invalidate_all()
        summary = compute_approval_summary(leave_a.with_user(self.user_hr))
        self.assertEqual(summary.overlapping_colleagues_count, 0)

    def test_skips_non_confirm_leave(self):
        """Không đăng ghi chú tóm tắt lên đơn đã duyệt."""
        mon = self._next_monday(7)
        approved = self.env["hr.leave"].create({
            "name": "Đơn đã duyệt sẵn",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": mon,
            "request_date_to": mon,
        })
        while approved.state != "validate":
            approved.action_approve()
        self.assertEqual(approved.state, "validate")
        self.assertFalse(post_approval_summary(approved.with_user(self.user_hr)))
        notes = [m.body for m in approved.message_ids if SUMMARY_MARKER in (m.body or "")]
        self.assertEqual(notes, [])
