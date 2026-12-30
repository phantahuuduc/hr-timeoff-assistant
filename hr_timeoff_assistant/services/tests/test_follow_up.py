"""Kiểm thử HTA-72 — câu hỏi nối tiếp (SDS 5.6, T-CHAT-04, T-CHAT-05). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_follow_up
"""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from ..adapters.fake_llm import FakeLlmClient
from ..application.chat_service import ChatService
from ..application.context_builder import (
    MAX_CLASSIFY_MESSAGE_CHARS,
    MAX_MESSAGE_CHARS,
    MAX_TURNS,
    OUTDATED_REPLY,
    WITHHELD_REPLY,
    build_context,
)
from ..application.orchestrator import Orchestrator
from ..application.prompt_builder import HISTORY_RULE
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.date_normalizer import continue_dates, normalize_dates
from ..domain.leave_request import CARD_READY, CREATED, SUBMITTED, WITHDRAWN
from ..ports.call_log import CallLog
from ..ports.conversation import PastMessage
from ..ports.leave import LeaveTypeInfo
from .fakes import FakeLeave, MemoryConversations, fake_context

TODAY = date(2026, 12, 22)  # thứ Ba, hôm nay của fake_context
MON, TUE, WED = date(2026, 12, 28), date(2026, 12, 29), date(2026, 12, 30)


def user(text, on=TODAY):
    return PastMessage("user", text, on)


def bot(text, *tools):
    return PastMessage("assistant", text, TODAY, tools)


def public(name):
    return False


class TestContinueDates(unittest.TestCase):
    """Ngày đang nói tới sau nhiều câu, do Python tính chứ không để mô hình nhớ."""

    def spans(self, *texts):
        dates = None
        for text in texts:
            dates = continue_dates(dates, normalize_dates(text, TODAY), text)
        return dates

    def test_parts_of_a_request_given_over_several_messages(self):
        for texts, expected in (
            (("Tôi muốn nghỉ thứ hai tuần sau", "Phép năm"), (MON, MON)),
            (("Tôi muốn nghỉ thứ hai tuần sau", "đến thứ tư"), (MON, WED)),
            (("Tôi muốn nghỉ thứ hai tuần sau", "đến thứ tư", "phép năm nhé"), (MON, WED)),
            (("Tôi muốn nghỉ thứ hai tuần sau", "đến hết ngày 30/12"), (MON, WED)),
            (("Nghỉ từ 30/12", "tới 2/1"), (WED, date(2027, 1, 2))),
            (("Cho tôi nghỉ thứ hai tuần sau", "2 ngày"), (MON, TUE)),
            (("Cho tôi nghỉ thứ hai tuần sau", "phép năm 2 ngày"), (MON, TUE)),
            (("Cho tôi nghỉ thứ hai tuần sau", "con tôi ốm nên nghỉ 2 ngày"), (MON, TUE)),
            (("Tôi muốn nghỉ 2 ngày", "từ thứ hai tuần sau"), (MON, TUE)),
            (("Tôi muốn nghỉ 2 ngày", "phép năm", "từ thứ hai tuần sau"), (MON, TUE)),
            (("Nghỉ từ 28/12 đến 30/12", "à thôi 2 ngày"), (MON, TUE)),
        ):
            with self.subTest(texts):
                self.assertEqual(self.spans(*texts).span(), expected)

    def test_more_days_are_added_to_the_same_request(self):  # HTA-72
        for texts, expected in (
            (("Nghỉ phép năm ngày 28/12", "kéo dài thêm 1 ngày"), (MON, TUE)),
            (("Nghỉ phép năm ngày 28/12", "2 ngày nữa"), (MON, WED)),
            (("Nghỉ từ 28/12 đến 31/12", "nghỉ thêm 2 ngày nhé"), (MON, date(2027, 1, 4))),  # bỏ cuối tuần
        ):
            with self.subTest(texts):
                self.assertEqual(self.spans(*texts).span(), expected)

    def test_impossible_date_is_not_replaced_by_the_old_one(self):  # HTA-72
        self.assertTrue(self.spans("Nghỉ phép năm ngày 28/12", "đổi sang 29/02/2027").invalid)
        self.assertTrue(self.spans("Nghỉ 29/02/2027", "phép năm").invalid)
        fixed = self.spans("Nghỉ 29/02/2027", "phép năm", "28/12")
        self.assertEqual((fixed.span(), fixed.invalid), ((MON, MON), ()))

    def test_new_date_replaces_the_old_one(self):
        for texts, expected in (
            (("Nghỉ thứ hai tuần sau", "đổi sang thứ tư tuần sau"), (WED, WED)),
            (("Nghỉ thứ hai tuần sau", "tôi thứ tư tuần sau mới nghỉ"), (WED, WED)),  # "tôi" không phải "tới"
            (("Nghỉ thứ hai tuần sau", "từ 29/12 đến 30/12"), (TUE, WED)),
            (("Nghỉ thứ hai tuần sau", "đến 24/12"), (date(2026, 12, 24),) * 2),  # trước ngày bắt đầu: không ghép
        ):
            with self.subTest(texts):
                self.assertEqual(self.spans(*texts).span(), expected)

    def test_a_balance_is_not_a_length(self):
        self.assertEqual(self.spans("Nghỉ thứ hai tuần sau", "tôi còn 5 ngày phép đúng không").span(), (MON, MON))
        self.assertEqual(self.spans("Tôi còn 5 ngày phép à", "kiểm tra thứ hai tuần sau").span(), (MON, MON))

    def test_unclear_date_stays_unclear_until_answered(self):
        self.assertEqual(self.spans("Tôi nghỉ đầu tuần sau", "phép năm").ambiguous, ["đầu tuần sau"])
        dates = self.spans("Tôi nghỉ 2 ngày đầu tuần sau", "phép năm", "28/12")
        self.assertEqual((dates.span(), dates.ambiguous), ((MON, TUE), []))

    def test_reason_with_a_vague_phrase_keeps_the_earlier_dates(self):  # HTA-80
        first = "Nghỉ ngày 28/12/2026"
        for text in ("phép năm, về quê ăn Tết", "phép năm, lý do cuối tuần có việc"):
            with self.subTest(text=text):
                dates = self.spans(first, text)
                self.assertEqual((dates.span(), dates.ambiguous), ((date(2026, 12, 28), date(2026, 12, 28)), []))
        for text in ("đổi sang cuối tuần sau", "cuối tuần sau", "vì bận nên nghỉ cuối tuần sau", "đến Tết"):
            with self.subTest(text=text):
                self.assertTrue(self.spans(first, text).ambiguous)

    def test_hint_says_the_date_comes_from_an_earlier_message(self):
        self.assertIn("ở lượt trước", self.spans("Nghỉ thứ hai tuần sau", "phép năm").prompt_hint())
        self.assertNotIn("ở lượt trước", self.spans("Nghỉ thứ hai tuần sau", "đến thứ tư").prompt_hint())
        self.assertEqual(self.spans("Chào bạn", "phép năm").prompt_hint(), "")


class TestBuildContext(unittest.TestCase):
    def test_six_turns_in_full_and_older_ones_in_one_line(self):
        past = [m for i in range(9) for m in (user(f"câu {i}"), bot(f"đáp {i}"))]
        context = build_context(past, public)
        self.assertEqual([m["content"] for m in context.messages],
                         [c for i in range(9 - MAX_TURNS, 9) for c in (f"câu {i}", f"đáp {i}")])
        self.assertEqual(context.summary, 'Trước đó người dùng đã hỏi: "câu 0"; "câu 1"; "câu 2".')

    def test_question_without_reply_is_one_turn(self):
        # Lượt trước lỗi nhà cung cấp nên không có câu trả lời; "thử lại đi" vẫn cần biết câu đó.
        context = build_context([user("Tôi còn mấy ngày phép?"), user("thử lại đi")], public)
        self.assertEqual([m["role"] for m in context.messages], ["user", "user"])

    def test_personal_data_in_old_messages_is_masked(self):
        past = [user("Gọi tôi số 0912345678 hoặc a.nguyen@congty.vn"), bot("Vâng, 0912345678.")]
        past += [m for i in range(MAX_TURNS) for m in (user(f"câu {i}"), bot("đáp"))]
        for context in (build_context(past[:2], public), build_context(past, public)):  # nguyên văn, rồi tóm tắt
            sent = repr(context.messages) + context.summary
            self.assertIn("[đã ẩn]", sent)
            self.assertNotIn("0912345678", sent)
            self.assertNotIn("congty.vn", sent)

    def test_reply_from_a_private_tool_is_not_sent_again(self):
        past = [user("Ai đang nghỉ?"), bot("- Lê Thị Chi: ngày 22/12/2026", "get_team_absences")]
        context = build_context(past, lambda name: name == "get_team_absences")
        # Kể lại thành một lần gọi công cụ: mô hình bắt chước việc gọi, không chép câu chữ.
        call, result = context.messages[-2:]
        self.assertEqual((call["content"], result["role"], result["content"]), ("", "tool", WITHHELD_REPLY))
        self.assertEqual(call["tool_call"]["call_id"], result["call_id"])
        self.assertNotIn("Lê Thị Chi", context.for_classifier("thế còn tháng sau?"))

    def test_reply_with_live_figures_is_not_sent_again(self):
        # Gửi lại "còn 10 ngày" thì lần hỏi sau mô hình chép số đó, dù đơn vừa được duyệt.
        def live(name):
            return name == "get_leave_balance"

        past = [user("Còn mấy ngày phép?"), bot("Anh/chị còn 10 ngày.", "get_leave_balance")]
        context = build_context(past, public, live)
        # Kể lại thành một lần gọi công cụ: mô hình bắt chước việc gọi, không chép câu chữ.
        call, result = context.messages[-2:]
        self.assertEqual((call["content"], result["role"], result["content"]), ("", "tool", OUTDATED_REPLY))
        self.assertEqual(call["tool_call"]["call_id"], result["call_id"])
        self.assertNotIn("10 ngày", context.for_classifier("còn mấy ngày?"))
        # Tra số dư rồi mới lập đơn: câu trả lời hỏi loại phép là của bước lập đơn, phải giữ.
        past = [user("Tôi muốn nghỉ 28/12"), bot("Dùng loại phép nào?", "get_leave_balance", "prepare_leave_request")]
        self.assertEqual(build_context(past, public, live).messages[-1]["content"], "Dùng loại phép nào?")

    def test_a_sent_request_is_not_said_to_be_waiting(self):
        # Gửi lại "đơn đang chờ duyệt" thì hỏi số dư sau khi đơn được duyệt, mô hình vẫn nói đơn đang chờ.
        past = [user("Tạo đơn nghỉ 28/12"), bot(f"{SUBMITTED} [Mở đơn](/odoo/time-off/6)")]
        context = build_context(past, public)
        self.assertEqual(context.messages[-1]["content"], "Đã gửi đơn nghỉ. [Mở đơn](/odoo/time-off/6)")
        self.assertNotIn("chờ duyệt", context.for_classifier("còn mấy ngày?"))
        # Chữ của người dùng thì giữ nguyên.
        self.assertEqual(build_context([user(SUBMITTED)], public).messages[-1]["content"], SUBMITTED)

    def test_long_messages_are_cut(self):
        context = build_context([user("a" * 2000), bot("b" * 3000)], public)
        self.assertTrue(all(len(m["content"]) == MAX_MESSAGE_CHARS for m in context.messages))
        self.assertLess(len(context.for_classifier("c")), 2 * MAX_CLASSIFY_MESSAGE_CHARS + 120)

    def test_relative_date_is_read_from_the_day_it_was_said(self):
        context = build_context([user("Mai tôi nghỉ", on=TODAY - timedelta(days=1))], public)
        self.assertEqual(context.dates.span(), (TODAY, TODAY))

    def test_first_message_is_classified_as_is(self):
        self.assertEqual(build_context([], public).for_classifier("Tôi còn mấy ngày phép?"), "Tôi còn mấy ngày phép?")


class TestConversation(unittest.TestCase):
    """Ba lượt liên tiếp qua ChatService, cổng giả."""

    def setUp(self):
        self.ran = []
        self.card_answer = "Tôi đã lập sẵn đơn."
        self.leave = FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "day", True)])
        self.registry = ToolRegistry()
        schema = {"type": "object", "required": ["leave_type_name", "date_from", "date_to"], "properties": {
            "leave_type_name": {"type": "string"},
            "date_from": {"type": "string", "format": "date"}, "date_to": {"type": "string", "format": "date"}}}

        @self.registry.tool("prepare_leave_request", "Lập bản nháp.", schema, requires_confirmation=True)
        def prepare(ctx, **arguments):
            self.ran.append(arguments)
            return {"answer": self.card_answer, "pending_action": {"kind": "create_leave", "draft_id": 1}}

        class NullLog(CallLog):
            def record(self, *args, **kwargs):
                pass

        self.store = MemoryConversations()
        self.log = NullLog()

    def chat(self, *replies):
        self.llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=replies)
        return ChatService(self.store, lambda cid: Orchestrator(
            self.llm, tools=ToolLoop(self.llm, self.registry, fake_context(leave=self.leave), self.log)))

    @staticmethod
    def prepare(start, end):
        return {"tool_call": {"name": "prepare_leave_request", "arguments": {
            "leave_type_name": "Phép năm", "date_from": start.isoformat(), "date_to": end.isoformat()}}}

    def test_request_over_three_messages(self):
        chat = self.chat("Anh/chị dùng loại phép nào?", "Anh/chị nghỉ tới ngày nào?", self.prepare(MON, WED))
        cid = chat.send("Tôi muốn nghỉ thứ hai tuần sau")["conversation_id"]
        chat.send("Phép năm", cid)
        data = chat.send("đến thứ tư", cid)
        self.assertEqual(data["pending_action"]["draft_id"], 1)
        self.assertEqual([(a["date_from"], a["date_to"]) for a in self.ran], [("2026-12-28", "2026-12-30")])

        sent = [kwargs for kind, kwargs in self.llm.calls if kind == "generate"][-1]
        self.assertEqual([m["content"] for m in sent["messages"]], [
            "Tôi muốn nghỉ thứ hai tuần sau", "Anh/chị dùng loại phép nào?",
            "Phép năm", "Anh/chị nghỉ tới ngày nào?", "đến thứ tư"])
        self.assertIn(HISTORY_RULE, sent["system"])
        classified = [kwargs["text"] for kind, kwargs in self.llm.calls if kind == "classify"]
        self.assertEqual(classified[0], "Tôi muốn nghỉ thứ hai tuần sau")
        self.assertIn("Trợ lý: Anh/chị dùng loại phép nào?", classified[1])
        self.assertTrue(classified[1].endswith("Câu cần phân loại:\nPhép năm"))

    def test_type_of_a_finished_request_is_not_reused(self):  # HTA-72: thấy khi test liền một phiên
        for notice in (SUBMITTED, CREATED, WITHDRAWN):
            with self.subTest(notice):
                self.ran.clear()
                chat = self.chat(self.prepare(MON, MON), self.prepare(WED, WED), self.prepare(WED, WED))
                cid = chat.send("Cho tôi nghỉ phép năm ngày 28/12/2026")["conversation_id"]
                self.store.add_notice(cid, f"{notice} [Mở đơn](/odoo/time-off/6)")
                data = chat.send("Cho tôi xin nghỉ ngày 30/12/2026 vì việc gia đình", cid)
                self.assertIsNone(data["pending_action"])
                self.assertIn("chưa rõ anh/chị muốn dùng loại phép nào", data["answer"])
                self.assertIsNotNone(chat.send("phép năm", cid)["pending_action"])
                self.assertEqual([a["date_from"] for a in self.ran], ["2026-12-28", "2026-12-30"])

    def test_model_knows_the_real_leave_types(self):
        # HTA-72: từng gợi ý "Nghỉ việc riêng", loại công ty không có.
        self.leave = FakeLeave(leave_types=[
            LeaveTypeInfo("Phép năm", "day", True), LeaveTypeInfo("Nghỉ ốm", "day", False)])
        self.chat("Anh/chị dùng loại phép nào?").send("Cho tôi xin nghỉ ngày 28/12/2026")
        sent = [kwargs for kind, kwargs in self.llm.calls if kind == "generate"][-1]
        self.assertIn("đang dùng được: Phép năm, Nghỉ ốm.", sent["system"])

    def test_another_request_after_an_unsent_card(self):  # HTA-72
        def after_a_card(text, start, end):
            chat = self.chat(self.prepare(MON, MON), self.prepare(start, end))
            self.card_answer = CARD_READY
            cid = chat.send("Cho tôi nghỉ phép năm ngày 28/12/2026")["conversation_id"]
            return chat.send(text, cid)["pending_action"]

        for text in ("Cho tôi xin nghỉ ngày 30/12/2026 vì việc gia đình", "Tạo đơn nghỉ ngày 30/12/2026"):
            with self.subTest(text):
                self.assertIsNone(after_a_card(text, WED, WED))
        # Đang sửa chính thẻ đó thì giữ loại phép đã chọn.
        for text, start in (("Đổi sang ngày 30/12/2026", WED), ("À không, cho tôi nghỉ ngày 30/12/2026", WED),
                            ("Kéo dài đến ngày 30/12/2026", MON), ("ngày 30/12/2026 nhé", WED)):
            with self.subTest(text):
                self.assertIsNotNone(after_a_card(text, start, WED))

    def test_card_after_a_lookup_in_the_same_message(self):
        # Mô hình hay kiểm tra trùng lịch rồi mới lập thẻ. Chặn lời gọi thứ hai thì người dùng nhận dữ liệu thô.
        looked_up = []

        @self.registry.tool("get_leave_types", "Loại phép.", {"type": "object", "properties": {}})
        def leave_types(ctx):
            looked_up.append(1)
            return {"leave_types": ["Phép năm"]}

        look = {"tool_call": {"name": "get_leave_types", "arguments": {}}}
        data = self.chat(look, self.prepare(MON, MON)).send("Lập đơn phép năm thứ hai tuần sau")
        self.assertEqual(data["pending_action"]["kind"], "create_leave")
        self.assertEqual([kind for kind, _ in self.llm.calls], ["classify", "generate", "generate"])  # vẫn ba lượt

        data = self.chat(look, look).send("Lập đơn phép năm thứ hai tuần sau")  # tra thêm lần nữa thì không chạy
        self.assertEqual(len(looked_up), 2)
        self.assertIn("Phép năm", data["answer"])
        data = self.chat(look, self.prepare(TUE, TUE)).send("Lập đơn phép năm thứ hai tuần sau")  # vẫn đối chiếu ngày
        self.assertIsNone(data["pending_action"])
        self.assertEqual(len(self.ran), 1)

    def test_wrong_date_is_caught_although_the_last_message_has_none(self):
        # Không nhớ ngày ở lượt trước thì "Phép năm" không có gì để đối chiếu, đơn sai ngày sẽ lọt qua.
        chat = self.chat("Anh/chị dùng loại phép nào?", self.prepare(TUE, TUE))
        cid = chat.send("Tôi muốn nghỉ thứ hai tuần sau")["conversation_id"]
        data = chat.send("Phép năm", cid)
        self.assertEqual(self.ran, [])
        self.assertIsNone(data["pending_action"])
        self.assertIn("28/12/2026", data["answer"])

    def test_balance_is_looked_up_with_the_old_figure_hidden(self):
        left = [10, 8]

        @self.registry.tool("get_leave_balance", "Số dư.", {"type": "object", "properties": {}}, live_data=True)
        def balance(ctx):
            return {"remaining": left.pop(0)}

        look = {"tool_call": {"name": "get_leave_balance", "arguments": {}}}
        chat = self.chat(look, "Anh/chị còn 10 ngày.", look, "Anh/chị còn 8 ngày.")
        cid = chat.send("Còn mấy ngày phép?")["conversation_id"]
        chat.send("Còn mấy ngày phép?", cid)
        sent = [kwargs for kind, kwargs in self.llm.calls if kind == "generate"][2]
        self.assertNotIn("10 ngày", repr(sent["messages"]))
        self.assertIn(OUTDATED_REPLY, repr(sent["messages"]))

    def test_request_lookup_ignores_the_date_of_an_earlier_message(self):
        # Vừa nói về ngày 28/12 rồi hỏi "đơn của tôi duyệt chưa": hỏi mọi đơn, không riêng ngày đó.
        asked = []
        day = {"type": "string", "format": "date"}

        @self.registry.tool("get_my_leave_requests", "Đơn của tôi.", {"type": "object", "properties": {
            "state": {"type": "string"}, "date_from": day, "date_to": day}},
            exact_dates=False, direct_answer=True, fresh_dates=True)
        def requests(ctx, **arguments):
            asked.append(arguments)
            return {"answer": "Đơn của anh/chị."}

        look = {"tool_call": {"name": "get_my_leave_requests", "arguments": {
            "state": "waiting", "date_from": "2026-12-28", "date_to": "2026-12-28"}}}
        chat = self.chat("Dùng loại phép nào?", look, look)
        cid = chat.send("Tôi muốn nghỉ thứ hai tuần sau")["conversation_id"]
        chat.send("Đơn của tôi được duyệt chưa?", cid)
        self.assertEqual(asked[-1], {"state": "waiting"})
        chat.send("Đơn ngày 28/12 được duyệt chưa?", cid)
        self.assertEqual(asked[-1]["date_from"], "2026-12-28")

    def test_separate_days_are_not_merged_into_one_request(self):
        chat = self.chat(self.prepare(MON, date(2027, 1, 4)))
        data = chat.send("Nghỉ phép năm ngày 28/12 và ngày 04/01/2027")
        self.assertEqual(self.ran, [])
        self.assertIsNone(data["pending_action"])
        self.assertIn("rời nhau", data["answer"])

    def test_impossible_date_is_asked_again(self):  # HTA-72
        # Mô hình tự lấy ngày gần nhất: thẻ lập cho 28/02 trong khi người dùng nói 29/02.
        chat = self.chat(self.prepare(date(2027, 2, 26), date(2027, 2, 26)))
        data = chat.send("Nghỉ phép năm ngày 29/02/2027")
        self.assertEqual(self.ran, [])
        self.assertIn("Lịch không có ngày 29/02/2027", data["answer"])

    def test_several_dates_are_never_read_back_as_one_range(self):  # HTA-72
        # Hỏi "từ 28/12 đến 04/01, đúng không?" rồi người dùng đáp "đúng" là xin thừa cả tuần.
        chat = self.chat(self.prepare(MON, MON))
        data = chat.send("Nghỉ phép năm 28/12 chứ đừng lấy 04/01/2027")
        self.assertEqual(self.ran, [])
        self.assertNotIn("đúng không", data["answer"])
        self.assertIn("28/12, 04/01/2027", data["answer"])

    def test_first_message_sends_no_history(self):
        chat = self.chat("Chào anh/chị.")
        chat.send("Tôi muốn nghỉ")
        sent = self.llm.calls[-1][1]
        self.assertEqual(sent["messages"], [{"role": "user", "content": "Tôi muốn nghỉ"}])
        self.assertNotIn(HISTORY_RULE, sent["system"])

    def test_reply_of_a_removed_tool_counts_as_private(self):
        loop = ToolLoop(FakeLlmClient(), self.registry, fake_context(), self.log)
        self.assertTrue(loop.is_private("tool_da_go"))
        self.assertFalse(loop.is_private("prepare_leave_request"))


if __name__ == "__main__":
    unittest.main()
