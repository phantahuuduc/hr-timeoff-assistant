"""Kiểm thử đơn vị cho kiểm tra kết nối AI (HTA-79; REQ-CORE-03, UC-07)."""

import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..application.connection_test import (
    TEST_SYSTEM_PROMPT,
    TEST_USER_MESSAGE,
    test_llm_connection,
)
from ..ports.llm import (
    LlmAuthError,
    LlmBadResponse,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)


class TestConnectionTest(unittest.TestCase):
    def test_success_reports_model_and_elapsed_ms(self):
        fake = FakeLlmClient(replies=["OK"])
        ticks = iter([10.0, 10.125])

        result = test_llm_connection(
            lambda: fake,
            model_name="deepseek-flash",
            clock=lambda: next(ticks),
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.model, "deepseek-flash")
        self.assertEqual(result.elapsed_ms, 125)
        self.assertIsNone(result.error_code)
        self.assertIn("deepseek-flash", result.message)
        self.assertIn("125 ms", result.message)
        self.assertEqual(len(fake.calls), 1)
        method, payload = fake.calls[0]
        self.assertEqual(method, "generate")
        self.assertEqual(payload["system"], TEST_SYSTEM_PROMPT)
        self.assertEqual(payload["messages"], [{"role": "user", "content": TEST_USER_MESSAGE}])

    def test_detects_model_from_client_when_model_name_omitted(self):
        fake = FakeLlmClient(replies=["OK"])
        fake.model = "gpt-6.2-sol"

        result = test_llm_connection(lambda: fake)

        self.assertTrue(result.ok)
        self.assertEqual(result.model, "gpt-6.2-sol")
        self.assertIn("gpt-6.2-sol", result.message)

    def test_failure_cases_return_vietnamese_reason_without_leaking_secret(self):
        secret = "khoa-bi-mat-khong-duoc-lo-987654"
        cases = (
            (LlmNotConfigured(secret), "PROVIDER_NOT_CONFIGURED", "Chưa cấu hình"),
            (LlmAuthError(f"401 invalid key {secret}"), "PROVIDER_AUTH_ERROR", "không hợp lệ"),
            (LlmRateLimited(f"429 {secret}"), "PROVIDER_RATE_LIMITED", "429"),
            (LlmTimeout(f"timeout {secret}"), "PROVIDER_TIMEOUT", "Quá thời gian chờ"),
            (LlmBadResponse(f"bad json {secret}"), "PROVIDER_BAD_RESPONSE", "không hợp lệ"),
            (LlmError(f"network {secret}"), "PROVIDER_ERROR", "Không thể kết nối"),
            (RuntimeError(f"boom {secret}"), "INTERNAL_ERROR", "lỗi bất ngờ"),
        )
        for exc, expected_code, expected_snippet in cases:
            with self.subTest(exc=type(exc).__name__):
                if isinstance(exc, LlmError):
                    fake = FakeLlmClient(fail_with=exc)
                    factory = lambda f=fake: f  # noqa: E731
                else:
                    def factory(e=exc):
                        raise e
                result = test_llm_connection(factory, model_name="deepseek-flash")
                self.assertFalse(result.ok)
                self.assertEqual(result.error_code, expected_code)
                self.assertIn("Kết nối thất bại", result.message)
                self.assertIn(expected_snippet, result.message)
                self.assertNotIn(secret, result.message)
