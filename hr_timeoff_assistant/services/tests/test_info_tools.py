"""Kiểm thử HTA-63 ở tầng application: get_leave_types, get_public_holidays với cổng giả (T-FUNC-14).

Python thuần, không cần Odoo. Phần đọc dữ liệu thật của ``OdooLeave`` kiểm ở
``tests/test_info_tools.py`` (nhãn ``hta_info_tools``).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_info_tools
"""

from __future__ import annotations

import unittest
from datetime import date

from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.leave_request import LeaveCalculatorError
from ..ports.leave import LeaveTypeInfo, PublicHoliday
from .fakes import FakeLeave, fake_context

TET = PublicHoliday("Tết Dương lịch", date(2027, 1, 1), date(2027, 1, 1))
QUOC_KHANH = PublicHoliday("Quốc khánh", date(2026, 9, 1), date(2026, 9, 2))


class TestGetLeaveTypes(unittest.TestCase):
    def test_units_are_vietnamese(self):
        leave = FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "half_day", True),
                                       LeaveTypeInfo("Nghỉ bù", "hour", False)])
        result = registry.dispatch(fake_context(leave=leave), "get_leave_types", {})
        self.assertEqual(result, {"leave_types": [
            {"name": "Phép năm", "unit": "nửa ngày", "requires_allocation": True},
            {"name": "Nghỉ bù", "unit": "giờ", "requires_allocation": False},
        ]})

    def test_no_employee_is_a_business_error(self):
        leave = FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE"))
        with self.assertRaises(ToolError) as caught:
            registry.dispatch(fake_context(leave=leave), "get_leave_types", {})
        self.assertEqual(caught.exception.code, "NO_EMPLOYEE")


class TestGetPublicHolidays(unittest.TestCase):
    def call(self, leave, **args):
        return registry.dispatch(fake_context(leave=leave), "get_public_holidays", args)

    def test_returns_holidays_in_range_as_iso_dates(self):
        leave = FakeLeave(holidays=[QUOC_KHANH, TET])
        result = self.call(leave, date_from="2026-12-28", date_to="2027-01-03")
        self.assertEqual(result, {"holidays": [{"name": "Tết Dương lịch", "date_from": "2027-01-01",
                                                "date_to": "2027-01-01"}]})

    def test_adjacent_holidays_are_part_of_the_answer(self):  # HTA-65
        # "Lễ 30/4 nghỉ mấy ngày": chỉ tra đúng 30/04 thì trả lời thiếu 01/05 và ngày nghỉ bù.
        victory = PublicHoliday("Ngày Chiến thắng", date(2027, 4, 30), date(2027, 4, 30))
        labour = PublicHoliday("Quốc tế Lao động", date(2027, 5, 1), date(2027, 5, 1))
        instead = PublicHoliday("Nghỉ bù Quốc tế Lao động", date(2027, 5, 3), date(2027, 5, 3))
        leave = FakeLeave(holidays=[TET, victory, labour, instead], days=0.0)  # Chủ nhật 02/05 không làm việc
        result = self.call(leave, date_from="2027-04-30", date_to="2027-04-30")
        self.assertEqual([h["name"] for h in result["holidays"]], [victory.name])
        self.assertEqual([h["date_from"] for h in result["nearby_holidays"]], ["2027-05-01", "2027-05-03"])
        self.assertEqual(result["consecutive_periods"], [{
            "name": "Ngày Chiến thắng, Quốc tế Lao động", "date_from": "2027-04-30", "date_to": "2027-05-03",
            "days": 4}])
        alone = self.call(leave, date_from="2027-01-01", date_to="2027-01-01")
        self.assertNotIn("nearby_holidays", alone)
        self.assertNotIn("consecutive_periods", alone)

    def test_whole_year_leaves_out_the_next_one(self):  # HTA-72
        # Tra cả năm 2027 mà kèm 01/01/2028 thì mô hình trả lời Tết Dương lịch 2027 nghỉ tới 03/01/2028.
        tet_2028 = PublicHoliday("Tết Dương lịch", date(2028, 1, 1), date(2028, 1, 1))
        instead = PublicHoliday("Nghỉ bù Tết Dương lịch", date(2028, 1, 3), date(2028, 1, 3))
        leave = FakeLeave(holidays=[TET, tet_2028, instead], days=0.0)
        result = self.call(leave, date_from="2027-01-01", date_to="2027-12-31")
        self.assertEqual(result, {
            "holidays": [{"name": "Tết Dương lịch", "date_from": "2027-01-01", "date_to": "2027-01-01"}],
            "year_totals": [{"year": 2027, "holiday_days": 1, "compensatory_days": 0}]})
        near = self.call(leave, date_from="2027-12-31", date_to="2027-12-31")
        self.assertEqual([h["date_from"] for h in near["nearby_holidays"]], ["2028-01-01", "2028-01-03"])

    def test_range_is_checked_before_asking_odoo(self):
        leave = FakeLeave(holidays=[TET])
        with self.assertRaises(ToolError) as caught:
            self.call(leave, date_from="2026-01-01", date_to="2027-06-30")
        self.assertEqual(caught.exception.code, "RANGE_TOO_LONG")
        self.assertIn("cần tra", str(caught.exception.message))
        with self.assertRaises(ToolError) as caught:
            self.call(leave, date_from="2027-01-05", date_to="2027-01-01")
        self.assertEqual(caught.exception.code, "DATE_RANGE_INVERTED")
        self.assertFalse(hasattr(leave, "holiday_range"))

    def test_lookup_tool_does_not_need_exact_dates(self):
        # #40: "tuần sau có lễ không" không bị hỏi lại; công cụ lập đơn thì vẫn bị đối chiếu ngày.
        self.assertFalse(registry.get("get_public_holidays").exact_dates)
        self.assertTrue(registry.get("get_leave_types").exact_dates)


if __name__ == "__main__":
    unittest.main()
