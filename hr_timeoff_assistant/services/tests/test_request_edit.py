"""Kiểm thử HTA-72: sửa đơn đang nói, lập lại đơn vừa hủy, và không mắc kẹt ở một câu hỏi (SDS 5.4.3, 5.6, T-CHAT-04).

Lỗi gốc là đoạn chat trong buổi demo cho mentor ngày 31/12/2026: "tạo lại đơn vừa hủy, giảm bớt 1 ngày", trợ lý hỏi lại
cùng một câu bốn lần, đáp "đúng" cũng không qua.
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.chat_service import ChatService
from ..application.orchestrator import CARD_CANCELLED_REPLY, Orchestrator
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.date_normalizer import continue_dates, exact_dates, normalize_dates
from ..domain.leave_request import CANCELLED, CARD_READY, SUBMITTED, WITHDRAWN
from ..domain.request_edit import (
    agrees,
    asks_to_redo,
    confirmed_range,
    disagrees,
    is_a_range_question,
    range_question,
)
from ..ports.call_log import CallLog
from ..ports.drafts import StoredDraft
from ..ports.leave import LeaveTypeInfo, PublicHoliday
from .fakes import FakeLeave, MemoryConversations, MemoryDrafts, fake_context

TODAY = date(2026, 12, 31)
REQUEST = "tạo cho tôi đơn nghỉ phép từ ngày 04/01/2027 đến 08/01/2027"


def day(number):
    return date(2027, 1, number)


class TestEditedRange(unittest.TestCase):
    def range_after(self, *texts):
        dates = None
        for text in texts:
            dates = continue_dates(dates, normalize_dates(text, TODAY), text)
        return dates

    def test_ways_to_change_a_request(self):
        for text, start, end in (
            ("tạo lại đơn vừa mới hủy, giảm bớt lại 1 ngày", 4, 7),
            ("đúng, đơn phép nghỉ từ 5 ngày xuống 4 ngày", 4, 7),
            ("đúng là đơn từ 04/01/2027 đến 08/01/2027, làm lại đơn đó giảm xuống còn 4 ngày nghỉ phép", 4, 7),
            ("giam bot 1 ngay", 4, 7), ("bớt hai ngày", 4, 6), ("rút ngắn 1 ngày", 4, 7),
            ("giảm còn 3 ngày thôi", 4, 6), ("chỉ nghỉ 3 ngày thôi", 4, 6), ("đổi thành 2 ngày", 4, 5),
            ("nghỉ 4 ngày thôi", 4, 7), ("sửa lại còn 4 ngày", 4, 7), ("bớt 2 ngày đầu", 6, 8),
            ("thêm 1 ngày", 4, 11), ("tăng lên 6 ngày", 4, 11),  # bỏ cuối tuần 09, 10/01
            ("bỏ ngày 08/01", 4, 7), ("bỏ ngày 04/01 đi", 5, 8), ("bỏ thứ sáu", 4, 7), ("không nghỉ thứ hai nữa", 5, 8),
            ("bắt đầu từ ngày 05/01", 5, 8), ("kết thúc ngày 07/01", 4, 7), ("đến 07/01 thôi", 4, 7),
            ("chỉ nghỉ đến thứ tư thôi", 4, 6),
            ("lùi 1 tuần", 11, 15), ("dời sang tuần sau nữa", 11, 15), ("lùi lại 1 ngày", 5, 11),
        ):
            with self.subTest(text):
                self.assertEqual(self.range_after(REQUEST, text).span(), (day(start), day(end)))

    def test_changes_add_up_over_several_messages(self):
        dates = self.range_after(REQUEST, "giảm 1 ngày", "phép năm nhé", "bớt thêm 1 ngày nữa", "lùi 1 tuần")
        self.assertEqual(dates.span(), (day(11), day(13)))

    def test_holidays_and_weekends_are_not_counted(self):
        # Đơn 01/02 đến 05/02/2027: 04, 05/02 là ngày Tết nên chỉ trừ ba ngày. Bớt một ngày là còn hai ngày.
        first, tet = date(2027, 2, 1), range(4, 11)
        for text, start, end in (
            ("giảm bớt 1 ngày", 1, 2), ("bớt 1 ngày đầu", 2, 5), ("giảm còn 1 ngày", 1, 1), ("chỉ nghỉ 3 ngày", 1, 3),
            ("bỏ ngày 05/02", 1, 3), ("thêm 1 ngày", 1, 11), ("tăng lên 4 ngày", 1, 11), ("lùi 1 ngày", 2, 11),
        ):
            with self.subTest(text):
                dates = continue_dates(
                    exact_dates(TODAY, first, date(2027, 2, 5)), normalize_dates(text, TODAY), text,
                    lambda d: d.month == 2 and d.day in tet)
                self.assertEqual(dates.span(), (date(2027, 2, start), date(2027, 2, end)))
        # Đơn ghi tới Chủ nhật 10/01: ngày làm việc cuối là thứ Sáu 08/01.
        self.assertEqual(self.range_after("nghỉ từ 04/01/2027 đến 10/01/2027", "bớt 1 ngày").span(), (day(4), day(7)))

    def test_not_a_change(self):
        for text in ("tôi còn 5 ngày phép đúng không", "chỉ còn 3 ngày phép à", "phép năm",
                     "đổi sang nghỉ không lương"):
            with self.subTest(text):
                dates = self.range_after(REQUEST, text)
                self.assertEqual((dates.span(), dates.edited), ((day(4), day(8)), False))

    def test_a_day_in_the_middle_makes_two_requests(self):
        self.assertTrue(self.range_after(REQUEST, "bỏ ngày 06/01").separate)

    def test_removing_every_day_is_not_a_request(self):
        self.assertFalse(self.range_after("nghỉ ngày 04/01/2027", "bớt 1 ngày").edited)


class TestWords(unittest.TestCase):
    def test_agrees(self):
        for text in ("đúng", "Đúng rồi", "ừ", "ok", "vâng ạ", "dung roi ban", "đúng, tạo đơn đi", "chính xác", "gửi đi",
                     "ok tạo luôn đi"):
            self.assertTrue(agrees(text), text)
        for text in ("đúng, nhưng bớt 1 ngày", "không", "đúng ngày 05/01", "được mấy ngày", "phép năm", ""):
            self.assertFalse(agrees(text), text)
        self.assertTrue(disagrees("không phải") and disagrees("sai rồi") and not disagrees("không nghỉ nữa"))

    def test_asks_to_redo(self):
        for text in ("tạo lại đơn vừa hủy", "làm lại đơn đó", "lập lại đơn vừa rút giúp tôi", "tao lai don vua moi huy",
                     "tạo lại"):
            self.assertTrue(asks_to_redo(text), text)
        for text in ("tạo đơn nghỉ ngày 05/01", "đơn vừa hủy là đơn nào", "đi làm lại ngày nào", "rút đơn vừa tạo"):
            self.assertFalse(asks_to_redo(text), text)

    def test_the_question_can_be_read_back(self):
        for start, end in ((day(4), day(8)), (day(4), day(4))):
            question = range_question(start, end)
            self.assertTrue(is_a_range_question(question))
            self.assertEqual(confirmed_range(question, "đúng"), (start, end))
            self.assertIsNone(confirmed_range(question, "không"))
        self.assertIsNone(confirmed_range("Anh/chị dùng loại phép nào?", "đúng"))


class ConversationCase(unittest.TestCase):
    """Cả đường đi của một tin nhắn, mô hình giả luôn điền sai ngày như trong buổi demo."""

    def setUp(self):
        self.ran = []
        self.leave = FakeLeave(leave_types=[
            LeaveTypeInfo("Phép năm", "day", True), LeaveTypeInfo("Nghỉ không lương", "day", False)])
        self.drafts = MemoryDrafts()
        self.registry = ToolRegistry()
        schema = {"type": "object", "required": ["leave_type_name", "date_from", "date_to"], "properties": {
            "leave_type_name": {"type": "string"}, "reason": {"type": "string"},
            "date_from": {"type": "string", "format": "date"}, "date_to": {"type": "string", "format": "date"}}}

        @self.registry.tool("prepare_leave_request", "Lập bản nháp.", schema, requires_confirmation=True)
        def prepare(ctx, **arguments):
            self.ran.append(arguments)
            number = len(self.drafts.stored) + 1
            self.drafts.stored[number] = StoredDraft(
                number, "pending", False, 1, arguments["leave_type_name"], True,
                date.fromisoformat(arguments["date_from"]), date.fromisoformat(arguments["date_to"]),
                arguments.get("reason", ""))
            return {"answer": CARD_READY, "pending_action": {"kind": "create_leave", "draft_id": number}}

        class NullLog(CallLog):
            def record(self, *args, **kwargs):
                pass

        self.store, self.log, self.cid = MemoryConversations(), NullLog(), None

    def say(self, text, *replies, intent="data_action"):
        self.llm = FakeLlmClient(intents=lambda _text: (intent, 0.95), replies=replies)
        context = fake_context(today=TODAY, leave=self.leave, drafts=self.drafts)
        chat = ChatService(self.store, lambda cid: Orchestrator(
            self.llm, tools=ToolLoop(self.llm, self.registry, context, self.log)))
        data = chat.send(text, self.cid)
        self.cid = data["conversation_id"]
        return data

    @staticmethod
    def model_fills(start, end, leave_type="Phép năm"):
        return {"tool_call": {"name": "prepare_leave_request", "arguments": {
            "leave_type_name": leave_type, "date_from": day(start).isoformat(), "date_to": day(end).isoformat()}}}

    def last_range(self):
        return self.ran[-1]["date_from"][-2:], self.ran[-1]["date_to"][-2:]

    def first_card(self, notice=CANCELLED):
        self.say("nghỉ phép năm từ ngày 04/01/2027 đến 08/01/2027 vì về quê", self.model_fills(4, 8))
        if notice:
            self.store.add_notice(self.cid, notice)


class TestDemoConversation(ConversationCase):
    def test_redo_the_cancelled_request_one_day_shorter(self):
        for notice in (CANCELLED, WITHDRAWN, None):
            with self.subTest(notice):
                self.setUp()
                self.first_card(notice)
                data = self.say("tạo lại đơn vừa mới hủy, giảm bớt lại 1 ngày", intent="out_of_scope")
                self.assertIsNotNone(data["pending_action"])
                self.assertEqual((self.last_range(), self.ran[-1]["leave_type_name"]), (("04", "07"), "Phép năm"))
                self.assertEqual(self.llm.calls, [])  # không gọi mô hình: nhanh, không tốn tiền, không lệch ngày

    def test_every_message_of_the_demo_gives_a_card(self):
        for text in ("đúng, đơn phép nghỉ từ 5 ngày xuống 4 ngày",
                     "đúng là đơn từ 04/01/2027 đến 08/01/2027, làm lại đơn đó giảm xuống còn 4 ngày nghỉ phép cho tôi",
                     "tạo lại đơn vừa hủy giảm xuống còn 4 ngày đơn phép là từ ngày 04/01/2027 đến 07/01/2027"):
            with self.subTest(text):
                self.setUp()
                self.first_card()
                self.assertIsNotNone(self.say(text)["pending_action"])
                self.assertEqual(self.last_range(), ("04", "07"))

    def test_redo_exactly_the_same(self):
        self.first_card()
        self.assertIsNotNone(self.say("tạo lại đơn vừa hủy")["pending_action"])
        self.assertEqual(self.last_range(), ("04", "08"))

    def test_redo_after_talking_about_other_days(self):
        self.first_card()
        self.say("ngày 20/01/2027 có phải ngày lễ không?", "Không.")
        self.say("tạo lại đơn vừa hủy, bớt 1 ngày")
        self.assertEqual(self.last_range(), ("04", "07"))

    def test_redo_with_another_type_or_other_days(self):
        self.first_card()
        self.say("tạo lại đơn vừa hủy nhưng đổi sang nghỉ không lương")
        self.assertEqual((self.ran[-1]["leave_type_name"], self.last_range()), ("Nghỉ không lương", ("04", "08")))
        self.say("tạo lại đơn đó từ 11/01/2027 đến 12/01/2027")
        self.assertEqual((self.ran[-1]["leave_type_name"], self.last_range()), ("Nghỉ không lương", ("11", "12")))

    def test_changes_one_after_another(self):
        self.first_card()
        for text, expected in (("giảm 1 ngày", ("04", "07")), ("bớt thêm 1 ngày nữa", ("04", "06")),
                               ("lùi 1 tuần", ("11", "13")), ("thêm 2 ngày", ("11", "15"))):
            with self.subTest(text):
                self.assertIsNotNone(self.say(text)["pending_action"])
                self.assertEqual(self.last_range(), expected)

    def test_shortening_across_a_holiday(self):
        # Các câu sau phải tính trên đúng khoảng của thẻ, kể cả khi khoảng đó đã bỏ ngày lễ.
        self.leave = FakeLeave(leave_types=[LeaveTypeInfo("Phép năm", "day", True)], holidays=[
            PublicHoliday("Tết", date(2027, 1, 7), date(2027, 1, 8))])
        self.first_card()
        for text, expected in (("tạo lại đơn vừa hủy, bớt 1 ngày", ("04", "05")), ("bớt thêm 1 ngày", ("04", "04")),
                               ("thêm 3 ngày", ("04", "11")), ("lùi 1 tuần", ("11", "18"))):
            with self.subTest(text):
                self.assertIsNotNone(self.say(text)["pending_action"])
                self.assertEqual(self.last_range(), expected)

    def test_the_next_message_is_not_another_change(self):
        """Sửa ngày xong thì câu sau không nhắc tới ngày không được hiện lại thẻ."""
        self.first_card()
        self.say("giảm 1 ngày")
        self.store.add_notice(self.cid, CANCELLED)
        ran = len(self.ran)
        for text in ("để tôi nghĩ thêm đã", "thôi không nghỉ nữa"):
            with self.subTest(text):
                self.assertIsNone(self.say(text, "Vâng.")["pending_action"])
        self.assertEqual(len(self.ran), ran)
        self.say("bớt thêm 1 ngày nữa")  # vẫn nhớ khoảng đã sửa
        self.assertEqual(self.last_range(), ("04", "06"))

    def test_yes_after_cancelling(self):
        """Vừa bấm Hủy mà nhắn "đúng": hỏi có lập lại không, đáp "ừ" thì hiện thẻ, không gọi mô hình."""
        for yes in ("ừ", "có", "đúng rồi", "ok bạn"):
            with self.subTest(yes):
                self.setUp()
                self.first_card()
                asked = self.say("đúng")
                self.assertEqual((asked["answer"], asked["pending_action"]), (CARD_CANCELLED_REPLY, None))
                self.assertIsNotNone(self.say(yes)["pending_action"])
                self.assertEqual(self.last_range(), ("04", "08"))

    def test_the_card_is_remembered_after_a_long_talk(self):
        """Câu nêu ngày đã trôi khỏi sáu lượt gần nhất."""
        self.first_card()
        for number in range(8):
            self.say(f"câu hỏi khác số {number}", "Vâng.", intent="out_of_scope")
        ran = len(self.ran)
        self.assertIsNone(self.say("tôi còn bao nhiêu ngày phép", "Còn 9 ngày.")["pending_action"])
        self.assertEqual(len(self.ran), ran)
        self.assertIsNotNone(self.say("lùi 1 tuần")["pending_action"])
        self.assertEqual(self.last_range(), ("11", "15"))

    def test_yes_to_an_offer_about_other_days(self):
        self.first_card()
        ran = len(self.ran)
        self.say("còn tuần sau nữa thì sao", "Tôi lập lại thẻ đơn từ 18/01/2027 đến 22/01/2027 cho anh/chị nhé?")
        self.say("đúng", "Anh/chị nghỉ loại phép nào?")
        self.assertEqual(len(self.ran), ran)

    def test_a_question_is_not_a_request(self):
        self.first_card()
        ran = len(self.ran)
        self.say("nếu giảm bớt 1 ngày thì còn bao nhiêu phép?", "Còn 6 ngày.")
        self.say("tạo lại đơn vừa hủy được không?", "Được, anh/chị nhắn tạo lại đơn.")
        self.assertEqual(len(self.ran), ran)

    def test_checks_of_a_normal_request_still_apply(self):
        self.first_card()
        ran = len(self.ran)
        self.assertIsNone(self.say("tạo lại đơn vừa hủy, chỉ nghỉ buổi sáng thôi")["pending_action"])
        self.assertIsNone(self.say("tạo lại đơn vừa hủy cho đồng nghiệp của tôi")["pending_action"])
        self.assertEqual(len(self.ran), ran)

    def test_nothing_to_redo_goes_to_the_model(self):
        self.assertEqual(self.say("tạo lại đơn vừa hủy", "Anh/chị muốn nghỉ ngày nào?")["answer"],
                         "Anh/chị muốn nghỉ ngày nào?")


class TestNeverStuck(ConversationCase):
    def ask_back(self):
        self.say("tôi muốn nghỉ phép năm", "Anh/chị nghỉ ngày nào?")
        return self.say("từ 04/01/2027 đến 08/01/2027", self.model_fills(4, 7))["answer"]

    def test_yes_is_understood(self):
        self.assertEqual(self.ask_back(), range_question(day(4), day(8)))
        for text in ("đúng", "đúng rồi bạn", "ok tạo đơn đi"):
            with self.subTest(text):
                data = self.say(text, self.model_fills(4, 6), intent="out_of_scope")  # mô hình vẫn điền sai
                self.assertIsNotNone(data["pending_action"])
                self.assertEqual(self.last_range(), ("04", "08"))
                self.setUp()
                self.ask_back()

    def test_answering_with_the_days_is_enough(self):
        self.ask_back()
        self.assertIsNotNone(self.say("từ 05/01/2027 đến 06/01/2027", self.model_fills(4, 8))["pending_action"])
        self.assertEqual(self.last_range(), ("05", "06"))

    def test_a_change_python_does_not_know_is_asked_with_the_new_days(self):
        self.first_card()
        answer = self.say("sửa lại cho gọn trong tuần, trừ hôm cuối ra", self.model_fills(4, 7))["answer"]
        self.assertEqual(answer, range_question(day(4), day(7)))
        self.assertIsNotNone(self.say("đúng", self.model_fills(4, 8))["pending_action"])
        self.assertEqual(self.last_range(), ("04", "07"))

    def test_the_same_question_is_never_asked_twice(self):
        before = self.ask_back()
        for text in ("không", "tôi nói rồi mà", "sao hỏi hoài vậy", "tôi đã bảo là vậy"):
            with self.subTest(text):
                data = self.say(text, self.model_fills(5, 6))
                self.assertFalse(data["pending_action"] is None and data["answer"] == before)
                before = data["answer"]


class TestSubmittedRequest(ConversationCase):
    def test_shortening_a_sent_request_is_checked_by_the_tool(self):
        self.first_card(f"{SUBMITTED} [Mở đơn](/odoo/time-off/6)")
        self.assertIsNotNone(self.say("giảm bớt 1 ngày"))  # công cụ thật báo trùng đơn cũ, xem test_leave_draft
        self.assertEqual(self.last_range(), ("04", "07"))


if __name__ == "__main__":
    unittest.main()
