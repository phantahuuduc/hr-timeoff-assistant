"""Kiểm thử HTA-23 với cổng giả: prepare_leave_request và khớp tên loại phép (T-FUNC-03).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_prepare_request
"""

from __future__ import annotations

import unittest
from datetime import date

from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.leave_request import LeaveCalculatorError, match_leave_type
from ..ports.leave import LeaveBalance, LeaveTypeInfo
from .fakes import FakeLeave, MemoryDrafts, fake_context

ANNUAL = LeaveTypeInfo("Phép năm", "day", True, id=3)
UNPAID = LeaveTypeInfo("Nghỉ không lương", "day", False, id=4)
COMPENSATORY = LeaveTypeInfo("Nghỉ bù", "hour", True, id=5)
TYPES = [ANNUAL, UNPAID, COMPENSATORY]


class TestMatchLeaveType(unittest.TestCase):
    def test_accents_case_and_spaces_do_not_matter(self):
        for wanted in ("Phép năm", "phép  NĂM", "phep nam", "năm"):
            with self.subTest(wanted):
                self.assertIs(match_leave_type(wanted, TYPES), ANNUAL)

    def test_never_guesses(self):
        for wanted in ("nghỉ", "ốm", "", "  ", "Phép nă"):
            with self.subTest(wanted):
                self.assertIsNone(match_leave_type(wanted, TYPES))

    def test_full_name_wins_over_a_longer_name(self):
        longer = LeaveTypeInfo("Phép năm đặc biệt", "day", True, id=9)
        self.assertIs(match_leave_type("phép năm", [longer, ANNUAL]), ANNUAL)
        self.assertIsNone(match_leave_type("phép năm", [ANNUAL, LeaveTypeInfo("Phép Năm", "day", True, id=8)]))


class TestPrepareLeaveRequest(unittest.TestCase):
    def setUp(self):
        self.drafts = MemoryDrafts()

    def prepare(self, leave=None, **changes):
        self.leave = leave or FakeLeave([LeaveBalance("Phép năm", 12, 6, 1, 5)], days=2.0, leave_types=TYPES)
        arguments = {"leave_type_name": "phép năm", "date_from": "2026-12-28", "date_to": "2026-12-29", **changes}
        # from_model=False: công cụ chưa đưa cho mô hình tới khi có thẻ xác nhận.
        return registry.dispatch(fake_context(leave=self.leave, drafts=self.drafts), "prepare_leave_request",
                                 arguments, from_model=False)

    def test_card_follows_the_contract(self):  # SDS 7.4
        result = self.prepare(reason="  Việc gia đình ")
        self.assertEqual(result["pending_action"], {
            "kind": "create_leave", "draft_id": 1, "warnings": [],
            "summary": {"leave_type": "Phép năm", "date_from": "2026-12-28", "date_to": "2026-12-29",
                        "number_of_days": 2.0, "balance_before": 5, "balance_after": 3.0, "balance_unit": "day",
                        "reason": "Việc gia đình"},
        })
        [draft] = self.drafts.rows
        self.assertEqual((draft.leave_type_id, draft.number_of_days, draft.reason), (3, 2.0, "Việc gia đình"))
        self.assertEqual(self.leave.asked[1].date_to, date(2026, 12, 29))

    def test_type_without_allocation_has_no_balance(self):
        summary = self.prepare(leave_type_name="không lương")["pending_action"]["summary"]
        self.assertIsNone(summary["balance_before"])
        self.assertIsNone(summary["balance_after"])

    def test_expired_allocation_counts_as_zero(self):
        leave = FakeLeave([], days=2.0, leave_types=TYPES)
        summary = self.prepare(leave)["pending_action"]["summary"]
        self.assertEqual((summary["balance_before"], summary["balance_after"]), (0.0, -2.0))

    def test_hourly_type_is_compared_in_hours(self):
        leave = FakeLeave([LeaveBalance("Nghỉ bù", 24, 0, 0, 24)], days=2.0, leave_types=TYPES)
        summary = self.prepare(leave, leave_type_name="nghỉ bù")["pending_action"]["summary"]
        self.assertEqual((summary["balance_after"], summary["balance_unit"]), (8.0, "hour"))

    def assertRefused(self, code, text, **kwargs):
        with self.assertRaises(ToolError) as caught:
            self.prepare(**kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertIn(text, caught.exception.message)
        self.assertEqual(self.drafts.rows, [])

    def test_unknown_type_lists_the_usable_ones(self):
        self.assertRefused("INVALID_LEAVE_TYPE", "Phép năm, Nghỉ không lương, Nghỉ bù", leave_type_name="nghỉ ốm")

    def test_only_days_off_makes_no_draft(self):
        self.assertRefused("NO_WORKING_DAY", "ngày lễ", leave=FakeLeave(days=0.0, leave_types=TYPES))

    def test_bad_range_and_missing_employee_make_no_draft(self):
        self.assertRefused("DATE_RANGE_INVERTED", "trước ngày bắt đầu", date_to="2026-12-01")
        self.assertRefused("NO_EMPLOYEE", "hồ sơ nhân viên", leave=FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE")))

    def test_not_offered_to_the_model_before_the_card_exists(self):
        """HTA-67 bật công cụ này cùng lúc với thẻ xác nhận, và sửa ca này."""
        context = fake_context()
        self.assertNotIn("prepare_leave_request", [d["name"] for d in registry.declarations(context)])
        with self.assertRaises(ToolError) as caught:
            registry.dispatch(context, "prepare_leave_request", {})
        self.assertEqual(caught.exception.code, "TOOL_NOT_ALLOWED")


if __name__ == "__main__":
    unittest.main()
