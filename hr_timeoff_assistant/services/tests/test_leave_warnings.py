"""Kiểm thử thuần Python cho luật cảnh báo trên thẻ xác nhận (HTA-73).

Truy vết: HTA-73 → REQ-LEAVE-02, REQ-LEAVE-04, REQ-FUNC-03, BR-08 → SDS 5.4.2, 7.4.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_leave_warnings
"""

from __future__ import annotations

import unittest
from datetime import date

from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.leave_warnings import build_draft_warnings, own_overlap_message
from ..ports.leave import LeaveBalance, LeaveTypeInfo, OwnLeave, PublicHoliday
from .fakes import FakeLeave, MemoryDrafts, fake_context

ANNUAL_NOTICE = LeaveTypeInfo("Phép năm", "day", True, id=3, min_notice_days=10)


class TestLeaveWarningsDomain(unittest.TestCase):
    def test_own_overlap_message_says_cannot_send(self):
        overlap = [OwnLeave("Phép năm", date(2026, 12, 28), date(2026, 12, 29), "confirm")]
        msg = own_overlap_message(overlap)
        self.assertIn("Không gửi được", msg)
        self.assertIn("Phép năm", msg)
        self.assertIn("28/12/2026–29/12/2026", msg)

    def test_over_balance_late_notice_holiday_and_colleague_warnings(self):
        warnings = build_draft_warnings(
            date_from=date(2026, 12, 28),
            today=date(2026, 12, 25),
            requires_allocation=True,
            balance_before=1.5,
            balance_after=-0.5,
            balance_unit="day",
            requested_amount=2.0,
            min_notice_days=5,
            holidays=[PublicHoliday("Tết Dương lịch", date(2027, 1, 1), date(2027, 1, 1))],
            colleagues_off=2,
        )
        codes = [w["code"] for w in warnings]
        self.assertEqual(codes, ["OVER_BALANCE", "LATE_NOTICE", "PUBLIC_HOLIDAY", "TEAM_CONFLICT"])
        self.assertIn("1,5 ngày", warnings[0]["text"])
        self.assertIn("thiếu 0,5 ngày", warnings[0]["text"])
        self.assertIn("tối thiểu 5 ngày", warnings[1]["text"])
        self.assertIn("còn 3 ngày", warnings[1]["text"])
        self.assertIn("Tết Dương lịch", warnings[2]["text"])
        self.assertIn("2 đồng nghiệp cùng phòng", warnings[3]["text"])

    def test_no_warnings_when_all_conditions_ok(self):
        warnings = build_draft_warnings(
            date_from=date(2027, 1, 10),
            today=date(2026, 12, 25),
            requires_allocation=True,
            balance_before=12.0,
            balance_after=10.0,
            balance_unit="day",
            requested_amount=2.0,
            min_notice_days=5,
            holidays=[],
            colleagues_off=0,
        )
        self.assertEqual(warnings, [])

    def test_hourly_over_balance_uses_hour_unit(self):
        warnings = build_draft_warnings(
            date_from=date(2027, 1, 10),
            today=date(2026, 12, 25),
            requires_allocation=True,
            balance_before=4.0,
            balance_after=-4.0,
            balance_unit="hour",
            requested_amount=8.0,
        )
        self.assertEqual(len(warnings), 1)
        self.assertIn("4 giờ", warnings[0]["text"])
        self.assertIn("thiếu 4 giờ", warnings[0]["text"])

    def test_past_date_warns_even_when_min_notice_is_zero(self):
        warnings = build_draft_warnings(
            date_from=date(2026, 12, 1),
            today=date(2026, 12, 29),
            requires_allocation=False,
            balance_before=None,
            balance_after=None,
            min_notice_days=0,
        )
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["code"], "PAST_DATE")
        self.assertIn("01/12/2026", warnings[0]["text"])
        self.assertIn("đã qua", warnings[0]["text"])


class TestPrepareRequestWarnings(unittest.TestCase):
    def setUp(self):
        self.drafts = MemoryDrafts()

    def test_own_overlap_blocks_draft_with_cannot_send_error(self):
        leave = FakeLeave(
            balances=[LeaveBalance("Phép năm", 12, 0, 0, 12)],
            days=2.0,
            leave_types=[ANNUAL_NOTICE],
            own_leaves=[OwnLeave("Phép năm", date(2026, 12, 28), date(2026, 12, 28), "validate")],
        )
        ctx = fake_context(today=date(2026, 12, 25), leave=leave, drafts=self.drafts)
        with self.assertRaises(ToolError) as err:
            registry.dispatch(
                ctx,
                "prepare_leave_request",
                {"leave_type_name": "Phép năm", "date_from": "2026-12-28", "date_to": "2026-12-29"},
                from_model=False,
            )
        self.assertEqual(err.exception.code, "LEAVE_OVERLAP")
        self.assertIn("Không gửi được", err.exception.message)
        self.assertEqual(self.drafts.rows, [])

    def test_non_blocking_warnings_appear_on_confirmation_card(self):
        leave = FakeLeave(
            balances=[LeaveBalance("Phép năm", 1, 0, 0, 1)],
            days=2.0,
            leave_types=[ANNUAL_NOTICE],
            holidays=[PublicHoliday("Nghỉ lễ mẫu", date(2026, 12, 28), date(2026, 12, 28))],
            colleagues=3,
        )
        ctx = fake_context(today=date(2026, 12, 25), leave=leave, drafts=self.drafts)
        result = registry.dispatch(
            ctx,
            "prepare_leave_request",
            {"leave_type_name": "Phép năm", "date_from": "2026-12-28", "date_to": "2026-12-29"},
            from_model=False,
        )
        warnings = result["pending_action"]["warnings"]
        self.assertEqual(
            [w["code"] for w in warnings],
            ["OVER_BALANCE", "LATE_NOTICE", "PUBLIC_HOLIDAY", "TEAM_CONFLICT"],
        )
        self.assertEqual(len(self.drafts.rows), 1)
        self.assertEqual(self.drafts.rows[0].warnings, warnings)


if __name__ == "__main__":
    unittest.main()
