"""Kiểm thử HTA-18 — vòng gọi công cụ (SDS 5.4.3, T-FUNC-13). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_tool_loop
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..llm_client import FakeLlmClient, LlmTimeout
from ..log_service import LogService
from ..orchestrator import TOOLS_PENDING_REPLY, Orchestrator
from ..tool_loop import CLARIFY_REPLY, ERROR_REPLIES, ToolLoop
from ..tool_registry import ToolRegistry
from .fake_env import FakeEnv

TODAY = date(2026, 12, 22)  # thứ Ba
DATES = {
    "type": "object",
    "properties": {
        "date_from": {"type": "string", "format": "date"},
        "date_to": {"type": "string", "format": "date"},
        "reason": {"type": "string"},
    },
    "required": ["date_from", "date_to"],
}


def call(name, **arguments):
    return {"tool_call": {"name": name, "arguments": arguments, "call_id": "c1"}}


class LoopCase(unittest.TestCase):
    def setUp(self):
        self.env = FakeEnv()
        self.executed = []
        self.registry = ToolRegistry()

        @self.registry.tool(name="get_leave_balance", description="Số dư phép.",
                            schema={"type": "object", "properties": {"leave_type_name": {"type": "string"}}})
        def balance(env, leave_type_name=None):
            self.executed.append("get_leave_balance")
            return {"balances": [{"type": "Phép năm", "remaining": 5}], "employee_name": "Nguyễn Văn Bí Mật"}

        @self.registry.tool(name="prepare_leave_request", description="Lập bản nháp.", schema=DATES,
                            requires_confirmation=True)
        def prepare(env, date_from, date_to, reason=None):
            self.executed.append("prepare_leave_request")
            return {"answer": "Tôi đã lập sẵn đơn.", "pending_action": {"kind": "create_leave", "draft_id": 17}}

        @self.registry.tool(name="get_public_holidays", description="Ngày lễ.", schema=DATES,
                            check_dates=False)
        def holidays(env, date_from, date_to, reason=None):
            self.executed.append(("get_public_holidays", date_from, date_to))
            return {"holidays": [{"name": "Tết Dương lịch", "date_from": "2027-01-01", "date_to": "2027-01-01"}]}

        @self.registry.tool(name="submit_leave_request", description="Gửi đơn.", writes_data=True,
                            expose_to_model=False, schema={"type": "object", "properties": {}})
        def submit(env):
            self.executed.append("submit_leave_request")
            return {}

    def run_loop(self, text, *replies):
        self.llm = FakeLlmClient(replies=replies)
        loop = ToolLoop(self.llm, self.registry, self.env, LogService(self.env, 3), TODAY)
        return loop.run(text)

    def generate_calls(self):
        return [args for kind, args in self.llm.calls if kind == "generate"]

    def tool_logs(self):
        return [row for row in self.env.log.rows if row["kind"] == "tool"]


class TestHappyPath(LoopCase):
    def test_tool_result_goes_back_to_the_model(self):
        result = self.run_loop("Tôi còn mấy ngày phép?", call("get_leave_balance"), "Anh/chị còn 5 ngày phép năm.")
        self.assertEqual(result["answer"], "Anh/chị còn 5 ngày phép năm.")
        self.assertIsNone(result["pending_action"])
        self.assertEqual(self.executed, ["get_leave_balance"])
        first, second = self.generate_calls()
        self.assertEqual([m["role"] for m in second["messages"]], ["user", "assistant", "tool"])
        self.assertEqual(second["messages"][1]["tool_call"]["name"], "get_leave_balance")
        payload = json.loads(second["messages"][2]["content"])
        self.assertEqual(payload["balances"][0]["remaining"], 5)

    def test_personal_fields_never_reach_the_prompt(self):
        self.run_loop("Tôi còn mấy ngày phép?", call("get_leave_balance"), "Còn 5 ngày.")
        self.assertNotIn("Bí Mật", json.dumps(self.generate_calls(), ensure_ascii=False, default=str))

    def test_text_without_tool_call_is_returned(self):
        self.assertEqual(self.run_loop("Tôi muốn nghỉ", "Anh/chị muốn nghỉ ngày nào?")["answer"],
                         "Anh/chị muốn nghỉ ngày nào?")

    def test_empty_model_reply_becomes_a_question(self):
        self.assertEqual(self.run_loop("Tôi muốn nghỉ", "  ")["answer"], CLARIFY_REPLY)

    def test_tokens_are_summed(self):
        first = call("get_leave_balance") | {"token_in": 100, "token_out": 10}
        result = self.run_loop("Còn mấy ngày phép?", first, {"text": "Còn 5.", "token_in": 150, "token_out": 20})
        self.assertEqual((result["token_in"], result["token_out"]), (250, 30))


class TestCallLimit(LoopCase):
    """Tối đa ba lượt gọi mô hình cho một tin nhắn: một lượt phân loại, hai lượt ở vòng này."""

    def test_model_that_never_stops_calling_tools(self):
        result = self.run_loop("Còn mấy ngày phép?", *[call("get_leave_balance")] * 5)
        self.assertEqual(len(self.generate_calls()), 2)
        self.assertEqual(self.executed, ["get_leave_balance"])  # lời gọi thứ hai không chạy
        self.assertIn("Phép năm", result["answer"])  # trả kết quả thô đã có
        self.assertNotIn("Bí Mật", result["answer"])

    def test_whole_turn_uses_at_most_three_model_calls(self):
        llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=[call("get_leave_balance")] * 5)
        Orchestrator(llm, tools=ToolLoop(llm, self.registry, self.env, LogService(self.env), TODAY)).handle("Còn phép?")
        self.assertEqual([kind for kind, _ in llm.calls], ["classify", "generate", "generate"])


class TestInvalidArguments(LoopCase):
    def test_model_gets_one_chance_to_fix(self):
        result = self.run_loop("Tôi nghỉ 28/12", call("prepare_leave_request", date_from="28/12"),
                               call("prepare_leave_request", date_from="2026-12-28", date_to="2026-12-28"))
        self.assertEqual(result["pending_action"]["draft_id"], 17)
        self.assertIn("date_to", self.generate_calls()[1]["messages"][-1]["content"])
        self.assertEqual([(r["success"], r["error_code"]) for r in self.tool_logs()],
                         [(False, "INVALID_ARGUMENTS"), (True, None)])

    def test_still_wrong_asks_the_user(self):
        bad = call("prepare_leave_request", date_from="mai")
        self.assertEqual(self.run_loop("Tôi muốn nghỉ", bad, bad, bad)["answer"], CLARIFY_REPLY)
        self.assertEqual(len(self.generate_calls()), 2)
        self.assertEqual(self.executed, [])

    def test_fixed_on_second_try_without_budget_left_returns_raw_result(self):
        result = self.run_loop("Còn mấy ngày phép?", call("get_leave_balance", nam=2026), call("get_leave_balance"))
        self.assertEqual(self.executed, ["get_leave_balance"])
        self.assertIn("Phép năm", result["answer"])


class TestConfirmation(LoopCase):
    def test_pending_action_stops_the_loop(self):
        result = self.run_loop("Xin nghỉ 28/12", call("prepare_leave_request", date_from="2026-12-28",
                                                      date_to="2026-12-28"), "không được gọi tới")
        self.assertEqual(result["answer"], "Tôi đã lập sẵn đơn.")
        self.assertEqual(result["pending_action"], {"kind": "create_leave", "draft_id": 17})
        self.assertEqual(len(self.generate_calls()), 1)

    def test_model_cannot_submit_by_itself(self):  # T-FUNC-13
        result = self.run_loop("Gửi đơn luôn đi", call("submit_leave_request"))
        self.assertNotIn("submit_leave_request", [t["name"] for t in self.generate_calls()[0]["tools"]])
        self.assertEqual(self.executed, [])
        self.assertEqual(result["answer"], ERROR_REPLIES["TOOL_NOT_ALLOWED"])
        self.assertEqual(self.tool_logs()[0]["error_code"], "TOOL_NOT_ALLOWED")


class TestDates(LoopCase):
    def test_hint_is_in_the_system_prompt(self):
        self.run_loop("Tôi nghỉ thứ hai tuần sau", "ok")
        system = self.generate_calls()[0]["system"]
        self.assertIn("2026-12-22", system)
        self.assertIn("2026-12-28", system)

    def test_wrong_date_from_the_model_is_not_executed(self):
        result = self.run_loop("Tôi nghỉ thứ hai tuần sau",
                               call("prepare_leave_request", date_from="2026-12-29", date_to="2026-12-29"))
        self.assertEqual(self.executed, [])
        self.assertIn("28/12/2026", result["answer"])
        self.assertEqual(self.tool_logs()[0]["error_code"], "DATES_UNCLEAR")

    def test_ambiguous_phrase_is_asked_back(self):
        result = self.run_loop("Tôi muốn nghỉ đầu tháng",
                               call("prepare_leave_request", date_from="2027-01-01", date_to="2027-01-01"))
        self.assertEqual(self.executed, [])
        self.assertIn("đầu tháng", result["answer"])

    def test_lookup_tool_is_not_asked_back(self):
        # "Tuần sau" chuẩn hóa thành 28/12–01/01; mô hình tra tới Chủ nhật 03/01 vẫn đúng ý.
        for text, arguments in [
            ("Tuần sau có ngày lễ không?", {"date_from": "2026-12-28", "date_to": "2027-01-03"}),
            ("Tháng sau có ngày lễ nào?", {"date_from": "2027-01-01", "date_to": "2027-01-31"}),
            ("Cuối tuần này có lễ không?", {"date_from": "2026-12-26", "date_to": "2026-12-27"}),
            ("Từ nay đến Tết có ngày lễ nào?", {"date_from": "2026-12-22", "date_to": "2027-02-17"}),
        ]:
            self.executed = []
            result = self.run_loop(text, call("get_public_holidays", **arguments), "Có Tết Dương lịch 01/01.")
            expected = [("get_public_holidays", arguments["date_from"], arguments["date_to"])]
            self.assertEqual(self.executed, expected, text)
            self.assertEqual(result["answer"], "Có Tết Dương lịch 01/01.", text)

    def test_leave_request_still_checks_dates(self):
        # Cùng câu "tuần sau" nhưng lập đơn thì vẫn phải hỏi lại khi ngày không khớp.
        result = self.run_loop("Tôi nghỉ cả tuần sau",
                               call("prepare_leave_request", date_from="2026-12-28", date_to="2027-01-03"))
        self.assertEqual(self.executed, [])
        self.assertIn("01/01/2027", result["answer"])

    def test_tools_without_dates_ignore_date_phrases(self):
        self.run_loop("Đầu tháng này tôi còn mấy ngày phép?", call("get_leave_balance"), "Còn 5 ngày.")
        self.assertEqual(self.executed, ["get_leave_balance"])


class TestLogging(LoopCase):
    def test_every_call_is_logged_without_free_text(self):
        self.run_loop("Xin nghỉ 28/12 vì đi khám bệnh",
                      call("prepare_leave_request", date_from="2026-12-28", date_to="2026-12-28",
                           reason="đi khám bệnh"))
        [row] = self.tool_logs()
        self.assertEqual((row["user_id"], row["conversation_id"], row["operation"], row["success"]),
                         (7, 3, "prepare_leave_request", True))
        self.assertEqual(row["arguments"]["date_from"], "2026-12-28")
        self.assertNotIn("khám bệnh", json.dumps(self.env.log.rows, ensure_ascii=False))

    def test_null_and_unknown_arguments_are_not_logged(self):
        self.run_loop("Còn phép?", call("get_leave_balance", leave_type_name=None, ghi_chu="riêng tư"), "ok")
        self.assertEqual(self.tool_logs()[0]["arguments"], {})

    def test_made_up_tool_name_is_not_stored(self):
        self.run_loop("abc", call("Nguyễn Văn A nghỉ ốm"))
        self.assertEqual(self.tool_logs()[0]["operation"], "unknown_tool")

    def test_model_calls_are_logged_with_tokens(self):
        self.run_loop("Còn phép?", {"text": "Còn.", "token_in": 9, "token_out": 1})
        [row] = [r for r in self.env.log.rows if r["kind"] == "llm"]
        self.assertEqual((row["operation"], row["token_in"], row["token_out"]), ("generate", 9, 1))

    def test_log_failure_does_not_break_the_answer(self):
        self.env = FakeEnv(log_error=RuntimeError("đầy đĩa"))
        with self.assertLogs("services.log_service", "WARNING"):
            result = self.run_loop("Còn phép?", call("get_leave_balance"), "Còn 5 ngày.")
        self.assertEqual(result["answer"], "Còn 5 ngày.")

    def test_provider_error_is_logged_then_raised(self):
        with self.assertRaises(LlmTimeout):
            self.run_loop("Còn phép?", LlmTimeout("chậm"), LlmTimeout("chậm"))
        self.assertEqual(self.env.log.rows[-1]["kind"], "provider_error")
        self.assertEqual(self.env.log.rows[-1]["error_code"], "PROVIDER_TIMEOUT")


class TestOrchestratorWiring(LoopCase):
    def handle(self, registry, *replies):
        llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=replies)
        loop = ToolLoop(llm, registry, self.env, LogService(self.env), TODAY)
        return Orchestrator(llm, tools=loop).handle("Tôi còn mấy ngày phép?"), llm

    def test_data_action_uses_the_loop(self):
        result, _ = self.handle(self.registry, call("get_leave_balance"), "Còn 5 ngày.")
        self.assertEqual(result["answer"], "Còn 5 ngày.")
        self.assertEqual([t["name"] for t in result["tool_calls"]], ["get_leave_balance"])

    def test_no_registered_tool_keeps_the_placeholder(self):
        # Nguyên tắc 4: chưa có công cụ thì không gọi mô hình để nó tự bịa số liệu.
        result, llm = self.handle(ToolRegistry(), "Anh/chị còn 99 ngày.")
        self.assertEqual(result["answer"], TOOLS_PENDING_REPLY)
        self.assertEqual([kind for kind, _ in llm.calls], ["classify"])


if __name__ == "__main__":
    unittest.main()
