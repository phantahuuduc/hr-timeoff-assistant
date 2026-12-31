"""Kiểm thử HTA-20 ở tầng application: check_leave_conflict với cổng giả (T-FUNC-02).

Python thuần, không cần Odoo. Phần đọc dữ liệu thật của ``OdooLeave`` kiểm ở
``tests/test_leave_conflict.py`` (nhãn ``hta_leave_conflict``).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_leave_conflict
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.prompt_builder import sanitize
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..application.tools.leave_conflict import MANDATORY_WARNING, NO_WORKING_DAY_WARNING, PAST_WARNING
from ..domain.leave_request import LeaveCalculatorError
from ..ports.leave import LeaveBalance, OwnLeave, PublicHoliday
from .fakes import FakeLeave, fake_context

NAME = "check_leave_conflict"
OWN = OwnLeave("Phép năm", date(2027, 1, 4), date(2027, 1, 5), "confirm")
HOLIDAY = PublicHoliday("Tết Dương lịch", date(2027, 1, 1), date(2027, 1, 1))


def call(leave, date_from="2027-01-01", date_to="2027-01-05"):
    return registry.dispatch(fake_context(leave=leave), NAME, {"date_from": date_from, "date_to": date_to})


class TestCheckLeaveConflict(unittest.TestCase):
    def test_reports_three_kinds_and_working_days(self):
        leave = FakeLeave(days=2.0, own_leaves=[OWN], holidays=[HOLIDAY], colleagues=3)
        self.assertEqual(call(leave), {
            "date_from": "2027-01-01", "date_to": "2027-01-05", "working_days": 2.0,
            "conflicts": [
                {"type": "own_leave", "leave_type": "Phép năm", "date_from": "2027-01-04",
                 "date_to": "2027-01-05", "state": "chờ duyệt"},
                {"type": "public_holiday", "name": "Tết Dương lịch", "date_from": "2027-01-01",
                 "date_to": "2027-01-01"},
                {"type": "colleague", "count": 3},
            ],
            "balances": [],
            "warnings": [],
        })
        self.assertEqual(leave.conflict_range, (date(2027, 1, 1), date(2027, 1, 5)))

    def test_tells_whether_the_balance_is_enough(self):  # HTA-72
        # "Tôi còn đủ phép để nghỉ từ 08/03 đến 26/03 không?" chỉ gọi công cụ này, nên số dư phải có ở đây.
        rows = [LeaveBalance("Phép năm", 12, 2, 0, 10), LeaveBalance("Bù giờ", 16, 0, 0, 16, request_unit="hour")]
        for days, after, enough in ((5.0, 5.0, True), (10.0, 0.0, True), (15.0, -5.0, False)):
            with self.subTest(days=days):
                self.assertEqual(call(FakeLeave(balances=rows, days=days))["balances"], [
                    {"name": "Phép năm", "remaining_before": 10, "unit": "ngày", "remaining_after": after,
                     "enough": enough},
                    {"name": "Bù giờ", "remaining_before": 16, "unit": "giờ"},
                ])

    def test_mandatory_day(self):  # DEC-22
        result = call(FakeLeave(days=1.0, mandatory=[PublicHoliday("Kiểm kê", date(2027, 1, 4), date(2027, 1, 4))]))
        self.assertEqual(result["conflicts"], [
            {"type": "mandatory_day", "name": "Kiểm kê", "date_from": "2027-01-04", "date_to": "2027-01-04"}])
        self.assertEqual(result["warnings"], [MANDATORY_WARNING])

    def test_nothing_in_the_way(self):
        result = call(FakeLeave(days=1.0), "2027-01-06", "2027-01-06")
        self.assertEqual((result["conflicts"], result["warnings"]), ([], []))

    def test_warnings(self):
        # fake_context: hôm nay là 22/12/2026.
        self.assertEqual(call(FakeLeave(days=1.0), "2026-12-21", "2026-12-23")["warnings"], [PAST_WARNING])
        self.assertEqual(call(FakeLeave(days=1.0), "2026-12-22", "2026-12-22")["warnings"], [])
        self.assertEqual(call(FakeLeave(days=0.0), "2027-01-02", "2027-01-03")["warnings"], [NO_WORKING_DAY_WARNING])

    def test_holiday_missing_from_the_calendar(self):  # HTA-65
        """Không trả số ngày sai, cũng không nói 01/01 là ngày làm việc bình thường."""
        for name in (NAME, "get_public_holidays"):
            with self.subTest(name), self.assertRaises(ToolError) as caught:
                registry.dispatch(fake_context(leave=FakeLeave(missing=[HOLIDAY])), name,
                                  {"date_from": "2027-01-01", "date_to": "2027-01-05"})
            self.assertEqual(caught.exception.code, "HOLIDAYS_NOT_LOADED")
            self.assertIn("01/01/2027 (Tết Dương lịch)", caught.exception.message)

    def test_bad_input_and_missing_employee_are_business_errors(self):
        for leave, args, code in (
            (FakeLeave(), ("2027-01-05", "2027-01-01"), "DATE_RANGE_INVERTED"),
            (FakeLeave(), ("2026-01-01", "2027-06-30"), "RANGE_TOO_LONG"),
            (FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE")), ("2027-01-01", "2027-01-05"), "NO_EMPLOYEE"),
        ):
            with self.subTest(code=code), self.assertRaises(ToolError) as caught:
                call(leave, *args)
            self.assertEqual(caught.exception.code, code)
            self.assertTrue(caught.exception.message)

    def test_result_survives_the_outbound_filter(self):
        # Bộ lọc của HTA-28 không được làm mất phần nào mô hình cần để trả lời.
        result = call(FakeLeave(days=2.0, own_leaves=[OWN], holidays=[HOLIDAY], colleagues=3))
        self.assertEqual(sanitize(result), result)

    def test_read_only_tool_that_needs_exact_dates(self):
        spec = registry.get(NAME)
        self.assertFalse(spec.writes_data or spec.requires_confirmation)
        self.assertTrue(spec.exact_dates)

    def _loop(self, leave, arguments, text):
        class Log:
            def record(self, *args, **kwargs):
                pass

        llm = FakeLlmClient(replies=[{"tool_call": {"name": NAME, "arguments": arguments, "call_id": "c1"}},
                                     "Khoảng này có một đồng nghiệp cũng nghỉ."])
        return ToolLoop(llm, registry, fake_context(leave=leave), Log()).run(text), llm

    def test_wrong_date_from_the_model_is_asked_back(self):
        leave = FakeLeave(days=2.0)
        out, _llm = self._loop(leave, {"date_from": "2027-01-06", "date_to": "2027-01-07"},
                               "Nghỉ từ 04/01/2027 đến 05/01/2027 có vướng gì không?")
        self.assertIn("04/01/2027", out["answer"])
        self.assertEqual(out["tool_calls"][0]["error_code"], "DATES_UNCLEAR")
        # Lịch được tra cho đúng ngày người dùng nêu (HTA-72), không phải ngày mô hình điền.
        self.assertEqual(leave.conflict_range, (date(2027, 1, 4), date(2027, 1, 5)))

    def test_question_goes_through_the_tool_loop(self):
        out, _llm = self._loop(FakeLeave(days=2.0, colleagues=1), {"date_from": "2027-01-04", "date_to": "2027-01-05"},
                               "Nghỉ từ 04/01/2027 đến 05/01/2027 có vướng gì không?")
        self.assertIn("đồng nghiệp", out["answer"])
        self.assertIsNone(out["tool_calls"][0]["error_code"])
        json.dumps(out, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
