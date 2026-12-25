"""Kiểm thử HTA-10, HTA-13 — ``chat/send`` và ``chat/history`` qua HTTP thật (T-CHAT-01, T-CHAT-02, REQ-SEC-03).

``HttpCase`` dựng máy chủ Odoo trong tiến trình test và gửi yêu cầu JSON-RPC như trình duyệt.
Mô hình được thay bằng ``FakeLlmClient``: không gọi mạng, không cần khóa API.
"""
import json
import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.http import request
from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers.chat_controller import ChatController
from ..models.res_config_settings import KEY_PARAMS, PARAM_ENABLED, PARAM_PROVIDER, PARAM_RATE_LIMIT
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_conversation import OdooConversationStore
from ..services.application.intent_router import OUT_OF_SCOPE_REPLY
from ..services.application.orchestrator import Orchestrator
from ..services.ports.llm import LlmAuthError, LlmNotConfigured, LlmTimeout

SEND = "/hr_timeoff_assistant/chat/send"
HISTORY = "/hr_timeoff_assistant/chat/history"
CONFIG = "/hr_timeoff_assistant/config/public"
REAL_LLM_CLIENT = ChatController._llm_client


@tagged("post_install", "-at_install", "hta_chat")
class TestChatController(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_a = new_test_user(cls.env, login="hta_chat_a", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.user_b = new_test_user(cls.env, login="hta_chat_b", groups="base.group_user")
        cls.admin = new_test_user(cls.env, login="hta_chat_admin", groups="base.group_user,base.group_system")
        cls.Conversation = cls.env["hr.timeoff.assistant.conversation"]
        cls.Message = cls.env["hr.timeoff.assistant.message"]

    def setUp(self):
        super().setUp()
        self.llm = FakeLlmClient(intents={
            "Lương tháng này của tôi bao nhiêu?": ("out_of_scope", 0.97),
            "Nghỉ cưới được mấy ngày?": ("policy_query", 0.95),
        })
        # Không dùng patch.stopall(): nó gỡ cả các patch nội bộ của HttpCase làm server treo.
        self.llm_factory = lambda controller, env: self.llm
        patcher = patch.object(ChatController, "_llm_client",
                               lambda controller, env: self.llm_factory(controller, env))
        patcher.start()
        self.addCleanup(patcher.stop)

    # --- tiện ích ---------------------------------------------------------

    def call(self, route, login=None, **params):
        if login:
            self.authenticate(login, login)
        response = self.url_open(
            route,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": params}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertNotIn("error", body, body.get("error"))
        return body["result"]

    def conversations_of(self, user):
        return self.Conversation.search([("user_id", "=", user.id)])

    # --- chat/send ----------------------------------------------------------

    def test_send_creates_conversation_and_two_messages(self):
        result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["status"], "ok")
        data = result["data"]
        self.assertEqual(set(data), {"message_id", "conversation_id", "answer", "citations",
                                     "pending_action", "intent"})
        self.assertEqual(data["intent"], "policy_query")
        self.assertEqual(data["citations"], [])
        self.assertIsNone(data["pending_action"])

        conversation = self.Conversation.browse(data["conversation_id"])
        self.assertEqual(conversation.user_id, self.user_a)
        roles = conversation.message_ids.mapped("role")
        self.assertEqual(roles, ["user", "assistant"])
        reply = self.Message.browse(data["message_id"])
        self.assertEqual(reply.content, data["answer"])
        self.assertEqual(reply.intent, "policy_query")

    def test_out_of_scope_question_is_refused(self):
        data = self.call(SEND, login="hta_chat_a", message="Lương tháng này của tôi bao nhiêu?")["data"]
        self.assertEqual(data["intent"], "out_of_scope")
        self.assertEqual(data["answer"], OUT_OF_SCOPE_REPLY)

    def test_send_continues_own_conversation(self):
        first = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["data"]
        second = self.call(SEND, message="Còn nghỉ tang thì sao?", conversation_id=first["conversation_id"])["data"]
        self.assertEqual(second["conversation_id"], first["conversation_id"])
        self.assertEqual(self.Conversation.browse(first["conversation_id"]).message_count, 4)

    def test_follow_up_carries_earlier_messages_of_this_conversation_only(self):
        # HTA-72, REQ-CHAT-04. Phiên khác của cùng người không được lẫn vào.
        self.llm.intents = lambda text: ("data_action", 0.95)
        self.llm.default_text = "Anh/chị dùng loại phép nào?"
        self.call(SEND, login="hta_chat_a", message="Câu ở phiên khác")
        first = self.call(SEND, message="Tôi muốn nghỉ thứ hai tuần sau, gọi 0912345678")["data"]
        self.assertEqual([m["content"] for m in self.llm.calls[-1][1]["messages"]],
                         ["Tôi muốn nghỉ thứ hai tuần sau, gọi 0912345678"])
        self.call(SEND, message="Phép năm", conversation_id=first["conversation_id"])
        sent = self.llm.calls[-1][1]
        self.assertEqual([m["content"] for m in sent["messages"]], [
            "Tôi muốn nghỉ thứ hai tuần sau, gọi [đã ẩn]", "Anh/chị dùng loại phép nào?", "Phép năm"])
        self.assertIn("ở lượt trước", sent["system"])

    def test_recent_messages_keep_order_local_date_and_tools(self):
        conversation = self.Conversation.create({"user_id": self.user_a.id})
        asked, replied = self.Message.create([
            {"conversation_id": conversation.id, "role": "user", "content": "Mai tôi nghỉ"},
            {"conversation_id": conversation.id, "role": "assistant", "content": "Vâng",
             "tool_calls": [{"name": "get_leave_types", "arguments": {}, "error_code": None}]},
        ])
        # 23:30 ngày 21 theo UTC là 6:30 sáng ngày 22 ở Việt Nam.
        self.env.cr.execute("UPDATE hr_timeoff_assistant_message SET create_date = %s WHERE id IN %s",
                            ["2026-12-21 23:30:00", (asked.id, replied.id)])
        self.env.invalidate_all()
        store = OdooConversationStore(self.env(user=self.user_a))
        past = store.recent(conversation.id, 50)
        self.assertEqual([(m.role, m.text, m.on.isoformat(), m.tool_names) for m in past], [
            ("user", "Mai tôi nghỉ", "2026-12-22", ()), ("assistant", "Vâng", "2026-12-22", ("get_leave_types",))])
        self.assertEqual([m.role for m in store.recent(conversation.id, 1)], ["assistant"])

    def test_empty_and_too_long_messages_are_rejected(self):
        before = len(self.conversations_of(self.user_a))
        for message, code in (("", "EMPTY_MESSAGE"), ("   \n ", "EMPTY_MESSAGE"), (None, "EMPTY_MESSAGE"),
                              ("a" * 2001, "MESSAGE_TOO_LONG")):
            result = self.call(SEND, login="hta_chat_a", message=message)
            self.assertEqual(result["status"], "error")
            self.assertEqual(result["error"]["code"], code)
            self.assertTrue(result["error"]["message"])
        self.assertEqual(len(self.conversations_of(self.user_a)), before)
        self.assertEqual(self.llm.calls, [])

    def test_cannot_send_into_someone_elses_conversation(self):
        data = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["data"]
        for login in ("hta_chat_b", "hta_chat_admin"):
            result = self.call(SEND, login=login, message="Xen vào", conversation_id=data["conversation_id"])
            self.assertEqual(result["error"]["code"], "FORBIDDEN", login)
        self.assertEqual(self.Conversation.browse(data["conversation_id"]).message_count, 2)

    def test_unknown_or_bad_conversation_id_is_forbidden(self):
        for bad in (999999999, "abc", -5):
            result = self.call(SEND, login="hta_chat_a", message="Xin chào", conversation_id=bad)
            self.assertEqual(result["error"]["code"], "FORBIDDEN", bad)

    def test_provider_timeout_returns_vietnamese_message_and_keeps_question(self):
        self.llm = FakeLlmClient(fail_with=LlmTimeout("quá 20 giây"))
        result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "PROVIDER_TIMEOUT")
        self.assertIn("thử lại", result["error"]["message"])
        self.assertNotIn("Traceback", json.dumps(result))
        conversation = self.Conversation.browse(result["error"]["conversation_id"])
        self.assertEqual(conversation.message_ids.mapped("role"), ["user"])

    def test_auth_error_points_to_time_off_and_is_logged_for_admin(self):
        # HTA-13: khóa sai thì không mời thử lại, chỉ sang mục Time Off; quản trị thấy sự cố trong nhật ký.
        self.llm = FakeLlmClient(fail_with=LlmAuthError("401 invalid key sk-test-123"))
        result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["error"]["code"], "PROVIDER_ERROR")
        message = result["error"]["message"]
        self.assertIn("Time Off", message)
        self.assertNotIn("thử lại", message)
        for leaked in ("sk-test", "401", "LlmAuthError", "Traceback"):
            self.assertNotIn(leaked, json.dumps(result, ensure_ascii=False))
        logs = self.env["hr.timeoff.assistant.log"].sudo().search(
            [("conversation_id", "=", result["error"]["conversation_id"])])
        self.assertEqual(logs.mapped("kind"), ["provider_error"])
        self.assertEqual(logs.operation, "classify")
        self.assertEqual(logs.error_code, "PROVIDER_ERROR")
        self.assertFalse(logs.success)

    def test_unexpected_error_never_sends_traceback_to_browser(self):
        # Không bắt thì Odoo trả nguyên traceback trong khóa "debug" của JSON-RPC (NFR-14).
        patcher = patch.object(Orchestrator, "handle", side_effect=RuntimeError("chi tiết nội bộ hr.leave"))
        patcher.start()
        self.addCleanup(patcher.stop)
        # assertLogs giữ dòng ERROR lại, không để bộ chạy test của Odoo tính là lỗi.
        with self.assertLogs("odoo.addons.hr_timeoff_assistant.controllers.chat_controller", level="ERROR"):
            result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "INTERNAL_ERROR")
        dumped = json.dumps(result, ensure_ascii=False)
        for leaked in ("Traceback", "RuntimeError", "chi tiết nội bộ", "hr.leave", "debug"):
            self.assertNotIn(leaked, dumped)
        # Góp ý của Đô ở PR #39: lỗi giữa chừng thì phần đã ghi phải được hoàn tác. Phiên và tin
        # nhắn tạo trước khi lỗi không còn, nên người dùng thấy lỗi thì đúng là chưa có gì được lưu.
        self.assertNotIn("conversation_id", result["error"])
        self.assertFalse(self.conversations_of(self.user_a))

    def test_database_error_is_rolled_back_and_hidden(self):
        # Lỗi SQL (không phải xung đột ghi đồng thời) cũng không được lộ traceback (NFR-14), và
        # savepoint trả cursor về trạng thái dùng được cho các truy vấn sau.
        def broken_sql(text):
            # log_exceptions=False: dòng "bad query" của odoo.sql_db không phải điều ca này kiểm.
            request.env.cr.execute("SELECT 1 / 0", log_exceptions=False)

        patcher = patch.object(Orchestrator, "handle", side_effect=broken_sql)
        patcher.start()
        self.addCleanup(patcher.stop)
        with self.assertLogs("odoo.addons.hr_timeoff_assistant.controllers.chat_controller", level="ERROR"):
            result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["error"]["code"], "INTERNAL_ERROR")
        dumped = json.dumps(result, ensure_ascii=False)
        for leaked in ("Traceback", "division", "DivisionByZero", "psycopg2", "debug"):
            self.assertNotIn(leaked, dumped)
        self.assertFalse(self.conversations_of(self.user_a))

    def test_unexpected_error_outside_the_model_call_is_hidden_too(self):
        # Góp ý của Đô ở PR #39: lỗi trước khối try của chat/send và trong chat/history cũng lộ traceback.
        self.authenticate("hta_chat_a", "hta_chat_a")
        conversation = self.Conversation.with_user(self.user_a).create({})
        patcher = patch.object(OdooConversationStore, "owns",
                               side_effect=RuntimeError("chi tiết nội bộ hr.leave"))
        patcher.start()
        self.addCleanup(patcher.stop)
        for route, params in ((SEND, {"message": "Xin chào", "conversation_id": conversation.id}),
                              (HISTORY, {"conversation_id": conversation.id})):
            with self.assertLogs("odoo.addons.hr_timeoff_assistant.controllers.chat_controller", level="ERROR"):
                result = self.call(route, **params)
            self.assertEqual(result["status"], "error", route)
            self.assertEqual(result["error"]["code"], "INTERNAL_ERROR", route)
            self.assertIn("Time Off", result["error"]["message"])
            dumped = json.dumps(result, ensure_ascii=False)
            for leaked in ("Traceback", "RuntimeError", "chi tiết nội bộ", "hr.leave", "debug"):
                self.assertNotIn(leaked, dumped, route)
        self.assertEqual(conversation.message_count, 0)

    def test_missing_configuration_gives_not_configured(self):
        self.llm_factory = REAL_LLM_CLIENT  # đọc cấu hình thật
        self.env["ir.config_parameter"].sudo().set_param(PARAM_PROVIDER, False)
        for key_param in KEY_PARAMS.values():
            self.env["ir.config_parameter"].sudo().set_param(key_param, False)
        clean_env = {k: v for k, v in os.environ.items()
                     if k not in ("AI_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY")}
        with patch.dict(os.environ, clean_env, clear=True):
            result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["error"]["code"], "PROVIDER_NOT_CONFIGURED")
        self.assertIn("quản trị viên", result["error"]["message"])

    def test_deepseek_chat_uses_openai_key_only_for_embedding(self):
        """DEC-15: khóa DeepSeek cho chat, khóa OpenAI cho embedding, không lẫn sang nhau."""
        keys = {"AI_PROVIDER": "deepseek", "DEEPSEEK_API_KEY": "khoa-chat", "OPENAI_API_KEY": "khoa-embedding"}
        with patch.dict(os.environ, keys):
            client = REAL_LLM_CLIENT(ChatController(), self.env)
        self.assertEqual(type(client).__name__, "DeepSeekClient")
        self.assertEqual((client._api_key, client._embedder._api_key), ("khoa-chat", "khoa-embedding"))
        with patch.dict(os.environ, {**keys, "OPENAI_API_KEY": ""}):
            self.assertIsNone(REAL_LLM_CLIENT(ChatController(), self.env)._embedder)

    def test_key_saved_for_another_provider_is_never_used(self):
        """Khóa OpenAI trong Settings không được gửi sang DeepSeek, kể cả khi Settings đã đổi sang DeepSeek."""
        params = self.env["ir.config_parameter"].sudo()
        params.set_param(KEY_PARAMS["openai"], "khoa-openai")
        params.set_param(KEY_PARAMS["deepseek"], False)
        with patch.dict(os.environ, {"AI_PROVIDER": "deepseek", "DEEPSEEK_API_KEY": "", "OPENAI_API_KEY": ""}):
            for saved in ("openai", "deepseek", False):
                params.set_param(PARAM_PROVIDER, saved)
                with self.assertRaises(LlmNotConfigured):
                    REAL_LLM_CLIENT(ChatController(), self.env)
            params.set_param(KEY_PARAMS["deepseek"], "khoa-deepseek")
            self.assertEqual(REAL_LLM_CLIENT(ChatController(), self.env)._api_key, "khoa-deepseek")

    def test_anonymous_request_is_refused(self):
        response = self.url_open(
            SEND,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"message": "Xin chào"}}),
            headers={"Content-Type": "application/json"},
        )
        self.assertIn("error", response.json())
        self.assertFalse(self.Message.search([("content", "=", "Xin chào")]))

    # --- HTA-07: công tắc, hạn mức và config/public ---------------------------

    def set_param(self, key, value):
        self.env["ir.config_parameter"].sudo().set_param(key, value)

    def test_disabled_assistant_saves_nothing_and_skips_the_model(self):
        self.set_param(PARAM_ENABLED, "False")
        result = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["error"]["code"], "ASSISTANT_DISABLED")
        self.assertIn("Time Off", result["error"]["message"])
        self.assertFalse(self.conversations_of(self.user_a))
        self.assertEqual(self.llm.calls, [])
        # Bật lại thì dùng được ngay, không cần khởi động lại.
        self.set_param(PARAM_ENABLED, "True")
        self.assertEqual(self.call(SEND, message="Nghỉ cưới được mấy ngày?")["status"], "ok")

    def test_hourly_limit_counts_across_conversations_and_is_logged(self):
        self.set_param(PARAM_RATE_LIMIT, "2")
        for _ in range(2):  # mỗi câu một phiên mới
            self.assertEqual(self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["status"], "ok")
        calls = len(self.llm.calls)
        result = self.call(SEND, message="Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["error"]["code"], "RATE_LIMITED")
        self.assertRegex(result["error"]["message"], r"lúc \d\d:\d\d")
        self.assertGreater(result["error"]["retry_after"], 3500)
        self.assertLessEqual(result["error"]["retry_after"], 3600)
        self.assertEqual(len(self.llm.calls), calls)
        self.assertEqual(len(self.conversations_of(self.user_a)), 2)
        log = self.env["hr.timeoff.assistant.log"].search(
            [("user_id", "=", self.user_a.id), ("kind", "=", "rate_limited")])
        self.assertEqual(log.mapped("error_code"), ["RATE_LIMITED"])
        # Người khác không bị ảnh hưởng.
        self.assertEqual(self.call(SEND, login="hta_chat_b", message="Nghỉ cưới được mấy ngày?")["status"], "ok")

    def test_questions_older_than_an_hour_do_not_count(self):
        self.set_param(PARAM_RATE_LIMIT, "1")
        self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")
        self.env.cr.execute(
            "UPDATE hr_timeoff_assistant_message SET create_date = create_date - interval '61 minutes'")
        self.env.invalidate_all()
        self.assertEqual(self.call(SEND, message="Nghỉ cưới được mấy ngày?")["status"], "ok")

    def test_public_config_returns_only_three_flags(self):
        self.set_param(PARAM_ENABLED, "False")
        self.set_param(PARAM_RATE_LIMIT, "15")
        self.assertEqual(self.call(CONFIG, login="hta_chat_a")["data"], {
            "assistant_enabled": False, "provider_configured": True, "rate_limit_per_hour": 15})
        # Tham số hỏng thì quay về mặc định; chưa có khóa thì báo chưa cấu hình.
        self.set_param(PARAM_ENABLED, False)
        self.set_param(PARAM_RATE_LIMIT, "abc")
        self.set_param(KEY_PARAMS["openai"], False)
        self.llm_factory = REAL_LLM_CLIENT
        with patch.dict(os.environ, {"AI_PROVIDER": "openai", "OPENAI_API_KEY": ""}):
            data = self.call(CONFIG)["data"]
        self.assertEqual(data, {"assistant_enabled": True, "provider_configured": False, "rate_limit_per_hour": 60})

    # --- chat/history -------------------------------------------------------

    def test_history_returns_messages_in_order(self):
        first = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["data"]
        self.call(SEND, message="Lương tháng này của tôi bao nhiêu?", conversation_id=first["conversation_id"])
        data = self.call(HISTORY, conversation_id=first["conversation_id"])["data"]
        self.assertEqual(data["conversation_id"], first["conversation_id"])
        self.assertEqual([m["role"] for m in data["messages"]], ["user", "assistant", "user", "assistant"])
        self.assertEqual(data["messages"][0]["body"], "Nghỉ cưới được mấy ngày?")
        self.assertEqual(set(data["messages"][0]), {"id", "role", "body", "citations", "intent", "created_at"})

    def test_history_limit_is_capped_at_50(self):
        conversation = self.Conversation.create({"user_id": self.user_a.id})
        self.Message.create([{"conversation_id": conversation.id, "role": "user", "content": f"Câu {i}"}
                             for i in range(60)])
        data = self.call(HISTORY, login="hta_chat_a", conversation_id=conversation.id, limit=500)["data"]
        self.assertEqual(len(data["messages"]), 50)
        self.assertEqual(data["messages"][-1]["body"], "Câu 59")  # 50 tin gần nhất, cũ trước mới sau
        data = self.call(HISTORY, conversation_id=conversation.id, limit=3)["data"]
        self.assertEqual([m["body"] for m in data["messages"]], ["Câu 57", "Câu 58", "Câu 59"])

    def test_history_of_someone_elses_conversation_is_forbidden(self):
        data = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["data"]
        for login in ("hta_chat_b", "hta_chat_admin"):
            result = self.call(HISTORY, login=login, conversation_id=data["conversation_id"])
            self.assertEqual(result["error"]["code"], "FORBIDDEN", login)
            self.assertNotIn("data", result)

    def test_history_without_id_restores_todays_conversation(self):
        sent = self.call(SEND, login="hta_chat_a", message="Nghỉ cưới được mấy ngày?")["data"]
        data = self.call(HISTORY)["data"]
        self.assertEqual(data["conversation_id"], sent["conversation_id"])

        # Sang ngày mới: không khôi phục phiên cũ.
        self.Conversation.browse(sent["conversation_id"]).last_activity = \
            fields.Datetime.now() - timedelta(days=2)
        data = self.call(HISTORY)["data"]
        self.assertEqual(data, {"conversation_id": None, "messages": []})
