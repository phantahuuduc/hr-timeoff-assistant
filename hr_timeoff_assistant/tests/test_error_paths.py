"""Kiểm thử HTA-32 — đường lỗi qua HTTP thật (tắt Chroma, khóa API sai, quá thời gian chờ).

Dùng ``HttpCase`` và ``FakeLlmClient`` (không gọi mạng, không cần khóa API thật).
"""

import json
import os
import re
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers.chat_controller import ChatController
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.intent_router import OUT_OF_SCOPE_REPLY
from ..services.ports.llm import (
    LlmAuthError,
    LlmBadResponse,
    LlmRateLimited,
    LlmTimeout,
)

SEND = "/hr_timeoff_assistant/chat/send"
TECH_LEAK_RE = re.compile(r"Traceback|LlmAuthError|LlmTimeout|LlmRateLimited|401|403|429|sk-|api_key", re.I)


def _has_rag_service():
    return find_spec("odoo.addons.hr_timeoff_assistant.services.application.rag_service") is not None


@tagged("post_install", "-at_install", "hta_error_paths")
class TestErrorPathsHttp(HttpCase):
    """HTA-32: xác minh phản hồi an toàn khi khóa sai, quá thời gian chờ, hoặc tắt Chroma."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_a = new_test_user(cls.env, login="hta_err_a", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.Conversation = cls.env["hr.timeoff.assistant.conversation"]

    def setUp(self):
        super().setUp()
        self.llm = FakeLlmClient(
            intents={
                "Lương tháng này bao nhiêu?": ("out_of_scope", 0.96),
                "Tôi còn mấy ngày phép năm?": ("data_action", 0.95),
                "Nghỉ cưới được mấy ngày?": ("policy_query", 0.95),
            },
            default_text="Anh/chị còn 5 ngày phép năm.",
        )
        patcher = patch.object(ChatController, "_llm_client", lambda controller, env: self.llm)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _send(self, message, login="hta_err_a"):
        self.authenticate(login, login)
        response = self.url_open(
            SEND,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"message": message}}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertNotIn("error", body, body.get("error"))
        return body["result"]

    def test_wrong_api_key_returns_friendly_vietnamese_error(self):
        """Khóa API sai (401/403) -> trả lỗi thân thiện, không lộ khóa hay traceback."""
        self.llm = FakeLlmClient(fail_with=LlmAuthError("401 Invalid API key sk-live-secret-999"))
        result = self._send("Tôi còn mấy ngày phép năm?")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "PROVIDER_ERROR")
        self.assertIn("anh/chị", result["error"]["message"].lower())
        self.assertNotRegex(json.dumps(result, ensure_ascii=False), TECH_LEAK_RE)
        self.assertEqual(len(self.llm.calls), 1)
        conv = self.Conversation.browse(result["error"]["conversation_id"])
        self.assertEqual(conv.message_ids.mapped("role"), ["user"])

    def test_timeout_does_not_crash_retries_once_and_returns_fallback(self):
        """Quá thời gian chờ -> thử lại đúng 1 lần, không crash, trả câu dự phòng."""
        self.llm = FakeLlmClient(fail_with=LlmTimeout("Read timed out after 20s"))
        result = self._send("Nghỉ cưới được mấy ngày?")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "PROVIDER_TIMEOUT")
        self.assertIn("thử lại", result["error"]["message"].lower())
        self.assertNotRegex(json.dumps(result, ensure_ascii=False), TECH_LEAK_RE)
        self.assertEqual(len(self.llm.calls), 2)
        conv = self.Conversation.browse(result["error"]["conversation_id"])
        self.assertEqual(conv.message_ids.mapped("role"), ["user"])

    def test_rate_limited_and_bad_response_return_friendly_errors(self):
        """429 và phản hồi hỏng -> trả câu dự phòng tiếng Việt, không lộ lỗi kỹ thuật."""
        cases = (
            (LlmRateLimited("429 Too Many Requests"), "PROVIDER_RATE_LIMITED"),
            (LlmBadResponse("Malformed JSON payload"), "PROVIDER_ERROR"),
        )
        for exc, code in cases:
            with self.subTest(code=code):
                self.llm = FakeLlmClient(fail_with=exc)
                result = self._send("Tôi còn mấy ngày phép năm?")
                self.assertEqual(result["status"], "error")
                self.assertEqual(result["error"]["code"], code)
                self.assertIn("anh/chị", result["error"]["message"].lower())
                self.assertNotRegex(json.dumps(result, ensure_ascii=False), TECH_LEAK_RE)

    def test_chroma_down_non_rag_branches_still_run(self):
        """Tắt Chroma (cổng không mở): nhánh ngoài phạm vi và nhánh công cụ vẫn chạy, không lộ lỗi kỹ thuật."""
        with patch.dict(os.environ, {"CHROMA_HOST": "127.0.0.1", "CHROMA_PORT": "1"}):
            refuse = self._send("Lương tháng này bao nhiêu?")
            self.assertEqual(refuse["status"], "ok")
            self.assertEqual(refuse["data"]["answer"], OUT_OF_SCOPE_REPLY)

            tools = self._send("Tôi còn mấy ngày phép năm?")
            self.assertEqual(tools["status"], "ok")
            self.assertTrue(tools["data"]["answer"])
            self.assertNotRegex(json.dumps(tools, ensure_ascii=False), TECH_LEAK_RE)

    @unittest.skipUnless(_has_rag_service(), "Chờ HTA-15/HTA-16 (RAG/Chroma) merge vào main")
    def test_chroma_down_rag_query_returns_fallback(self):
        """Tắt Chroma khi hỏi quy chế -> không crash, trả câu dự phòng tiếng Việt."""
        with patch.dict(os.environ, {"CHROMA_HOST": "127.0.0.1", "CHROMA_PORT": "1"}):
            result = self._send("Nghỉ cưới được mấy ngày?")
            self.assertIn(result["status"], ("ok", "error"))
            self.assertNotRegex(json.dumps(result, ensure_ascii=False), TECH_LEAK_RE)
