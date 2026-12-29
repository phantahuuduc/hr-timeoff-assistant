"""Kiểm thử HTA-82: xin nghỉ nửa ngày hay theo giờ thì báo chưa hỗ trợ, không lập thẻ trọn ngày (T-FUNC-03; BR-06).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_partial_day
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.context_builder import ChatContext
from ..application.tool_loop import PARTIAL_DAY_REPLY, ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.partial_day import asks_for_partial_day
from ..ports.leave import LeaveTypeInfo
from .fakes import FakeEnv, FakeLeave, fake_context

TODAY = date(2026, 12, 28)


class TestAsksForPartialDay(unittest.TestCase):
    def test_partial(self):
        for text in (
            "Sáng thứ Sáu 22/01/2027 tôi xin nghỉ phép năm nửa ngày",
            "Sáng 22/01/2027 tôi xin nghỉ phép năm",
            "sáng mai tôi nghỉ",
            "xin nghỉ phép năm buổi chiều 22/01/2027",
            "ngày 11/01/2027 buổi sáng",
            "mai tôi nghỉ sáng",
            "mai cho nghi nua ngay",
            "nghỉ 1/2 ngày mai",
            "nghỉ 1,5 ngày từ 11/01/2027",
            "nghỉ 2 ngày rưỡi từ 11/01/2027",
            "nghỉ 2 tiếng vào ngày mai",
            "từ chiều 11/01/2027 đến hết ngày 13/01/2027",
            "từ 11/01/2027 đến sáng 13/01/2027",
            "từ chiều thứ hai đến sáng thứ tư",
        ):
            with self.subTest(text):
                self.assertTrue(asks_for_partial_day([text], TODAY))

    def test_whole_days(self):
        for text in (
            "Tôi xin nghỉ phép năm 22/01/2027",
            "từ sáng thứ hai đến chiều thứ tư tuần sau",
            "từ sáng 11/01/2027 đến 13/01/2027",
            "từ 11/01/2027 đến hết chiều 13/01/2027",
            "mai nghỉ cả ngày",
            "nghỉ cả sáng và chiều mai",
            "nghỉ cả ngày mai chứ không phải nửa ngày",
            "nghỉ 1/2/2027, 2 ngày",
            "sang năm tôi nghỉ 04/01/2027",
            "tôi còn 4,5 ngày phép, xin nghỉ 2 ngày từ 11/01/2027",
            "nghỉ phép năm ngày 22/01/2027 vì sáng đó con thi",
            "Chào buổi sáng, tôi xin nghỉ ngày 22/01/2027",
            "",
        ):
            with self.subTest(text):
                self.assertFalse(asks_for_partial_day([text], TODAY))

    def test_over_several_messages(self):  # mới trước cũ sau
        for said, partial in (
            (["phép năm", "sáng mai tôi nghỉ"], True),
            (["phép năm", "thôi nghỉ cả ngày", "sáng mai tôi nghỉ"], False),
            (["nghỉ phép năm ngày 22/01/2027", "sáng mai ai nghỉ?"], False),
        ):
            with self.subTest(said):
                self.assertEqual(asks_for_partial_day(said, TODAY), partial)


class TestToolLoop(unittest.TestCase):
    def setUp(self):
        self.ran = []
        self.registry = ToolRegistry()
        dates = {"type": "string", "format": "date"}
        schema = {"type": "object", "required": ["date_from", "date_to"],
                  "properties": {"leave_type_name": {"type": "string"}, "date_from": dates, "date_to": dates}}

        @self.registry.tool("prepare_leave_request", "Lập bản nháp.", schema, requires_confirmation=True)
        def prepare(ctx, **arguments):
            self.ran.append("card")
            return {"answer": "Đã lập.", "pending_action": {"kind": "create_leave", "draft_id": 1}}

        @self.registry.tool("check_leave_conflict", "Kiểm tra trùng lịch.", schema)
        def conflict(ctx, **arguments):
            self.ran.append("check")
            return {"conflicts": []}

    def ask(self, text, *earlier, tool="prepare_leave_request"):
        llm = FakeLlmClient(replies=[{"tool_call": {"name": tool, "arguments": {
            "leave_type_name": "Phép năm", "date_from": "2027-01-22", "date_to": "2027-01-22"},
            "call_id": "c1"}}, "Không trùng."])
        env = FakeEnv()
        port = FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "day", True, id=1)])
        loop = ToolLoop(llm, self.registry, fake_context(env, TODAY, leave=port), OdooCallLog(env))
        return loop.run(text, ChatContext(messages=tuple({"role": "user", "content": said} for said in earlier)))

    def test_no_card_and_a_link_to_the_form(self):
        result = self.ask("Sáng thứ Sáu 22/01/2027 tôi xin nghỉ phép năm nửa ngày")
        self.assertEqual(result["answer"], PARTIAL_DAY_REPLY)
        self.assertIn("(/odoo/time-off)", result["answer"])
        self.assertIsNone(result["pending_action"])
        self.assertEqual(self.ran, [])
        self.assertEqual(result["tool_calls"][0]["error_code"], "PARTIAL_DAY_NOT_SUPPORTED")

    def test_whole_day_still_makes_the_card(self):
        self.assertEqual(self.ask("Tôi xin nghỉ phép năm 22/01/2027")["pending_action"]["draft_id"], 1)

    def test_changing_to_the_whole_day_makes_the_card(self):
        result = self.ask("thôi nghỉ cả ngày", "Sáng 22/01/2027 tôi xin nghỉ phép năm")
        self.assertEqual(result["pending_action"]["draft_id"], 1)

    def test_lookups_are_left_alone(self):
        self.ask("Sáng 22/01/2027 có trùng lịch không?", tool="check_leave_conflict")
        self.assertEqual(self.ran, ["check"])


if __name__ == "__main__":
    unittest.main()
