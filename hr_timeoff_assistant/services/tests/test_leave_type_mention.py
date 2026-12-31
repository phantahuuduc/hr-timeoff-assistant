"""Kiểm thử HTA-81: mô hình không được tự chọn loại phép thay người dùng (T-FUNC-03; BR-02, BR-06).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_leave_type_mention
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.context_builder import ChatContext
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.leave_request import LeaveCalculatorError
from ..domain.leave_type_mention import asks_for_a_request, leave_type_was_said
from ..ports.leave import LeaveTypeInfo
from .fakes import FakeEnv, FakeLeave, fake_context

ANNUAL = LeaveTypeInfo("Nghỉ phép năm", "day", True, id=1)
UNPAID = LeaveTypeInfo("Unpaid", "day", False, id=2)


class TestLeaveTypeWasSaid(unittest.TestCase):
    def test_said_in_other_words(self):
        for name, text in (
            ("Nghỉ phép năm", "Tôi xin nghỉ PHÉP NĂM ngày 11/01/2027"),
            ("Paid Time Off", "tao don nghi phep nam ngay mai"),
            ("Unpaid", "Cho tôi nghỉ không lương thứ Hai"),
            ("Nghỉ ốm", "Tôi bị ốm, xin nghỉ hôm nay"),
            ("Compensatory Days", "Tôi muốn nghỉ bù"),
            ("Nghỉ việc riêng có hưởng lương", "xin nghỉ việc riêng có hưởng lương"),
            ("Nghỉ việc riêng", "xin nghỉ hai ngày việc riêng"),
            ("Phép năm đặc biệt", "phép năm"),
        ):
            with self.subTest(name=name, text=text):
                self.assertTrue(leave_type_was_said(name, [text]))

    def test_not_said(self):
        for name, text in (
            ("Unpaid", "Tôi xin nghỉ phép năm ngày 11/01/2027"),
            ("Unpaid", "Tôi xin nghỉ ngày 11/01/2027"),
            ("Paid Time Off", "Cho tôi nghỉ unpaid time off"),
            ("Nghỉ năm", "Tôi xin nghỉ ngày 11/01 năm 2027"),
            ("Nghỉ phép", "Tôi muốn nghỉ"),
            ("Nghỉ ốm", "hôm nay tôi xin nghỉ"),
            ("Nghỉ ngày", ""),
        ):
            with self.subTest(name=name, text=text):
                self.assertFalse(leave_type_was_said(name, [text]))

    def test_latest_choice_wins(self):
        said = ["thôi dùng phép năm", "tôi xin nghỉ không lương"]  # mới trước
        self.assertTrue(leave_type_was_said("Nghỉ phép năm", said))
        self.assertFalse(leave_type_was_said("Nghỉ không lương", said))
        said = ["nghỉ việc riêng nhé", "phép năm"]
        self.assertFalse(leave_type_was_said("Nghỉ phép năm", said, ["Nghỉ phép năm", "Nghỉ việc riêng"]))

    def test_an_earlier_lookup_is_not_a_choice(self):  # HTA-72: Đức test 30/12
        request = "Cho tôi xin nghỉ từ 11/01/2027 đến 12/01/2027"
        for asked in ("Tôi còn bao nhiêu ngày phép năm?", "Cho tôi hỏi số dư phép năm",
                      "Tôi đã dùng mấy ngày phép năm?", "Quy định về phép năm là gì?",
                      "Phép năm chưa dùng hết có chuyển sang năm sau không?"):
            with self.subTest(asked):
                self.assertFalse(leave_type_was_said("Phép năm", [request, asked]))
                self.assertTrue(leave_type_was_said("Phép năm", ["phép năm", request, asked]))
        for asked in ("Nghỉ cưới được mấy ngày?", "Nghỉ cưới có hưởng lương không?", "Nghỉ kết hôn thì sao?",
                      "Con kết hôn được nghỉ không", "Nghỉ kết hôn phải báo trước bao lâu?"):
            with self.subTest(asked):
                self.assertFalse(leave_type_was_said("Nghỉ kết hôn", [request, asked]))
        for asked in ("Tôi còn mấy ngày phép năm, cho tôi nghỉ tuần sau", "Dùng phép năm được không?", "phép năm",
                      "Phép năm được không?", "Tôi nghỉ phép năm ngày 25/01 được không?", "Nghỉ phép năm ngày mai nhé"):
            with self.subTest(asked):
                self.assertTrue(leave_type_was_said("Phép năm", [request, asked]))
        self.assertTrue(leave_type_was_said("Phép năm", ["Tôi còn mấy ngày phép năm, đủ thì xin nghỉ 11/01"]))

    def test_a_new_request_or_a_change(self):  # HTA-72
        for text in ("Cho tôi xin nghỉ ngày 13/01 vì việc gia đình", "Tạo đơn nghỉ 13/01", "tôi muốn nghỉ ngày 13/01",
                     "dang ky nghi 13/01"):
            with self.subTest(text):
                self.assertTrue(asks_for_a_request(text))
        for text in ("đổi sang 13/01", "kéo dài thêm 1 ngày", "à không, cho tôi nghỉ 13/01", "phép năm", "ngày 13/01",
                     "cho tôi nghỉ thêm ngày 13/01", "Tôi còn mấy ngày phép?"):
            with self.subTest(text):
                self.assertFalse(asks_for_a_request(text))

    def test_a_reason_is_not_a_new_choice(self):
        self.assertTrue(leave_type_was_said("Nghỉ phép năm", ["lý do con ốm", "ngày mai", "phép năm"]))


class TestToolLoop(unittest.TestCase):
    def setUp(self):
        self.ran = []
        self.env = FakeEnv()
        self.registry = ToolRegistry()
        dates = {"type": "string", "format": "date"}

        @self.registry.tool("prepare_leave_request", "Lập bản nháp.", {
            "type": "object", "required": ["leave_type_name", "date_from", "date_to"],
            "properties": {"leave_type_name": {"type": "string"}, "date_from": dates, "date_to": dates},
        }, requires_confirmation=True)
        def prepare(ctx, **arguments):
            self.ran.append(arguments["leave_type_name"])
            return {"answer": "Đã lập.", "pending_action": {"kind": "create_leave", "draft_id": 1}}

        @self.registry.tool("get_leave_balance", "Số dư.", {
            "type": "object", "properties": {"leave_type_name": {"type": "string"}}})
        def balance(ctx, leave_type_name=None):
            self.ran.append("get_leave_balance")
            return {"balances": []}

    def ask(self, text, name, *earlier, leave=None, tool="prepare_leave_request"):
        dates = {} if tool == "get_leave_balance" else {"date_from": "2027-01-11", "date_to": "2027-01-11"}
        llm = FakeLlmClient(replies=[{"tool_call": {"name": tool, "arguments": {
            "leave_type_name": name, **dates}, "call_id": "c1"}}, "Xong."])
        context = ChatContext(messages=tuple({"role": role, "content": said} for role, said in earlier))
        port = leave or FakeLeave(leave_types=[ANNUAL, UNPAID])
        loop = ToolLoop(llm, self.registry, fake_context(self.env, date(2026, 12, 22), leave=port),
                        OdooCallLog(self.env))
        return loop.run(text, context)

    def assertAsksForType(self, result, *names):
        self.assertIsNone(result["pending_action"])
        self.assertEqual(self.ran, [])
        self.assertEqual(result["tool_calls"][0]["error_code"], "LEAVE_TYPE_UNCLEAR")
        for name in names:
            self.assertIn(name, result["answer"])

    def test_unavailable_type_is_not_swapped_for_another(self):
        """Lỗi gốc: chưa được cấp phép năm, mô hình tự điền Unpaid."""
        result = self.ask("Xin nghỉ phép năm ngày 11/01/2027", "Unpaid", leave=FakeLeave(leave_types=[UNPAID]))
        self.assertAsksForType(result, "Unpaid")
        self.assertNotIn("Nghỉ phép năm", result["answer"])

    def test_type_never_mentioned(self):
        self.assertAsksForType(self.ask("Xin nghỉ ngày 11/01/2027", "Nghỉ phép năm"), "Nghỉ phép năm", "Unpaid")

    def test_suggestion_of_the_assistant_is_not_a_choice(self):
        result = self.ask("Ngày 11/01/2027", "Unpaid", ("user", "Tôi muốn nghỉ"),
                          ("assistant", "Anh/chị dùng Nghỉ phép năm hay Unpaid?"))
        self.assertAsksForType(result, "Unpaid")

    def test_type_said_now_or_earlier_makes_the_card(self):
        for text, earlier in (("Xin nghỉ phép năm ngày 11/01/2027", ()),
                              ("Ngày 11/01/2027", (("user", "Tôi muốn nghỉ phép năm"), ("assistant", "Ngày nào?")))):
            with self.subTest(text):
                self.ran.clear()
                self.assertEqual(self.ask(text, "Nghỉ phép năm", *earlier)["pending_action"]["draft_id"], 1)

    def test_lookups_are_left_alone(self):
        self.ask("Tôi còn mấy ngày?", "Nghỉ phép năm", tool="get_leave_balance")
        self.assertEqual(self.ran, ["get_leave_balance"])

    def test_business_errors_keep_their_message(self):
        result = self.ask("Xin nghỉ ngày 11/01/2027", "Unpaid",
                          leave=FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE")))
        self.assertEqual(result["tool_calls"][0]["error_code"], "NO_EMPLOYEE")
        self.assertIn("hồ sơ nhân viên", result["answer"])


if __name__ == "__main__":
    unittest.main()
