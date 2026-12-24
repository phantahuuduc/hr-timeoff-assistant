"""Kiểm thử HTA-64 ở tầng application: get_team_absences với cổng giả (T-FUNC-15).

Python thuần, không cần Odoo. Phần đọc dữ liệu thật của ``OdooLeave`` kiểm ở
``tests/test_team_absences.py`` (nhãn ``hta_team_absences``).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_team_absences
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError, ToolRegistry
from ..application.tools import registry
from ..application.tools.team_absences import MAX_LINES
from ..domain.leave_request import LeaveCalculatorError
from ..ports.leave import TeamAbsence
from .fakes import FakeLeave, fake_context

NAME = "get_team_absences"
TODAY = date(2026, 12, 22)  # hôm nay của fake_context
CHI = TeamAbsence("Lê Thị Chi", date(2026, 12, 21), date(2026, 12, 23))
BINH = TeamAbsence("Trần Bình", date(2026, 12, 25), date(2026, 12, 25))


def answer(leave, **arguments):
    return registry.dispatch(fake_context(leave=leave), NAME, arguments)["answer"]


class TestGetTeamAbsences(unittest.TestCase):
    def test_names_and_dates_only(self):
        leave = FakeLeave(absences=[CHI, BINH])
        self.assertEqual(answer(leave), (
            "Đồng nghiệp cùng phòng có đơn nghỉ (đã duyệt hoặc đang chờ duyệt) từ 22/12/2026 đến 28/12/2026:\n"
            "- Lê Thị Chi: từ 21/12/2026 đến 23/12/2026 (có hôm nay)\n"
            "- Trần Bình: ngày 25/12/2026"))
        self.assertEqual(leave.team_range, (TODAY, date(2026, 12, 28)))

    def test_range_given_by_the_user(self):
        for arguments, expected in (
            ({"date_from": "2027-01-04", "date_to": "2027-01-08"}, (date(2027, 1, 4), date(2027, 1, 8))),
            ({"date_from": "2027-01-04"}, (date(2027, 1, 4), date(2027, 1, 4))),
            ({"date_to": "2027-01-04", "date_from": None}, (date(2027, 1, 4), date(2027, 1, 4))),
        ):
            with self.subTest(arguments):
                leave = FakeLeave()
                self.assertIn("Không có đồng nghiệp cùng phòng nào", answer(leave, **arguments))
                self.assertEqual(leave.team_range, expected)

    def test_long_list_is_cut_and_says_so(self):
        text = answer(FakeLeave(absences=[BINH] * (MAX_LINES + 3)))
        self.assertEqual(text.count("Trần Bình"), MAX_LINES)
        self.assertIn("Còn 3 đơn nữa", text)

    def test_business_errors_have_a_vietnamese_message(self):
        for leave, arguments, code in (
            (FakeLeave(), {"date_from": "2027-01-05", "date_to": "2027-01-01"}, "DATE_RANGE_INVERTED"),
            (FakeLeave(), {"date_from": "2026-01-01", "date_to": "2027-06-30"}, "RANGE_TOO_LONG"),
            (FakeLeave(error=LeaveCalculatorError("NO_DEPARTMENT")), {}, "NO_DEPARTMENT"),
            (FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE")), {}, "NO_EMPLOYEE"),
        ):
            with self.subTest(code), self.assertRaises(ToolError) as caught:
                answer(leave, **arguments)
            self.assertEqual(caught.exception.code, code)
            self.assertTrue(caught.exception.message)


class TestDirectAnswer(unittest.TestCase):
    """DEC-16: họ tên tới người hỏi nhưng không tới dịch vụ AI, cũng không vào nhật ký."""

    def ask(self, replies, leave):
        self.logged = []
        test = self

        class Log:
            def record(self, *args, **kwargs):
                test.logged.append((args, kwargs))

        self.llm = FakeLlmClient(replies=replies)
        return ToolLoop(self.llm, registry, fake_context(leave=leave), Log()).run("Ai trong nhóm đang nghỉ?")

    def test_names_reach_the_user_but_never_the_model(self):
        call = {"tool_call": {"name": NAME, "arguments": {}, "call_id": "c1"}}
        out = self.ask([call, "Không được gọi lượt này"], FakeLeave(absences=[CHI]))
        self.assertIn("Lê Thị Chi", out["answer"])
        self.assertEqual([kind for kind, _ in self.llm.calls], ["generate"])  # một lượt: chọn công cụ
        for seen in (self.llm.calls, self.logged, out["tool_calls"]):
            self.assertNotIn("Lê Thị Chi", json.dumps(seen, ensure_ascii=False, default=str))

    def test_after_fixing_bad_arguments(self):
        bad = {"tool_call": {"name": NAME, "arguments": {"date_from": "hôm nay"}, "call_id": "c1"}}
        good = {"tool_call": {"name": NAME, "arguments": {}, "call_id": "c2"}}
        out = self.ask([bad, good], FakeLeave(absences=[CHI]))
        self.assertIn("Lê Thị Chi", out["answer"])
        self.assertNotIn("Lê Thị Chi", repr(self.llm.calls))

    def test_declaration_rules(self):
        schema = {"type": "object", "properties": {}}
        with self.assertRaises(ValueError):
            ToolRegistry().tool("a_tool", "x", schema, direct_answer=True, requires_confirmation=True)(lambda ctx: {})
        silent = ToolRegistry()
        silent.tool("a_tool", "x", schema, direct_answer=True)(lambda ctx: {"absences": ["Lê Thị Chi"]})
        with self.assertLogs(level="ERROR"), self.assertRaises(ToolError) as caught:
            silent.dispatch(fake_context(), "a_tool", {})
        self.assertEqual(caught.exception.code, "TOOL_FAILED")


if __name__ == "__main__":
    unittest.main()
