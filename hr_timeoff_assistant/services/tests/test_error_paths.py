"""Kiểm thử HTA-32 — đường lỗi ở tầng lõi Python (tắt Chroma, khóa sai, quá thời gian chờ).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_error_paths -v
"""

from __future__ import annotations

import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.llm_factory import create_llm_client
from ..application.intent_router import BRANCH_KNOWLEDGE, OUT_OF_SCOPE_REPLY
from ..application.orchestrator import KNOWLEDGE_PENDING_REPLY, TOOLS_PENDING_REPLY, Orchestrator
from ..ports.llm import (
    LlmAuthError,
    LlmBadResponse,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)


class TestLlmErrorPaths(unittest.TestCase):
    """Khóa API sai, quá thời gian chờ, quá tải và chưa cấu hình."""

    def test_wrong_api_key_auth_error_does_not_retry(self):
        llm = FakeLlmClient(fail_with=LlmAuthError("401 Invalid API key sk-secret-123"))
        with self.assertRaises(LlmAuthError) as ctx:
            Orchestrator(llm).handle("Tôi còn bao nhiêu ngày phép?")
        self.assertEqual(ctx.exception.code, "PROVIDER_ERROR")
        self.assertEqual(len(llm.calls), 1, "Lỗi xác thực (401/403) không được thử lại")

    def test_timeout_retries_once_then_raises_provider_timeout(self):
        llm = FakeLlmClient(fail_with=LlmTimeout("quá 20 giây"))
        with self.assertRaises(LlmTimeout) as ctx:
            Orchestrator(llm).handle("Nghỉ cưới được mấy ngày?")
        self.assertEqual(ctx.exception.code, "PROVIDER_TIMEOUT")
        self.assertEqual(len(llm.calls), 2, "Timeout chỉ thử lại đúng 1 lần (1 + MAX_RETRY)")

    def test_rate_limited_and_bad_response_do_not_retry(self):
        cases = (
            (LlmRateLimited("429 Too Many Requests"), "PROVIDER_RATE_LIMITED"),
            (LlmBadResponse("invalid JSON arguments"), "PROVIDER_ERROR"),
        )
        for exc, expected_code in cases:
            with self.subTest(exc=type(exc).__name__):
                llm = FakeLlmClient(fail_with=exc)
                with self.assertRaises(type(exc)) as ctx:
                    Orchestrator(llm).handle("Tôi còn bao nhiêu ngày phép?")
                self.assertEqual(ctx.exception.code, expected_code)
                self.assertEqual(len(llm.calls), 1)

    def test_missing_api_key_or_provider_raises_not_configured(self):
        for provider, api_key in (("", None), ("openai", None), ("openai", "")):
            with self.subTest(provider=provider, api_key=api_key):
                with self.assertRaises(LlmNotConfigured) as ctx:
                    create_llm_client(provider, api_key=api_key)
                self.assertEqual(ctx.exception.code, "PROVIDER_NOT_CONFIGURED")


class TestChromaDownFallback(unittest.TestCase):
    """Tắt Chroma / nhánh RAG không khả dụng: các nhánh dự phòng và nhánh khác vẫn chạy."""

    def test_non_rag_branches_still_run_when_knowledge_branch_is_down(self):
        llm = FakeLlmClient(intents={
            "Lương tháng này của tôi bao nhiêu?": ("out_of_scope", 0.96),
            "Tôi còn mấy ngày phép năm?": ("data_action", 0.95),
        })
        orch = Orchestrator(llm)

        def broken_chroma(text, intent):
            raise ConnectionError("Không kết nối được tới ChromaDB")

        orch._branches[BRANCH_KNOWLEDGE] = broken_chroma

        refuse_res = orch.handle("Lương tháng này của tôi bao nhiêu?")
        self.assertEqual(refuse_res["intent"], "out_of_scope")
        self.assertEqual(refuse_res["answer"], OUT_OF_SCOPE_REPLY)

        tools_res = orch.handle("Tôi còn mấy ngày phép năm?")
        self.assertEqual(tools_res["intent"], "data_action")
        self.assertEqual(tools_res["answer"], TOOLS_PENDING_REPLY)

    def test_knowledge_branch_fallback_returns_friendly_reply_without_crashing(self):
        llm = FakeLlmClient(intents={"Nghỉ cưới được mấy ngày?": ("policy_query", 0.95)})
        res = Orchestrator(llm).handle("Nghỉ cưới được mấy ngày?")
        self.assertEqual(res["intent"], "policy_query")
        self.assertEqual(res["answer"], KNOWLEDGE_PENDING_REPLY)
        self.assertEqual([kind for kind, _ in llm.calls], ["classify"])


if __name__ == "__main__":
    unittest.main()
