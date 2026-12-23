"""Kiểm thử rule ngày lễ Việt Nam và phép năm — không cần Odoo, không cần internet.

Chạy từ thư mục hr_timeoff_assistant/services:
    python -m unittest discover -s leave_rules/tests -t .
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..chatbot_contract import (
    TOOL_CALCULATE,
    TOOL_HOLIDAYS,
    build_system_prompt_rules,
    run_tool,
    tools_for_anthropic,
    tools_for_openai,
)
from ..leave_policy import (
    AccrualPolicy,
    EmployeeLeaveContext,
    accrued_days,
    evaluate_leave_request,
    full_months_between,
)
from ..lunar_calendar import lunar_new_year, lunar_to_solar
from ..vn_holidays import (
    KIND_COMPENSATORY,
    KIND_HOLIDAY,
    HolidayPolicy,
    YearOverride,
    holiday_calendar,
    statutory_holidays,
)


def _days(items):
    return [h.day for h in items]


class TestLunarCalendar(unittest.TestCase):
    def test_tet_dates_match_published_calendar(self):
        expected = {
            2023: date(2023, 1, 22),
            2024: date(2024, 2, 10),
            2025: date(2025, 1, 29),
            2026: date(2026, 2, 17),
            2027: date(2027, 2, 6),
            2028: date(2028, 1, 26),
            2029: date(2029, 2, 13),
        }
        for year, tet in expected.items():
            with self.subTest(year=year):
                self.assertEqual(lunar_new_year(year), tet)

    def test_hung_kings_day(self):
        expected = {
            2023: date(2023, 4, 29),  # năm 2023 có tháng 2 nhuận
            2024: date(2024, 4, 18),
            2025: date(2025, 4, 7),
            2026: date(2026, 4, 26),
            2027: date(2027, 4, 16),
        }
        for year, day in expected.items():
            with self.subTest(year=year):
                self.assertEqual(lunar_to_solar(10, 3, year), day)

    def test_invalid_leap_month_rejected(self):
        with self.assertRaises(ValueError):
            lunar_to_solar(1, 5, 2027, leap_month=True)


class TestStatutoryHolidays(unittest.TestCase):
    def test_number_of_legal_days_changes_by_law(self):
        # 2025: 11 ngày (Điều 112). 2026: +24/11 (NQ 28/2026/QH16). 2027: +27/7 (Luật 52/2026/QH16).
        self.assertEqual(len(statutory_holidays(2025)), 11)
        self.assertEqual(len(statutory_holidays(2026)), 12)
        self.assertEqual(len(statutory_holidays(2027)), 13)

    def test_new_days_respect_effective_date(self):
        days_2026 = _days(statutory_holidays(2026))
        self.assertIn(date(2026, 11, 24), days_2026)
        self.assertNotIn(date(2026, 7, 27), days_2026)
        self.assertIn(date(2027, 7, 27), _days(statutory_holidays(2027)))

    def test_2027_public_sector_schedule(self):
        off = _days(holiday_calendar(2027))
        # Tết Đinh Mùi: nghỉ liên tục 04/02 -> 10/02/2027
        for d in range(4, 11):
            self.assertIn(date(2027, 2, d), off)
        # 01/5/2027 là thứ Bảy -> nghỉ bù thứ Hai 03/5
        self.assertIn(date(2027, 5, 3), off)
        # Quốc khánh 02/9 và 03/9
        self.assertIn(date(2027, 9, 2), off)
        self.assertIn(date(2027, 9, 3), off)

    def test_compensatory_day_for_holiday_on_weekend(self):
        cal = {h.day: h for h in holiday_calendar(2028)}
        # 01/01/2028 là thứ Bảy -> nghỉ bù thứ Hai 03/01/2028
        self.assertEqual(cal[date(2028, 1, 1)].kind, KIND_HOLIDAY)
        self.assertEqual(cal[date(2028, 1, 3)].kind, KIND_COMPENSATORY)
        self.assertNotIn(date(2028, 1, 2), cal)  # Chủ nhật vốn là ngày nghỉ, không phải nghỉ bù

    def test_saturday_working_company_has_no_compensatory_for_saturday(self):
        policy = HolidayPolicy(weekly_rest_days=frozenset({6}))
        off = _days(holiday_calendar(2027, policy))
        self.assertIn(date(2027, 5, 1), off)
        self.assertNotIn(date(2027, 5, 3), off)

    def test_company_override_tet_plan(self):
        policy = HolidayPolicy(year_overrides={2027: YearOverride(tet_days_before=1)})
        tet = [h.day for h in statutory_holidays(2027, policy) if h.name == "Tết Âm lịch"]
        self.assertEqual(tet[0], date(2027, 2, 5))
        self.assertEqual(len(tet), 5)


class TestAccrual(unittest.TestCase):
    def test_full_months_between(self):
        self.assertEqual(full_months_between(date(2027, 3, 15), date(2027, 4, 13)), 0)
        self.assertEqual(full_months_between(date(2027, 3, 15), date(2027, 4, 14)), 1)
        self.assertEqual(full_months_between(date(2027, 1, 31), date(2027, 2, 27)), 0)
        self.assertEqual(full_months_between(date(2027, 1, 31), date(2027, 2, 28)), 1)
        self.assertEqual(full_months_between(date(2027, 1, 1), date(2027, 1, 31)), 1)

    def test_five_months_without_leave_gives_five_days(self):
        self.assertEqual(accrued_days(date(2027, 5, 31), date(2020, 6, 1)), 5)

    def test_partial_month_not_credited(self):
        self.assertEqual(accrued_days(date(2027, 5, 30), date(2020, 6, 1)), 4)

    def test_mid_year_hire(self):
        self.assertEqual(accrued_days(date(2027, 5, 14), date(2027, 3, 15)), 2)

    def test_annual_cap(self):
        self.assertEqual(accrued_days(date(2027, 12, 31), date(2020, 1, 1)), 12)
        policy = AccrualPolicy(days_per_month=1.5, annual_cap=12)
        self.assertEqual(accrued_days(date(2027, 12, 31), date(2020, 1, 1), policy), 12)

    def test_credit_at_month_start(self):
        policy = AccrualPolicy(credit_at_month_start=True)
        self.assertEqual(accrued_days(date(2027, 5, 1), date(2020, 1, 1), policy), 5)


class TestLeaveEvaluation(unittest.TestCase):
    def setUp(self):
        self.employee = EmployeeLeaveContext(hire_date=date(2020, 1, 1))

    def test_holidays_not_deducted_national_day(self):
        # Thứ Hai 30/8 -> thứ Hai 06/9/2027: 2/9, 3/9 là lễ, 4/9-5/9 cuối tuần.
        ev = evaluate_leave_request(
            date(2027, 8, 30), date(2027, 9, 6), self.employee, as_of=date(2027, 6, 1)
        )
        self.assertEqual(ev.calendar_days, 8)
        self.assertEqual(ev.deducted_days, 4)  # 30/8, 31/8, 1/9, 6/9
        self.assertEqual(ev.non_deducted_days, 4)
        self.assertEqual(ev.accrued, 5)  # đủ 5 tháng 1 -> 5
        self.assertEqual(ev.available_before, 5)
        self.assertEqual(ev.available_after, 1)
        self.assertEqual(ev.warnings, [])

    def test_tet_inside_request_only_working_days_deducted(self):
        emp = EmployeeLeaveContext(hire_date=date(2020, 1, 1), carried_over_days=6)
        ev = evaluate_leave_request(
            date(2027, 2, 1), date(2027, 2, 12), emp, as_of=date(2027, 1, 31)
        )
        # Trừ 01-03/02 và 11-12/02; 04-10/02 là Tết + nghỉ bù
        self.assertEqual(ev.deducted_days, 5)
        self.assertEqual(ev.available_before, 7)  # 1 tháng tích lũy + 6 chuyển sang
        self.assertEqual(ev.available_after, 2)

    def test_request_fully_on_holidays(self):
        ev = evaluate_leave_request(
            date(2027, 2, 4), date(2027, 2, 10), self.employee, as_of=date(2027, 1, 15)
        )
        self.assertEqual(ev.deducted_days, 0)
        self.assertTrue(any("không cần dùng phép" in w for w in ev.warnings))

    def test_taken_and_pending_reduce_balance(self):
        emp = EmployeeLeaveContext(hire_date=date(2020, 1, 1), taken_days=2, pending_days=1)
        ev = evaluate_leave_request(
            date(2027, 6, 7), date(2027, 6, 9), emp, as_of=date(2027, 6, 1)
        )
        self.assertEqual(ev.available_before, 2)
        self.assertEqual(ev.deducted_days, 3)
        self.assertEqual(ev.available_after, -1)
        self.assertTrue(any("thiếu 1 ngày" in w for w in ev.warnings))

    def test_invalid_range(self):
        with self.assertRaises(ValueError):
            evaluate_leave_request(date(2027, 6, 9), date(2027, 6, 7), self.employee, date(2027, 6, 1))


class TestChatbotContract(unittest.TestCase):
    def setUp(self):
        self.employee = EmployeeLeaveContext(hire_date=date(2020, 1, 1))
        self.today = date(2027, 6, 1)

    def _run(self, name, args, employee="default"):
        emp = self.employee if employee == "default" else employee
        return run_tool(name, args, employee=emp, today=self.today)

    def test_calculate_returns_json_serializable_result(self):
        out = self._run(TOOL_CALCULATE, {"date_from": "2027-08-30", "date_to": "2027-09-06"})
        self.assertTrue(out["ok"])
        json.dumps(out, ensure_ascii=False)
        self.assertEqual(out["result"]["deducted_days"], 4)
        names = {h["label"] for h in out["result"]["holidays_in_range"]}
        self.assertIn("Quốc khánh 2/9", names)

    def test_list_public_holidays(self):
        out = self._run(TOOL_HOLIDAYS, {"year": 2027})
        self.assertTrue(out["ok"])
        self.assertEqual(out["result"]["total_days_off"], 16)

    def test_bad_arguments_return_error_codes(self):
        cases = [
            (TOOL_CALCULATE, {"date_from": "20/12/2027", "date_to": "2027-12-22"}, "INVALID_DATE"),
            (TOOL_CALCULATE, {"date_from": "2027-12-22", "date_to": "2027-12-20"}, "DATE_ORDER"),
            (TOOL_CALCULATE, {"date_from": "2027-01-01", "date_to": "2027-12-31"}, "RANGE_TOO_LONG"),
            (TOOL_CALCULATE, {"date_from": "2027-12-20", "date_to": "2027-12-22", "employee_id": 7},
             "UNEXPECTED_ARGUMENT"),
            (TOOL_HOLIDAYS, {"year": "2027"}, "INVALID_YEAR"),
            (TOOL_HOLIDAYS, {"year": True}, "INVALID_YEAR"),
            ("approve_leave", {}, "UNKNOWN_TOOL"),
        ]
        for name, args, code in cases:
            with self.subTest(code=code):
                out = self._run(name, args)
                self.assertFalse(out["ok"])
                self.assertEqual(out["error"], code)

    def test_no_employee_profile(self):
        out = self._run(TOOL_CALCULATE, {"date_from": "2027-12-20", "date_to": "2027-12-22"}, employee=None)
        self.assertEqual(out["error"], "NO_EMPLOYEE")

    def test_tool_schemas_have_no_employee_identifier(self):
        # Chống "hỏi hộ người khác": LLM không có cách truyền định danh nhân viên.
        for tool in tools_for_anthropic():
            self.assertNotIn("employee_id", tool["input_schema"]["properties"])
        self.assertEqual(tools_for_openai()[0]["type"], "function")

    def test_system_prompt_contains_today(self):
        self.assertIn("2027-06-01", build_system_prompt_rules(self.today))


if __name__ == "__main__":
    unittest.main()
