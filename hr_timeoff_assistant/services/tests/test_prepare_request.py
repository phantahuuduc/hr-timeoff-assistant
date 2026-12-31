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
from ..ports.leave import LeaveBalance, LeaveTypeInfo, PublicHoliday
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
        self.assertIs(match_leave_type("Nghỉ phép năm", [longer, ANNUAL]), ANNUAL)  # mô hình chép cả "nghỉ" (HTA-72)
        self.assertIsNone(match_leave_type("phép năm", [ANNUAL, LeaveTypeInfo("Phép Năm", "day", True, id=8)]))

    def test_vietnamese_name_finds_the_default_english_type(self):  # HTA-85
        names = ("Paid Time Off", "Sick Time Off", "Unpaid", "Compensatory Days", "Extra Hours", "Parental Leaves",
                 "Training Time Off")
        types = {name: LeaveTypeInfo(name, "day", True, id=i) for i, name in enumerate(names, 1)}
        for wanted, name in (("phép năm", "Paid Time Off"), ("Nghỉ phép năm", "Paid Time Off"),
                             ("nghỉ ốm", "Sick Time Off"), ("Nghỉ không lương", "Unpaid"),
                             ("nghỉ bù", "Compensatory Days"), ("nghỉ thai sản", "Parental Leaves"),
                             ("annual leave", "Paid Time Off")):
            with self.subTest(wanted):
                self.assertIs(match_leave_type(wanted, types.values()), types[name])
        for wanted in ("nghỉ phép", "nghỉ cưới", "nghỉ phép năm không lương", "nghỉ việc riêng"):
            with self.subTest(wanted):
                self.assertIsNone(match_leave_type(wanted, types.values()))

    def test_other_name_never_beats_the_real_name(self):  # HTA-85
        paid = LeaveTypeInfo("Paid Time Off", "day", True, id=8)
        self.assertIs(match_leave_type("phép năm", [paid, ANNUAL]), ANNUAL)
        two = [paid, LeaveTypeInfo("Annual Leave 2027", "day", True, id=9)]
        self.assertIsNone(match_leave_type("phép năm", two))

    def test_name_with_its_own_words_is_not_guessed(self):  # HTA-85
        types = [LeaveTypeInfo(name, "day", True, id=i)
                 for i, name in enumerate(("Phép năm", "Nghỉ ốm", "Nghỉ kết hôn", "Nghỉ thai sản"), 1)]
        for wanted in ("nghỉ chăm con ốm", "nghỉ con kết hôn", "nghỉ đám cưới bạn", "nghỉ sinh nhật"):
            with self.subTest(wanted):
                self.assertIsNone(match_leave_type(wanted, types))
        self.assertIs(match_leave_type("nghỉ cưới", types), types[2])
        self.assertIsNone(match_leave_type("nghỉ ốm", [types[0], LeaveTypeInfo("Nghỉ chăm con ốm", "day", True, id=9)]))

    def test_vietnamese_translation_of_the_default_types(self):  # HTA-85
        paid = LeaveTypeInfo("Ngày nghỉ có lương", "day", True, id=1)
        unpaid = LeaveTypeInfo("Không thanh toán", "day", False, id=2)
        self.assertIs(match_leave_type("phép năm", [paid, unpaid]), paid)
        self.assertIs(match_leave_type("nghỉ không lương", [paid, unpaid]), unpaid)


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

    def test_holiday_comes_before_a_missing_allocation(self):  # HTA-72: đừng bảo đi xin cấp phép cho ngày lễ
        holiday = PublicHoliday("Quốc khánh", date(2026, 12, 1), date(2027, 12, 31))
        self.assertRefused("NO_WORKING_DAY", "Quốc khánh",
                           leave=FakeLeave(days=0.0, holidays=[holiday], leave_types=[UNPAID], ungranted=[ANNUAL]))

    def test_type_that_was_never_granted(self):  # HTA-72
        # Người dùng đã nói rõ "phép năm": hỏi lại "loại nào" là sai, cái thiếu là phép chưa được cấp.
        leave = FakeLeave(days=2.0, leave_types=[UNPAID], ungranted=[ANNUAL])
        with self.assertRaises(ToolError) as caught:
            self.prepare(leave)
        self.assertEqual(caught.exception.code, "NO_ALLOCATION")
        self.assertIn("chưa được cấp số ngày Phép năm", caught.exception.message)
        self.assertIn("Nghỉ không lương", caught.exception.message)
        self.assertEqual(self.drafts.rows, [])
        self.assertEqual(leave.type_range, (date(2026, 12, 28), date(2026, 12, 29)))  # xét theo ngày xin nghỉ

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
        self.assertRefused("NO_WORKING_DAY", "ngày nghỉ hằng tuần", leave=FakeLeave(days=0.0, leave_types=TYPES))

    def test_holiday_makes_no_draft(self):  # HTA-65: ngày lễ được nghỉ sẵn, không trừ phép
        holiday = PublicHoliday("Quốc khánh", date(2026, 12, 1), date(2027, 12, 31))
        self.assertRefused("NO_WORKING_DAY", "Quốc khánh",
                           leave=FakeLeave(days=0.0, holidays=[holiday], leave_types=TYPES))

    def test_holiday_missing_from_the_calendar_makes_no_draft(self):
        """HTA-65: Odoo đang tính thừa số ngày thì không đưa con số đó lên thẻ."""
        missing = [PublicHoliday("Tết Dương lịch", date(2027, 1, 1), date(2027, 1, 1))]
        self.assertRefused("HOLIDAYS_NOT_LOADED", "01/01/2027 (Tết Dương lịch)", date_from="2026-12-31",
                           date_to="2027-01-04", leave=FakeLeave(leave_types=TYPES, missing=missing))

    def test_mandatory_day_makes_no_draft(self):  # DEC-22: Odoo chắc chắn từ chối, đừng hiện thẻ
        stock = PublicHoliday("Kiểm kê", date(2026, 12, 29), date(2026, 12, 30))
        leave = FakeLeave(days=2.0, leave_types=TYPES, mandatory=[stock])
        with self.assertRaises(ToolError) as caught:
            self.prepare(leave)
        self.assertEqual(caught.exception.code, "MANDATORY_DAY")
        self.assertIn("Kiểm kê 29/12/2026–30/12/2026", caught.exception.message)
        self.assertEqual(self.drafts.rows, [])
        self.assertIn("draft_id", self.prepare(leave, date_from="2026-12-28", date_to="2026-12-28"))

    def test_bad_range_and_missing_employee_make_no_draft(self):
        self.assertRefused("DATE_RANGE_INVERTED", "trước ngày bắt đầu", date_to="2026-12-01")
        self.assertRefused("NO_EMPLOYEE", "hồ sơ nhân viên", leave=FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE")))

    def test_offered_to_the_model(self):
        """HTA-24 bật công cụ cùng lúc với chat/confirm và chat/cancel."""
        self.assertIn("prepare_leave_request", [d["name"] for d in registry.declarations(fake_context())])


if __name__ == "__main__":
    unittest.main()
