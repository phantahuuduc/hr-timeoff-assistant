"""Kiểm thử thuần Python cho tóm tắt ngữ cảnh duyệt đơn (HTA-27, SDS 3.2).

Truy vết: HTA-27 → REQ-APPR-01 → SDS 3.2, 5.4.2 → T-APPR-02.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_approval_summary
"""

from __future__ import annotations

import unittest

from ..application.approval_summary import (
    SUMMARY_MARKER,
    ApprovalSummary,
    format_approval_summary,
    format_approval_summary_html,
    summary_as_dict,
)
from .fakes import FakeApprovals


class TestApprovalSummaryFormat(unittest.TestCase):
    def test_late_notice_summary_contains_all_four_metrics(self):
        summary = ApprovalSummary(
            leave_type="Phép năm",
            requires_allocation=True,
            remaining_balance=4.5,
            recent_approved_count=2,
            overlapping_colleagues_count=1,
            min_notice_days=3,
            actual_notice_days=1,
        )
        self.assertTrue(summary.is_late_notice)
        text = format_approval_summary(summary)
        self.assertIn(SUMMARY_MARKER, text)
        self.assertIn("Số dư phép còn lại sau đơn này", text)
        self.assertIn("4.5 ngày", text)
        self.assertIn("90 ngày gần nhất: 2", text)
        self.assertIn("đồng nghiệp cùng phòng nghỉ trùng ngày: 1", text)
        self.assertIn("Cảnh báo nộp muộn", text)
        self.assertIn("1 ngày", text)
        self.assertIn("3 ngày", text)

        html = format_approval_summary_html(summary)
        self.assertIn("<ul>", html)
        self.assertIn(SUMMARY_MARKER, html)

        data = summary_as_dict(summary)
        self.assertTrue(data["is_late_notice"])
        self.assertEqual(data["request_unit"], "day")
        self.assertEqual(data["recent_approved_count"], 2)
        self.assertEqual(data["overlapping_colleagues_count"], 1)

    def test_hourly_leave_type_uses_hour_unit(self):
        summary = ApprovalSummary(
            leave_type="Nghỉ bù theo giờ",
            requires_allocation=True,
            remaining_balance=8.0,
            recent_approved_count=0,
            overlapping_colleagues_count=0,
            min_notice_days=0,
            actual_notice_days=2,
            request_unit="hour",
        )
        text = format_approval_summary(summary)
        self.assertIn("8 giờ", text)
        self.assertNotIn("8 ngày", text)
        self.assertEqual(summary_as_dict(summary)["request_unit"], "hour")

    def test_html_escapes_leave_type_name(self):
        summary = ApprovalSummary(
            leave_type="<script>alert(1)</script>",
            requires_allocation=False,
            remaining_balance=None,
            recent_approved_count=0,
            overlapping_colleagues_count=0,
            min_notice_days=0,
            actual_notice_days=5,
        )
        self.assertFalse(summary.is_late_notice)
        html = format_approval_summary_html(summary)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("không yêu cầu cấp phép", html)
        self.assertIn("Cảnh báo nộp muộn: không có.", html)

    def test_fake_approvals_implements_summary_and_idempotent_post(self):
        expected = ApprovalSummary(
            leave_type="Phép năm",
            requires_allocation=True,
            remaining_balance=3.0,
            recent_approved_count=1,
            overlapping_colleagues_count=0,
            min_notice_days=2,
            actual_notice_days=2,
        )
        port = FakeApprovals(summaries={42: expected})
        self.assertEqual(port.summary(42), expected)
        html = format_approval_summary_html(expected)
        self.assertTrue(port.post_summary(42, html))
        self.assertFalse(port.post_summary(42, html))
        self.assertEqual(port.posted[42], html)


if __name__ == "__main__":
    unittest.main()
