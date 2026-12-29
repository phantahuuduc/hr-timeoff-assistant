"""Ca sử dụng gửi tin nhắn, chạy trọn vòng không cần Odoo, không cần mạng."""

import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..application.chat_service import HISTORY_LIMIT, ChatError, ChatService
from ..application.fallback import GUIDE_TOOLS
from ..application.orchestrator import Orchestrator
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.leave_request import LeaveCalculatorError
from ..ports.call_log import CallLog
from ..ports.llm import LlmAuthError, LlmNotConfigured, LlmTimeout
from .fakes import FakeLeave, MemoryConversations, fake_context


class NullLog(CallLog):
    def record(self, *args, **kwargs):
        pass


class TestChatService(unittest.TestCase):
    def service(self, *replies, leave=None, owned=()):
        registry = ToolRegistry()

        @registry.tool("get_leave_balance", "Số dư phép.", {"type": "object", "properties": {}})
        def balance(ctx):
            return {"balances": [{"type": b.leave_type, "remaining": b.remaining}
                                 for b in ctx.leave.balances(ctx.session.today)]}

        self.store = MemoryConversations(owned)
        llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=replies)
        return ChatService(self.store, lambda cid: Orchestrator(
            llm, tools=ToolLoop(llm, registry, fake_context(leave=leave), NullLog())))

    CALL = {"tool_call": {"name": "get_leave_balance", "arguments": {}}}

    def test_balance_question_without_odoo(self):
        data = self.service(self.CALL, "Anh/chị còn 5 ngày.").send(" Còn mấy ngày? ")
        self.assertEqual(data["answer"], "Anh/chị còn 5 ngày.")
        self.assertEqual([m["role"] for m in self.store.data[data["conversation_id"]]], ["user", "assistant"])

    def test_business_error_becomes_a_sentence(self):
        data = self.service(self.CALL, leave=FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE"))).send("Còn phép?")
        self.assertIn("hồ sơ nhân viên", data["answer"])

    def test_bad_input_and_foreign_conversation(self):
        chat = self.service(owned=[3])
        for args, code in ((("  ",), "EMPTY_MESSAGE"), (("a" * 2001,), "MESSAGE_TOO_LONG"), (("hỏi", 9), "FORBIDDEN")):
            with self.assertRaises(ChatError) as ctx:
                chat.send(*args)
            self.assertEqual(ctx.exception.code, code)
        self.assertEqual(self.store.data, {3: []})

    def test_question_is_kept_when_ai_is_not_configured(self):
        store = MemoryConversations()

        def broken(cid):
            raise LlmNotConfigured("thiếu khóa")

        with self.assertRaises(ChatError) as ctx:
            ChatService(store, broken).send("Còn phép?")
        self.assertEqual((ctx.exception.code, ctx.exception.conversation_id), ("PROVIDER_NOT_CONFIGURED", 1))
        self.assertEqual(len(store.data[1]), 1)

    def test_provider_error_carries_branch_reply_and_is_logged_once(self):
        # HTA-13: câu dự phòng theo nhánh, và quản trị thấy lỗi phân loại trong nhật ký; lỗi trong
        # vòng gọi công cụ đã được ToolLoop ghi nên không ghi trùng.
        rows = []

        class ListLog(NullLog):
            def record(self, kind, operation, **kwargs):
                rows.append((kind, operation, kwargs.get("error_code")))

        store = MemoryConversations()
        classify_fails = FakeLlmClient(fail_with=LlmAuthError("401 sk-test"))
        chat = ChatService(store, lambda cid: Orchestrator(classify_fails), lambda cid: ListLog())
        with self.assertRaises(ChatError) as ctx:
            chat.send("Còn phép?")
        self.assertEqual(ctx.exception.code, "PROVIDER_ERROR")
        self.assertIn("Time Off", ctx.exception.message)
        self.assertNotIn("thử lại", ctx.exception.message)
        self.assertEqual(rows, [("provider_error", "classify", "PROVIDER_ERROR")])

        rows.clear()
        registry = ToolRegistry()

        @registry.tool("get_leave_balance", "Số dư phép.", {"type": "object", "properties": {}})
        def balance(ctx):
            return {}

        # Hai lần: lần đầu và lần thử lại sau timeout đều hỏng.
        llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=[LlmTimeout(), LlmTimeout()])
        chat = ChatService(store, lambda cid: Orchestrator(
            llm, tools=ToolLoop(llm, registry, fake_context(), ListLog())), lambda cid: ListLog())
        with self.assertRaises(ChatError) as ctx:
            chat.send("Còn phép?")
        self.assertEqual(ctx.exception.code, "PROVIDER_TIMEOUT")
        self.assertTrue(ctx.exception.message.endswith(GUIDE_TOOLS))
        self.assertEqual(rows, [("provider_error", "generate", "PROVIDER_TIMEOUT")])

    def test_history_brings_back_the_waiting_card(self):
        """HTA-83: thẻ theo đúng phiên đang mở lại; không có phiên thì không hỏi thẻ."""
        asked = []
        store = MemoryConversations(owned=(3,))
        chat = ChatService(store, None, waiting_card=lambda cid: asked.append(cid) or {"draft_id": 17})
        self.assertEqual(chat.history()["pending_action"], {"draft_id": 17})
        with self.assertRaises(ChatError):
            chat.history(99)
        self.assertEqual(asked, [3])
        empty = ChatService(MemoryConversations(), None, waiting_card=asked.append)
        self.assertEqual(empty.history(), {"conversation_id": None, "messages": [], "pending_action": None})
        self.assertEqual(asked, [3])

    def test_history_limit(self):
        chat = self.service(owned=[1])
        self.store.data[1] = [{"body": i} for i in range(80)]
        self.assertEqual(len(chat.history(1, 500)["messages"]), HISTORY_LIMIT)
