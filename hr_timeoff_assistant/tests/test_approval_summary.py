"""Kiểm thử HTA-27: tóm tắt ngữ cảnh 4 chỉ số trên chatter đơn nghỉ phép (T-APPR-02).

Truy vết: HTA-27 → REQ-APPR-01, DEC-07, DEC-08, BR-08 → SDS 3.2, 5.4.2 → T-APPR-02.
"""

from datetime import date, timedelta

from odoo.tests import tagged

from ..services.application.approval_summary import SUMMARY_MARKER
from ..services.bootstrap import compute_approval_summary, post_approval_summary
from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_approval_summary")
class TestApprovalSummary(AssistantCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dept = cls.env["hr.department"].create({"name": "HTA Phòng Kỹ thuật"})
        cls.employee_a.department_id = cls.dept
        cls.employee_b.department_id = cls.dept

        cls.type_annual = cls.env["hr.leave.type"].create({
            "name": "HTA Phép năm báo trước",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
            "min_notice_days": 30,
        })
        cls.env["hr.leave.allocation"].create({
            "name": "Cấp phép năm HTA-27",
            "employee_id": cls.employee_a.id,
            "holiday_status_id": cls.type_annual.id,
            "number_of_days": 10,
            "date_from": date(date.today().year, 1, 1),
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
        if past_leave.state != "validate":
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
        self.assertIn(f"{expected_remaining:g} ngày", body)
        self.assertIn("90 ngày gần nhất: 1", body)
        self.assertIn("đồng nghiệp cùng phòng nghỉ trùng ngày: 1", body)
        self.assertIn("Cảnh báo nộp muộn", body)
        self.assertNotIn(secret_reason, body)

    def test_skips_non_confirm_leave(self):
        """Không đăng ghi chú tóm tắt lên đơn đã duyệt."""
        mon = self._next_monday(3)
        approved = self.env["hr.leave"].create({
            "name": "Đơn đã duyệt sẵn",
            "employee_id": self.employee_a.id,
            "holiday_status_id": self.type_annual.id,
            "request_date_from": mon,
            "request_date_to": mon,
        })
        if approved.state != "validate":
            approved.action_approve()
        self.assertEqual(approved.state, "validate")
        self.assertFalse(post_approval_summary(approved.with_user(self.user_hr)))
        notes = [m.body for m in approved.message_ids if SUMMARY_MARKER in (m.body or "")]
        self.assertEqual(notes, [])
