"""Kiểm thử HTA-13 — câu trả lời dự phòng (T-CHAT-02, REQ-CHAT-07, NFR-14; SDS 7.4.2).

Python thuần, không cần Odoo. Sự cố được giả lập bằng ``FakeLlmClient(fail_with=...)``.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_fallback
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.fallback import (
    GUIDE_ANY,
    GUIDE_KNOWLEDGE,
    GUIDE_TOOLS,
    KNOWLEDGE_NO_GROUND_REPLY,
    KNOWLEDGE_UNAVAILABLE_REPLY,
    internal_reply,
    provider_reply,
)
from ..application.intent_router import BRANCH_KNOWLEDGE, BRANCH_TOOLS
from ..application.orchestrator import Orchestrator
from ..application.tool_loop import CLARIFY_REPLY
from ..domain.request_edit import no_holidays
from ..ports.llm import (
    LlmAuthError,
    LlmBadResponse,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)

# Nội dung lỗi gốc cố ý chứa chi tiết kỹ thuật: không được lọt sang câu trả lời.
RAW = "401 Unauthorized: invalid key sk-test-123 at api.openai.com"

PROVIDER_ERRORS = [LlmTimeout(RAW), LlmAuthError(RAW), LlmRateLimited(RAW),
                   LlmNotConfigured(RAW), LlmBadResponse(RAW), LlmError(RAW)]
TECHNICAL_WORDS = ("Error", "Traceback", "sk-", "401", "openai", "api.", "PROVIDER_", "exception")


class _FailingTools:
    """Nhánh công cụ có sẵn nhưng mô hình lỗi giữa chừng."""

    today = date(2026, 12, 31)

    is_holiday = staticmethod(no_holidays)

    def __init__(self, exc):
        self.exc = exc

    def available(self):
        return True

    def asks_about_team(self, text):
        return False

    def confirms_dates(self, text, context):
        return False

    def resumed_request(self, text, context):
        return None

    def run(self, text, context):
        raise self.exc


class TestProviderReply(unittest.TestCase):
    def test_each_research_failure_has_its_own_sentence(self):
        # Sáu sự cố ở AI Chatbot Research 7.2, cộng trường hợp chưa cấu hình khóa.
        sentences = [provider_reply(LlmTimeout())[1], provider_reply(LlmAuthError())[1],
                     provider_reply(LlmRateLimited())[1], provider_reply(LlmNotConfigured())[1],
                     CLARIFY_REPLY, KNOWLEDGE_NO_GROUND_REPLY, KNOWLEDGE_UNAVAILABLE_REPLY]
        self.assertEqual(len(set(sentences)), len(sentences))

    def test_code_is_kept_for_the_log(self):
        for exc in PROVIDER_ERRORS:
            self.assertEqual(provider_reply(exc)[0], exc.code, type(exc).__name__)

    def test_no_technical_detail_reaches_the_user(self):
        for exc in PROVIDER_ERRORS:
            for branch in (None, BRANCH_TOOLS, BRANCH_KNOWLEDGE):
                reply = provider_reply(exc, branch)[1]
                for word in TECHNICAL_WORDS:
                    self.assertNotIn(word, reply, (type(exc).__name__, branch))
        for word in TECHNICAL_WORDS:
            self.assertNotIn(word, internal_reply()[1])

    def test_guidance_follows_the_branch(self):
        # REQ-CHAT-07: chỉ cách làm tay — mục Time Off khi hỏi số liệu, bộ phận nhân sự khi hỏi quy chế.
        self.assertTrue(provider_reply(LlmTimeout(), BRANCH_TOOLS)[1].endswith(GUIDE_TOOLS))
        self.assertTrue(provider_reply(LlmTimeout(), BRANCH_KNOWLEDGE)[1].endswith(GUIDE_KNOWLEDGE))
        any_branch = provider_reply(LlmTimeout(), None)[1]
        self.assertTrue(any_branch.endswith(GUIDE_ANY))
        self.assertIn("Time Off", any_branch)
        self.assertIn("nhân sự", any_branch)

    def test_every_provider_reply_gives_a_manual_way(self):
        for exc in PROVIDER_ERRORS:
            reply = provider_reply(exc)[1]
            self.assertTrue("Time Off" in reply or "nhân sự" in reply, type(exc).__name__)

    def test_auth_error_does_not_invite_retry(self):
        # Khóa sai hay hết tiền thì thử lại vô ích (Research 7.2).
        self.assertNotIn("thử lại", provider_reply(LlmAuthError(), BRANCH_TOOLS)[1])
        for exc in (LlmTimeout(), LlmRateLimited(), LlmError()):
            self.assertIn("thử lại", provider_reply(exc)[1], type(exc).__name__)

    def test_internal_error_has_its_own_code(self):
        # Mã riêng để quản trị không nhầm lỗi lập trình với lỗi nhà cung cấp AI (Đô chốt ở PR #39).
        code, reply = internal_reply()
        self.assertEqual(code, "INTERNAL_ERROR")
        self.assertTrue(reply.endswith(GUIDE_ANY))

    def test_not_configured_points_to_administrator(self):
        self.assertIn("quản trị viên", provider_reply(LlmNotConfigured())[1])


class TestWithFakeLlmClient(unittest.TestCase):
    def test_timeout_is_retried_once_then_reaches_fallback(self):
        llm = FakeLlmClient(fail_with=LlmTimeout())
        with self.assertRaises(LlmTimeout) as caught:
            Orchestrator(llm).handle("Tôi còn mấy ngày phép?")
        self.assertEqual([name for name, _ in llm.calls], ["classify", "classify"])
        # Lỗi ở bước phân loại: chưa biết nhánh, câu dự phòng nêu cả hai cách làm tay.
        self.assertIsNone(getattr(caught.exception, "branch", None))
        self.assertTrue(provider_reply(caught.exception)[1].endswith(GUIDE_ANY))

    def test_auth_error_is_not_retried(self):
        llm = FakeLlmClient(fail_with=LlmAuthError())
        with self.assertRaises(LlmAuthError):
            Orchestrator(llm).handle("Tôi còn mấy ngày phép?")
        self.assertEqual(len(llm.calls), 1)

    def test_error_inside_tools_branch_carries_the_branch(self):
        llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95))
        orchestrator = Orchestrator(llm, tools=_FailingTools(LlmRateLimited()))
        with self.assertRaises(LlmRateLimited) as caught:
            orchestrator.handle("Tôi còn mấy ngày phép?")
        self.assertEqual(caught.exception.branch, BRANCH_TOOLS)
        self.assertTrue(provider_reply(caught.exception, caught.exception.branch)[1].endswith(GUIDE_TOOLS))


if __name__ == "__main__":
    unittest.main()
