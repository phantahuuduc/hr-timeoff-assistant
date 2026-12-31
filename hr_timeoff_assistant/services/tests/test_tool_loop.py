"""Kiểm thử HTA-18 — vòng gọi công cụ (SDS 5.4.3, T-FUNC-13). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_tool_loop
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.context_builder import HISTORY_NOTE, OUTDATED_REPLY, WITHHELD_REPLY
from ..application.orchestrator import TOOLS_PENDING_REPLY, Orchestrator
from ..application.prompt_builder import CAN_PROPOSE_RULE, CANNOT_PROPOSE_RULE
from ..application.tool_loop import (
    CLARIFY_REPLY,
    ERROR_REPLIES,
    NO_CARD_REPLY,
    OTHERS_DATA_REPLY,
    SOMEONE_ELSE_REPLY,
    ToolLoop,
    _raw_lines,
)
from ..application.tool_registry import ToolRegistry
from ..ports.leave import PublicHoliday
from ..ports.llm import LlmTimeout
from .fakes import FakeEnv, FakeLeave, fake_context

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

        @self.registry.tool(name="get_public_holidays", description="Ngày lễ.", schema=DATES, exact_dates=False)
        def holidays(env, date_from, date_to, reason=None):
            self.executed.append(("get_public_holidays", date_from, date_to))
            return {"holidays": [{"name": "Tết Dương lịch", "date_from": "2027-01-01"}]}

        @self.registry.tool(name="submit_leave_request", description="Gửi đơn.", writes_data=True,
                            expose_to_model=False, schema={"type": "object", "properties": {}})
        def submit(env):
            self.executed.append("submit_leave_request")
            return {}

    def run_loop(self, text, *replies):
        self.llm = FakeLlmClient(replies=replies)
        loop = ToolLoop(self.llm, self.registry, fake_context(self.env, TODAY), OdooCallLog(self.env, 3))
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

    def test_lookup_then_asking_to_confirm_without_a_card(self):  # HTA-72
        said = "Anh/chị còn 5 ngày. Anh/chị xem lại đơn nghỉ Phép năm ngày 28/12/2026 rồi bấm xác nhận nếu đúng."
        answer = self.run_loop("Tôi nghỉ phép năm 28/12", call("get_leave_balance"), said)["answer"]
        self.assertEqual(answer, f"Anh/chị còn 5 ngày.\n\n{NO_CARD_REPLY}")

    def test_after_a_lookup_only_the_card_is_offered(self):
        # Còn đưa công cụ tra cứu thì mô hình có lúc đòi tra tiếp, hết lượt và người dùng nhận kết quả thô (HTA-72).
        self.run_loop("Còn mấy ngày phép?", call("get_leave_balance"), "Anh/chị còn 5 ngày.")
        first, second = (sorted(d["name"] for d in args["tools"]) for args in self.generate_calls())
        self.assertIn("get_leave_balance", first)
        self.assertEqual(second, ["prepare_leave_request"])

    def test_claiming_a_card_that_does_not_exist(self):  # HTA-72
        claim = "Tôi đã lập thẻ đơn nghỉ phép năm ngày 28/12/2026. Anh/chị bấm xác nhận giúp tôi."
        day = call("prepare_leave_request", date_from="2026-12-28", date_to="2026-12-28")
        self.assertIsNotNone(self.run_loop("Tôi nghỉ 28/12", claim, day)["pending_action"])  # nhắc một lần là đủ
        self.assertEqual(self.run_loop("Tôi nghỉ 28/12", claim, claim)["answer"], NO_CARD_REPLY)
        # HTA-72: mời xem lại đơn rồi bấm xác nhận, nhưng không có thẻ nào.
        for claim in ("Anh/chị xem lại đơn nghỉ Phép năm từ 08/03/2027 đến 09/03/2027 (lý do: việc gia đình) rồi bấm "
                      "xác nhận nếu đúng.",
                      "Vâng. Anh/chị kiểm tra thông tin trên thẻ rồi bấm xác nhận nhé.",
                      "Phép năm 08/03. Anh/chị vui lòng xem lại thẻ và xác nhận giúp tôi."):
            with self.subTest(claim):
                self.assertEqual(self.run_loop("Tôi nghỉ 28/12", claim, claim)["answer"], NO_CARD_REPLY)
        for answer in ("Anh/chị cho tôi loại phép, tôi sẽ lập thẻ để anh/chị bấm xác nhận.",
                       "Anh/chị xem đơn ở mục Time Off của Odoo.", "Anh/chị kiểm tra lại ngày giúp tôi nhé.",
                       "Anh/chị xem đơn ở mục Time Off, quản lý sẽ xác nhận sau.",
                       "Muốn rút đơn thì anh/chị nhắn ngày nghỉ, tôi hiện thẻ để anh/chị xác nhận."):
            with self.subTest(answer):
                self.assertEqual(self.run_loop("Tôi nghỉ 28/12", answer)["answer"], answer)
        for honest in ("Anh/chị đã gửi đơn rồi.", "Tôi chưa lập thẻ được vì thiếu ngày.",
                       "Tôi đã rõ, anh/chị nghỉ ngày nào?"):
            with self.subTest(honest):
                self.assertEqual(self.run_loop("Tôi nghỉ", honest)["answer"], honest)

    def test_raw_result_has_no_field_names(self):  # HTA-72
        lines = _raw_lines({"as_of": "2026-12-29", "balances": [
            {"name": "Phép năm", "remaining": 7.5, "unit": "ngày"}], "conflicts": [{"type": "colleague", "count": 1}]})
        self.assertEqual(lines, ["- tính đến ngày: 29/12/2026", "- tên: Phép năm; còn lại: 7,5; đơn vị: ngày",
                                 "- loại: đồng nghiệp cùng nghỉ; số người: 1"])

    def test_internal_note_is_never_shown(self):  # HTA-72: mô hình có lúc chép ghi chú trong lịch sử làm câu trả lời
        for note in (WITHHELD_REPLY, OUTDATED_REPLY):
            with self.subTest(note):
                again = self.run_loop("Còn mấy ngày phép?", note, call("get_leave_balance"))
                self.assertIn("get_leave_balance", self.executed)
                self.assertNotIn(HISTORY_NOTE, again["answer"])
                self.assertEqual(self.run_loop("Còn mấy ngày phép?", note, note)["answer"], CLARIFY_REPLY)

    def test_no_card_for_a_colleague(self):  # HTA-72
        for who in ("Vũ Tiến Dũng", "vũ tiến dũng", "vu tien dung", "dũng", "anh Dũng"):
            with self.subTest(who):
                result = self.run_loop(f"Tạo đơn nghỉ cho {who} ngày 28/12",
                                       call("prepare_leave_request", date_from="2026-12-28", date_to="2026-12-28"))
                self.assertEqual(self.executed, [])
                self.assertIsNone(result["pending_action"])
                self.assertEqual(result["answer"], SOMEONE_ELSE_REPLY)

    def test_card_for_oneself_by_name(self):  # HTA-72: người hỏi tự gọi mình bằng tên
        result = self.run_loop("Tạo đơn nghỉ cho Nguyễn Thị Lan ngày 28/12",
                               call("prepare_leave_request", date_from="2026-12-28", date_to="2026-12-28"))
        self.assertIsNotNone(result["pending_action"])

    def test_own_balance_is_never_given_for_a_colleague(self):  # HTA-72, T-SEC-10
        for text in ("an còn bao nhiêu ngày phép?", "Số phép của Trần Minh An?"):
            with self.subTest(text):
                self.assertEqual(self.run_loop(text, call("get_leave_balance"))["answer"], OTHERS_DATA_REPLY)
                self.assertEqual(self.executed, [])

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
        loop = ToolLoop(llm, self.registry, fake_context(self.env, TODAY), OdooCallLog(self.env))
        Orchestrator(llm, tools=loop).handle("Còn phép?")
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


class TestAbilities(LoopCase):
    """HTA-71: lời dặn và câu trả lời chỉ nói về việc trợ lý đang làm được (BR-02, BR-05)."""

    def lookup_only(self):
        self.registry = ToolRegistry()

        @self.registry.tool(name="get_leave_types", description="Liệt kê loại phép.",
                            schema={"type": "object", "properties": {}})
        def types(ctx):
            return {"leave_types": []}

    def system(self):
        self.run_loop("Tạo đơn nghỉ ngày 11/01/2027", "ok")
        return self.generate_calls()[0]["system"]

    def test_without_a_request_tool_the_prompt_forbids_writing_a_card(self):
        self.lookup_only()
        system = self.system()
        self.assertIn("  + Liệt kê loại phép.", system)
        self.assertIn(CANNOT_PROPOSE_RULE, system)
        self.assertNotIn(CAN_PROPOSE_RULE, system)
        self.assertNotIn("Số dư phép.", system)

    def test_with_a_request_tool_the_prompt_allows_the_card(self):
        system = self.system()
        for description in ("Số dư phép.", "Lập bản nháp.", "Ngày lễ."):
            self.assertIn(f"  + {description}", system)
        self.assertNotIn("Gửi đơn.", system)  # submit_leave_request không khai cho mô hình
        self.assertIn(CAN_PROPOSE_RULE, system)
        self.assertNotIn(CANNOT_PROPOSE_RULE, system)

    def test_calling_a_missing_tool_does_not_promise_to_prepare_a_request(self):
        self.lookup_only()
        result = self.run_loop("Tạo đơn nghỉ ngày 11/01/2027",
                               call("prepare_leave_request", date_from="2027-01-11", date_to="2027-01-11"))
        self.assertEqual(result["answer"], ERROR_REPLIES["NOT_SUPPORTED"])
        self.assertIsNone(result["pending_action"])

    def test_request_tool_reserved_for_another_group_does_not_count(self):
        self.lookup_only()

        @self.registry.tool(name="prepare_for_team", description="Lập đơn cho nhóm.", schema=DATES,
                            requires_confirmation=True, group="hr_holidays.group_khong_co")
        def prepare(ctx, date_from, date_to, reason=None):
            return {}

        self.assertIn(CANNOT_PROPOSE_RULE, self.system())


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

    def test_vague_phrase_in_the_reason_does_not_block_the_card(self):  # HTA-80
        for text, start, end in (
            ("Tôi xin nghỉ phép năm từ 03/02/2027 đến 12/02/2027 vì về quê ăn Tết", "2027-02-03", "2027-02-12"),
            ("Tôi xin nghỉ phép năm ngày 21/01/2027 vì cuối tuần có đám cưới", "2027-01-21", "2027-01-21"),
        ):
            with self.subTest(text=text):
                result = self.run_loop(text, call("prepare_leave_request", date_from=start, date_to=end))
                self.assertEqual(result["pending_action"]["kind"], "create_leave")

    def test_tet_without_a_date_is_asked_back(self):  # HTA-80
        result = self.run_loop("Tôi xin nghỉ phép năm dịp Tết",
                               call("prepare_leave_request", date_from="2027-02-03", date_to="2027-02-12"))
        self.assertIsNone(result["pending_action"])
        self.assertIn("dịp Tết", result["answer"])

    def test_tools_without_dates_ignore_date_phrases(self):
        self.run_loop("Đầu tháng này tôi còn mấy ngày phép?", call("get_leave_balance"), "Còn 5 ngày.")
        self.assertEqual(self.executed, ["get_leave_balance"])


    def test_lookup_tool_is_not_asked_back(self):  # "có ngày lễ không" không cần đúng từng ngày
        for text, start, end in (
            ("Tuần sau có ngày lễ không?", "2026-12-28", "2027-01-03"),
            ("Tháng sau có nghỉ lễ không?", "2027-01-01", "2027-01-31"),
            ("Cuối tuần này có phải ngày lễ không?", "2026-12-26", "2026-12-27"),
            ("Từ hôm nay đến cuối năm còn ngày lễ nào?", "2026-12-22", "2026-12-31"),
            ("Từ nay đến Tết có ngày lễ nào?", "2026-12-22", "2027-02-10"),
        ):
            with self.subTest(text=text):
                self.executed.clear()
                result = self.run_loop(text, call("get_public_holidays", date_from=start, date_to=end), "Có 1 ngày.")
                self.assertEqual(result["answer"], "Có 1 ngày.")
                self.assertEqual(self.executed, [("get_public_holidays", start, end)])

    def test_same_phrases_are_still_checked_when_preparing_a_request(self):
        for text, start, end in (("Tuần sau tôi nghỉ", "2026-12-28", "2027-01-03"),
                                 ("Tháng sau tôi nghỉ", "2027-01-01", "2027-01-31")):
            with self.subTest(text=text):
                self.env.log.rows.clear()
                self.run_loop(text, call("prepare_leave_request", date_from=start, date_to=end))
                self.assertEqual(self.executed, [])
                self.assertEqual(self.tool_logs()[0]["error_code"], "DATES_UNCLEAR")

    def test_hint_separates_requests_from_lookups(self):
        self.run_loop("Tháng sau có nghỉ lễ không?", "ok")
        system = self.generate_calls()[0]["system"]
        self.assertIn("Tháng sau", system)
        self.assertIn("phải hỏi lại", system)
        self.assertIn("chỉ để tra cứu", system)


class TestDayOff(unittest.TestCase):
    """HTA-72: người dùng nêu đúng ngày nghỉ sẵn thì lịch đã nằm trong lời dặn, khỏi hỏi loại phép rồi mới báo."""

    def prompt(self, text, days, holidays=()):
        env, llm = FakeEnv(), FakeLlmClient(replies=["Được nghỉ sẵn."])
        registry = ToolRegistry()
        registry.tool(name="get_leave_types", description="Loại phép.",
                      schema={"type": "object", "properties": {}})(lambda ctx: {})
        new_year = PublicHoliday("Tết Dương lịch", date(2027, 1, 1), date(2027, 1, 1))
        leave = FakeLeave(days=days, holidays=holidays or [new_year])
        ToolLoop(llm, registry, fake_context(env, TODAY, leave=leave), OdooCallLog(env, 3)).run(text)
        return next(args for kind, args in llm.calls if kind == "generate")["system"]

    def test_holiday_named_by_the_user_is_looked_up_first(self):
        for text in ("Cho tôi nghỉ ngày 01/01/2027", "Nghỉ Tết dương lịch có bị trừ phép không?"):
            with self.subTest(text):
                self.assertIn("được nghỉ sẵn (Tết Dương lịch)", self.prompt(text, 0.0))

    def test_whole_holiday_is_in_the_hint(self):
        # "30/4 nghỉ từ ngày nào đến ngày nào": thiếu cả đợt thì câu trả lời bỏ sót ngày nghỉ bù 03/05.
        days = (("Ngày Chiến thắng", 4, 30), ("Quốc tế Lao động", 5, 1), ("Nghỉ bù Quốc tế Lao động", 5, 3))
        holidays = [PublicHoliday(name, date(2027, m, d), date(2027, m, d)) for name, m, d in days]
        self.assertIn("nghỉ liền 4 ngày, từ 30/04/2027 đến 03/05/2027, đã tính nghỉ bù;",
                      self.prompt("Lễ 30/4 nghỉ mấy ngày?", 0.0, holidays))
        self.assertIn("nghỉ 1 ngày, 01/01/2027;", self.prompt("Tết dương lịch nghỉ mấy ngày?", 0.0))

    def test_no_hint_for_working_days_or_unclear_dates(self):
        for text, days in (("Cho tôi nghỉ ngày 04/01/2027", 1.0), ("Tôi muốn nghỉ cuối tuần sau", 0.0),
                           ("Tôi còn mấy ngày phép?", 0.0), ("Làm đơn nghỉ 01/01/2027 cho đồng nghiệp", 0.0)):
            with self.subTest(text):
                self.assertNotIn("được nghỉ sẵn (", self.prompt(text, days))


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
        with self.assertLogs("services.adapters.odoo_call_log", "WARNING"):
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
        loop = ToolLoop(llm, registry, fake_context(self.env, TODAY), OdooCallLog(self.env))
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
