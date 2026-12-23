"""Kiểm thử HTA-10 — bản khung Orchestrator. Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_orchestrator
"""

from __future__ import annotations

import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..application.intent_router import OUT_OF_SCOPE_REPLY
from ..application.orchestrator import KNOWLEDGE_PENDING_REPLY, TOOLS_PENDING_REPLY, Orchestrator
from ..ports.llm import LlmNotConfigured, LlmTimeout

CONTRACT_KEYS = {"answer", "citations", "pending_action", "intent", "confidence", "classify_ms",
                 "tool_calls", "token_in", "token_out"}


def orchestrator(intent, confidence=0.95, **kwargs):
    return Orchestrator(FakeLlmClient(intents=lambda text: (intent, confidence), **kwargs))


class TestBranches(unittest.TestCase):
    def test_out_of_scope_gets_refusal(self):
        result = orchestrator("out_of_scope").handle("Lương tháng này bao nhiêu?")
        self.assertEqual(result["answer"], OUT_OF_SCOPE_REPLY)
        self.assertEqual(result["intent"], "out_of_scope")

    def test_policy_query_gets_pending_knowledge_reply(self):
        result = orchestrator("policy_query").handle("Nghỉ cưới mấy ngày?")
        self.assertEqual(result["answer"], KNOWLEDGE_PENDING_REPLY)

    def test_data_action_gets_pending_tools_reply(self):
        result = orchestrator("data_action").handle("Tôi còn mấy ngày phép?")
        self.assertEqual(result["answer"], TOOLS_PENDING_REPLY)

    def test_mixed_mode_answers_tools_then_knowledge(self):
        result = orchestrator("data_action", 0.6).handle("Tôi còn mấy ngày phép, nghỉ 5 ngày có cần báo trước?")
        self.assertEqual(result["answer"], TOOLS_PENDING_REPLY + "\n\n" + KNOWLEDGE_PENDING_REPLY)

    def test_result_follows_send_contract(self):
        result = orchestrator("policy_query").handle("Nghỉ cưới mấy ngày?")
        self.assertEqual(set(result), CONTRACT_KEYS)
        self.assertEqual(result["citations"], [])
        self.assertIsNone(result["pending_action"])


class TestNoInventedAnswers(unittest.TestCase):
    """Nguyên tắc 4: chưa có RAG và công cụ thì không gọi generate để tự bịa câu trả lời."""

    def test_only_classify_is_called(self):
        for intent in ("policy_query", "data_action", "out_of_scope"):
            llm = FakeLlmClient(intents=lambda text, intent=intent: (intent, 0.95))
            Orchestrator(llm).handle("câu bất kỳ")
            self.assertEqual([kind for kind, _ in llm.calls], ["classify"], intent)


class TestProviderErrors(unittest.TestCase):
    def test_errors_reach_the_controller(self):
        for exc in (LlmTimeout("chậm"), LlmNotConfigured("chưa có khóa")):
            with self.assertRaises(type(exc)):
                Orchestrator(FakeLlmClient(fail_with=exc)).handle("Tôi còn mấy ngày phép?")


if __name__ == "__main__":
    unittest.main()
