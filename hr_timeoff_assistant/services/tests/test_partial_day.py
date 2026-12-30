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

    def test_hours_clock_times_and_no_accents(self):
        """Bốn câu đầu do Đô tìm ra với DeepSeek thật ở PR #74."""
        for text in (
            "Nghỉ phép năm 2 tiếng ngày 21/01/2027",
            "Tôi xin nghỉ phép năm từ 8h đến 10h ngày 21/01/2027",
            "nghi phep nam buoi chieu 21/01/2027",
            "cho toi nghi phep nam sang mai",
            "nghỉ không lương 3 giờ ngày 21/01/2027",
            "xin nghỉ ngày 21/01/2027, 2 tiếng",
            "nghi phep nam 2 tieng ngay mai",
            "nghi khong luong tu 8h den 10h ngay 21/01/2027",
            "nghỉ phép năm 8h-10h ngày mai",
            "nghỉ 8-10h mai",
            "nghỉ từ 14 giờ ngày 21/01/2027",
            "nghỉ mai từ 8:30 đến 10:00",
            "nghỉ phép năm từ 8h30 đến 11h mai",
            "xin nghỉ hai tiếng chiều mai",
            "chieu thu 6 toi xin nghi phep nam",
            "mai toi nghi sang",
            "nghi phep nam nua ngay mai",
            "nghỉ phép năm buoi chieu 21/01/2027",
            "nghi sang thu 6 22/01/2027",
            "nghỉ sáng t6 tuần sau",
            "nghi phep nam tu chieu 11/01/2027 den het ngay 13/01/2027",
            "toi muon nghi buoi sang 21/01/2027",
            "nghỉ sau 15h ngày mai",
        ):
            with self.subTest(text):
                self.assertTrue(asks_for_partial_day([text], TODAY))

    def test_looks_like_part_of_a_day_but_is_not(self):
        for text in (
            "Chiều nay gửi giúp tôi đơn nghỉ phép năm ngày 21/01/2027",
            "nghỉ phép năm 21/01/2027 do buổi sáng có hẹn khám",
            "sang nam toi nghi 04/01/2027",
            "doi sang thu hai nhe",
            "chuyen sang ngay mai",
            "toi con 8 gio nghi bu, xin nghi phep nam ngay mai",
            "xin nghi phep nam ngay 21/01/2027",
            "xin nghi phep nam tu 11/01/2027 den 13/01/2027",
            "tu sang thu hai den chieu thu tu tuan sau",
            "mai nghi ca ngay",
            "nghi ca sang va chieu mai",
            "nghỉ 11-12/01/2027",
            "nghỉ từ 11 đến 12/01/2027",
            "nghỉ từ 11/01 - 13/01/2027",
            "nghi phep nam ngay 21/01/2027 vi sang do con thi",
            "nghỉ phép năm ngày 21/01/2027 để thi 2 tiếng Anh",
            "nghỉ 5 ngày từ 11/01/2027",
            "nghi 2 ngay tu 11/01/2027",
            "chao buoi sang, toi xin nghi ngay 22/01/2027",
            "Tôi báo trước 2 tiếng, xin nghỉ ngày 21/01/2027",
            "phép năm",
            "giờ tôi xin nghỉ ngày 21/01/2027",
            "nghỉ phép năm 3 ngày từ thứ hai tuần sau",
            "xin nghỉ từ 10 đến 15 tháng 1",
            "nghi le tu 1 den 3 thang 2",
            "lap don nghi khong luong thu 6 nay",
            "con toi om, xin nghi ngay mai",
            "nghỉ ngày 11 tháng 1 đến 13 tháng 1",
            "Tạo đơn nghỉ tuần sau",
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

    def ask(self, text, *earlier, tool="prepare_leave_request", port=None):
        llm = FakeLlmClient(replies=[{"tool_call": {"name": tool, "arguments": {
            "leave_type_name": "Phép năm", "date_from": "2027-01-22", "date_to": "2027-01-22"},
            "call_id": "c1"}}, "Không trùng."])
        env = FakeEnv()
        port = port or FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "day", True, id=1)])
        loop = ToolLoop(llm, self.registry, fake_context(env, TODAY, leave=port), OdooCallLog(env))
        return loop.run(text, ChatContext(messages=tuple({"role": "user", "content": said} for said in earlier)))

    def test_no_card_and_a_link_to_the_form(self):
        result = self.ask("Sáng thứ Sáu 22/01/2027 tôi xin nghỉ phép năm nửa ngày")
        self.assertEqual(result["answer"], PARTIAL_DAY_REPLY)
        self.assertIn("(/odoo/time-off)", result["answer"])
        self.assertIsNone(result["pending_action"])
        self.assertEqual(self.ran, [])
        self.assertEqual(result["tool_calls"][0]["error_code"], "PARTIAL_DAY_NOT_SUPPORTED")

    def test_half_of_a_holiday_is_not_a_partial_day(self):  # HTA-72
        port = FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "day", True, id=1)], days=0.0)
        self.ask("Sáng 22/01/2027 tôi xin nghỉ phép năm", port=port)
        self.assertEqual(self.ran, ["card"])  # công cụ này báo được nghỉ sẵn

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
