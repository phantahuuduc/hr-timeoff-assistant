"""Kiểm thử thuần Python cho công cụ get_leave_balance (HTA-19).

Truy vết: HTA-19 → REQ-FUNC-02, REQ-SEC-01, DEC-07 → SDS 5.4.2 → T-FUNC-01, T-SEC-03.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_leave_balance
"""

from __future__ import annotations

import unittest
from datetime import date

from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.leave_request import LeaveCalculatorError
from ..ports.leave import LeaveBalance, LeaveTypeInfo
from .fakes import FakeLeave, fake_context


class _RecordingLeave(FakeLeave):
    def __init__(self, balances=(), *, error=None):
        super().__init__(balances=balances, error=error)
        self.requested_dates: list[date] = []

    def balances(self, on: date) -> list[LeaveBalance]:
        self.requested_dates.append(on)
        return super().balances(on)


class TestGetLeaveBalanceUnit(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 25)
        self.rows = [
            LeaveBalance("Phép năm", allocated=12.0, taken=3.0, pending=1.0, remaining=8.0),
            LeaveBalance("Nghỉ bù", allocated=2.0, taken=0.5, pending=0.0, remaining=1.5),
        ]

    def _ctx(self, leave: FakeLeave):
        return fake_context(today=self.today, leave=leave)

    def test_registered_without_employee_or_user_id_params(self):
        spec = registry.get("get_leave_balance")
        self.assertIsNotNone(spec)
        props = set(spec.properties)
        self.assertNotIn("employee_id", props)
        self.assertNotIn("user_id", props)
        self.assertIn("leave_type_name", props)

    def test_rejects_foreign_employee_id_argument(self):
        leave = _RecordingLeave(self.rows)
        for bad_arg in ({"employee_id": 99}, {"user_id": 42}):
            with self.subTest(arg=bad_arg), self.assertRaises(ToolError) as ctx:
                registry.dispatch(self._ctx(leave), "get_leave_balance", bad_arg)
            self.assertEqual(ctx.exception.code, "INVALID_ARGUMENTS")
        self.assertEqual(leave.requested_dates, [])

    def test_returns_all_balances_at_session_today(self):
        leave = _RecordingLeave(self.rows)
        out = registry.dispatch(self._ctx(leave), "get_leave_balance", {})
        self.assertEqual(leave.requested_dates, [self.today])
        self.assertEqual(out["as_of"], "2026-12-25")
        self.assertEqual(
            out["balances"],
            [
                {"name": "Phép năm", "allocated": 12.0, "taken": 3.0, "pending": 1.0, "remaining": 8.0, "unit": "ngày"},
                {"name": "Nghỉ bù", "allocated": 2.0, "taken": 0.5, "pending": 0.0, "remaining": 1.5, "unit": "ngày"},
            ],
        )

    def test_hourly_leave_balance_returns_hour_unit(self):
        leave = _RecordingLeave([
            LeaveBalance("Nghỉ bù theo giờ", allocated=16.0, taken=2.0, pending=0.0, remaining=14.0,
                         request_unit="hour"),
            LeaveBalance("Phép nửa ngày", allocated=5.0, taken=0.5, pending=0.0, remaining=4.5,
                         request_unit="half_day"),
        ])
        out = registry.dispatch(self._ctx(leave), "get_leave_balance", {})
        by_name = {b["name"]: b for b in out["balances"]}
        self.assertEqual(by_name["Nghỉ bù theo giờ"]["unit"], "giờ")
        self.assertEqual(by_name["Phép nửa ngày"]["unit"], "ngày")

    def test_filters_by_leave_type_name_case_insensitive(self):
        leave = _RecordingLeave(self.rows)
        out = registry.dispatch(self._ctx(leave), "get_leave_balance", {"leave_type_name": "  phép năm "})
        self.assertEqual([b["name"] for b in out["balances"]], ["Phép năm"])

        empty = registry.dispatch(self._ctx(leave), "get_leave_balance", {"leave_type_name": "không tồn tại"})
        self.assertEqual(empty["balances"], [])

    def test_explains_an_empty_answer(self):  # HTA-72
        sick = LeaveTypeInfo("Nghỉ ốm", "day", False)
        annual = LeaveTypeInfo("Phép năm", "day", True)
        next_year = LeaveBalance("Phép năm", 12.0, 0.0, 0.0, 12.0)

        class NextYearOnly(FakeLeave):
            def balances(self, on):
                return [next_year] if on.year == 2027 else []

        def explain(leave, **arguments):
            out = registry.dispatch(self._ctx(leave), "get_leave_balance", arguments)
            self.assertEqual(out["balances"], [])
            return " ".join(out["explanations"])

        nothing = FakeLeave(leave_types=[sick], ungranted=[annual])
        self.assertIn("Nghỉ ốm không quản lý bằng số dư", explain(nothing, leave_type_name="nghỉ ốm"))
        self.assertIn("chưa có số ngày Phép năm", explain(nothing, leave_type_name="phép năm"))
        self.assertIn("phòng Nhân sự", explain(nothing, leave_type_name="phép năm"))
        self.assertIn("Nghỉ ốm", explain(nothing))
        self.assertNotIn("Phép năm", explain(nothing))  # không kể tên loại phép người hỏi không được cấp
        self.assertIn("Không có loại phép nào tên như vậy", explain(nothing, leave_type_name="phép du lịch"))
        granted_later = explain(NextYearOnly(leave_types=[sick], ungranted=[annual]), leave_type_name="phép năm")
        self.assertIn("Từ 01/01/2027 anh/chị có 12 ngày Phép năm", granted_later)
        self.assertNotIn("phòng Nhân sự", granted_later)

    def test_next_year(self):  # HTA-72
        annual = LeaveBalance("Phép năm", 12.0, 2.0, 0.0, 10.0)
        carried = registry.dispatch(self._ctx(FakeLeave([annual])), "get_leave_balance", {"on_date": "2027-01-01"})
        self.assertEqual(carried["as_of"], "2027-01-01")
        self.assertEqual(carried["balances"][0]["remaining"], 10.0)
        self.assertIn("chưa cấp Phép năm của năm 2027", carried["explanations"][0])

        granted = FakeLeave([annual], granted=["Phép năm"])
        self.assertNotIn("explanations",
                         registry.dispatch(self._ctx(granted), "get_leave_balance", {"on_date": "2027-01-01"}))
        nothing = registry.dispatch(self._ctx(FakeLeave()), "get_leave_balance", {"on_date": "2027-01-01"})
        self.assertIn("chưa có số phép nào được cấp cho năm 2027", nothing["explanations"][0])
        past = _RecordingLeave(self.rows)  # ngày đã qua: tra hôm nay
        registry.dispatch(self._ctx(past), "get_leave_balance", {"on_date": "2025-01-01"})
        self.assertEqual(past.requested_dates, [self.today])

    def test_other_names_of_a_leave_type(self):  # HTA-72, HTA-85
        leave = FakeLeave([LeaveBalance("Paid Time Off", 12.0, 2.0, 0.0, 10.0), self.rows[1]])
        out = registry.dispatch(self._ctx(leave), "get_leave_balance", {"leave_type_name": "phép năm"})
        self.assertEqual([b["name"] for b in out["balances"]], ["Paid Time Off"])

    def test_no_employee_error_is_propagated(self):
        leave = _RecordingLeave(error=LeaveCalculatorError("NO_EMPLOYEE"))
        with self.assertRaises(ToolError) as ctx:
            registry.dispatch(self._ctx(leave), "get_leave_balance", {})
        self.assertEqual(ctx.exception.code, "NO_EMPLOYEE")
        self.assertTrue(ctx.exception.message)


if __name__ == "__main__":
    unittest.main()
