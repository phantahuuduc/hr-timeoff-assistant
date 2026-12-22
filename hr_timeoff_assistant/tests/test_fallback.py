# -*- coding: utf-8 -*-
"""HTA-13: Kiểm thử câu trả lời dự phòng tiếng Việt khi AI gặp lỗi bằng FakeLlmClient."""

import re

from odoo.tests.common import TransactionCase, tagged

from ..services.fallback import DEFAULT_FALLBACK_MESSAGE, get_fallback_message
from ..services.llm_client import (
    FakeLlmClient,
    LlmAuthError,
    LlmBadResponse,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)

TECH_LEAK_RE = re.compile(r"Traceback|Exception|Error|401|403|429|sk-|api_key|khóa API", re.I)


@tagged("post_install", "-at_install")
class TestFallbackResponses(TransactionCase):
    """Mỗi lỗi LLM đều có câu tiếng Việt riêng, xưng anh/chị và không lộ lỗi kỹ thuật."""

    def test_each_llm_error_has_distinct_vietnamese_fallback(self):
        cases = [
            LlmNotConfigured("missing key"),
            LlmAuthError("401 unauthorized"),
            LlmRateLimited("429 too many requests"),
            LlmTimeout("timeout after 20s"),
            LlmBadResponse("invalid json"),
        ]
        seen = set()
        for err in cases:
            with self.subTest(err=type(err).__name__):
                client = FakeLlmClient(replies=[err])
                with self.assertRaises(type(err)) as ctx:
                    client.generate("system", [{"role": "user", "content": "Xin chào"}])
                reply = get_fallback_message(ctx.exception)
                self.assertTrue(reply)
                self.assertIn("anh/chị", reply.lower())
                self.assertNotIn(reply, seen, "Mỗi lỗi phải có câu dự phòng riêng")
                seen.add(reply)
                self.assertNotRegex(reply, TECH_LEAK_RE)

    def test_unknown_exception_returns_safe_default(self):
        reply = get_fallback_message(RuntimeError("internal db crash"))
        self.assertEqual(reply, DEFAULT_FALLBACK_MESSAGE)
        self.assertIn("anh/chị", reply.lower())
        self.assertNotRegex(reply, TECH_LEAK_RE)
