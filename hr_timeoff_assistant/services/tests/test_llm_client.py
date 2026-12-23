"""Kiểm thử HTA-9 — LlmClient và FakeLlmClient. Không gọi mạng, không cần khóa API.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest discover -s services/tests -t .
"""

from __future__ import annotations

import math
import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.llm_factory import create_llm_client, register_provider
from ..ports.llm import (
    INTENT_LABELS,
    LlmAuthError,
    LlmBadResponse,
    LlmClient,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
    coerce_intent,
    parse_tool_arguments,
)

USER = [{"role": "user", "content": "Tôi còn mấy ngày phép?"}]


class FlakyClient(LlmClient):
    """Lớp con tối thiểu: ném lần lượt các lỗi trong ``errors`` rồi mới trả kết quả."""

    def __init__(self, errors):
        self.errors = list(errors)
        self.attempts = 0

    def _step(self, value):
        self.attempts += 1
        if self.errors:
            raise self.errors.pop(0)
        return value

    def _classify(self, text, labels):
        return self._step('{"intent": "data_action", "confidence": 0.9}')

    def _generate(self, system, messages, tools):
        return self._step({"text": "ok"})

    def _embed(self, texts):
        return self._step([[0.0] for _ in texts])


class TestInterfaceContract(unittest.TestCase):
    def test_cannot_instantiate_abstract(self):
        with self.assertRaises(TypeError):
            LlmClient()

    def test_generate_shape(self):
        r = FakeLlmClient(replies=["Anh/chị còn 3 ngày."]).generate("sys", USER)
        self.assertEqual(set(r), {"text", "tool_call", "token_in", "token_out"})
        self.assertEqual(r["text"], "Anh/chị còn 3 ngày.")
        self.assertIsNone(r["tool_call"])
        self.assertGreater(r["token_in"], 0)

    def test_tool_call_arguments_string_is_parsed(self):
        reply = {"tool_call": {"name": "get_leave_balance", "arguments": '{"leave_type_name": null}', "call_id": "c1"}}
        r = FakeLlmClient(replies=[reply]).generate("sys", USER, tools=[{"name": "get_leave_balance"}])
        self.assertEqual(r["tool_call"],
                         {"name": "get_leave_balance", "arguments": {"leave_type_name": None}, "call_id": "c1"})

    def test_tool_call_bad_json_raises(self):
        reply = {"tool_call": {"name": "x", "arguments": "{không phải json"}}
        with self.assertRaises(LlmBadResponse):
            FakeLlmClient(replies=[reply]).generate("sys", USER)

    def test_tool_call_without_name_raises(self):
        with self.assertRaises(LlmBadResponse):
            FakeLlmClient(replies=[{"tool_call": {"arguments": {}}}]).generate("sys", USER)

    def test_messages_are_validated(self):
        fake = FakeLlmClient()
        for bad in ([{"role": "system", "content": "x"}], [{"role": "user", "content": 1}], "user"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fake.generate("sys", bad)
        self.assertEqual(fake.calls, [])  # đầu vào sai thì không gọi mô hình


class TestClassify(unittest.TestCase):
    def test_scripted_intent(self):
        fake = FakeLlmClient(intents={"Tôi còn mấy ngày phép?": "data_action",
                                      "Nghỉ cưới mấy ngày?": ("policy_query", 0.7)})
        self.assertEqual(fake.classify("Tôi còn mấy ngày phép?"), {"intent": "data_action", "confidence": 1.0})
        self.assertEqual(fake.classify("Nghỉ cưới mấy ngày?"), {"intent": "policy_query", "confidence": 0.7})
        self.assertEqual(fake.classify("Thời tiết?")["intent"], "out_of_scope")

    def test_unknown_label_falls_back(self):
        fake = FakeLlmClient(intents=lambda t: "approve_leave")
        self.assertEqual(fake.classify("Duyệt đơn giúp tôi"), {"intent": "out_of_scope", "confidence": 0.0})

    def test_coerce_intent_defensive(self):
        self.assertEqual(coerce_intent("không phải json")["intent"], "out_of_scope")
        self.assertEqual(coerce_intent('["data_action"]')["intent"], "out_of_scope")
        self.assertEqual(coerce_intent({"intent": "data_action", "confidence": 7})["confidence"], 1.0)
        self.assertEqual(coerce_intent({"intent": "data_action", "confidence": "?"})["confidence"], 0.0)
        self.assertEqual(coerce_intent('{"intent": "policy_query", "confidence": 0.85}'),
                         {"intent": "policy_query", "confidence": 0.85})
        self.assertEqual(INTENT_LABELS, ("policy_query", "data_action", "out_of_scope"))


class TestEmbed(unittest.TestCase):
    def test_deterministic_unit_vectors(self):
        fake = FakeLlmClient(embed_dim=16)
        a, b, a2 = fake.embed(["phép năm", "nghỉ ốm", "phép năm"])
        self.assertEqual(a, a2)
        self.assertNotEqual(a, b)
        self.assertEqual(len(a), 16)
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in a)), 1.0, places=9)

    def test_empty_input_does_not_call(self):
        fake = FakeLlmClient()
        self.assertEqual(fake.embed([]), [])
        self.assertEqual(fake.calls, [])


class TestErrorsAndRetry(unittest.TestCase):
    def test_timeout_retried_once_then_ok(self):
        c = FlakyClient([LlmTimeout()])
        self.assertEqual(c.generate("s", USER)["text"], "ok")
        self.assertEqual(c.attempts, 2)

    def test_timeout_twice_gives_up(self):
        c = FlakyClient([LlmTimeout(), LlmTimeout()])
        with self.assertRaises(LlmTimeout) as ctx:
            c.generate("s", USER)
        self.assertEqual(ctx.exception.code, "PROVIDER_TIMEOUT")
        self.assertEqual(c.attempts, 2)  # MAX_RETRY = 1

    def test_auth_and_rate_limit_not_retried(self):
        for exc, code in ((LlmAuthError(), "PROVIDER_ERROR"), (LlmRateLimited(), "PROVIDER_RATE_LIMITED")):
            with self.subTest(code=code):
                c = FlakyClient([exc])
                with self.assertRaises(type(exc)) as ctx:
                    c.classify("x")
                self.assertEqual(ctx.exception.code, code)
                self.assertEqual(c.attempts, 1)

    def test_fake_fail_with_every_call(self):
        fake = FakeLlmClient(fail_with=LlmRateLimited())
        for call in (lambda: fake.classify("x"), lambda: fake.generate("s", USER), lambda: fake.embed(["x"])):
            with self.assertRaises(LlmRateLimited):
                call()

    def test_scripted_error_in_replies(self):
        fake = FakeLlmClient(replies=[LlmTimeout(), "trả lời sau khi thử lại"])
        self.assertEqual(fake.generate("s", USER)["text"], "trả lời sau khi thử lại")
        self.assertEqual([name for name, _ in fake.calls], ["generate", "generate"])

    def test_embed_count_mismatch(self):
        class Broken(FlakyClient):
            def _embed(self, texts):
                return [[0.0]]
        with self.assertRaises(LlmBadResponse):
            Broken([]).embed(["a", "b"])


class TestFactory(unittest.TestCase):
    def test_fake_provider(self):
        self.assertIsInstance(create_llm_client("fake"), FakeLlmClient)

    def test_not_configured(self):
        for provider, key in ((None, "k"), ("", "k"), ("openai", None), ("openai", ""), ("chua-co", "k")):
            with self.subTest(provider=provider, key=key), self.assertRaises(LlmNotConfigured) as ctx:
                create_llm_client(provider, api_key=key)
            self.assertEqual(ctx.exception.code, "PROVIDER_NOT_CONFIGURED")

    def test_registered_provider(self):
        class DemoClient(FakeLlmClient):
            pass
        register_provider("Demo", DemoClient)
        self.assertIsInstance(create_llm_client("demo", api_key="khoa-gia-cho-test"), DemoClient)


class TestFakeRecordsCalls(unittest.TestCase):
    def test_calls_and_default_text(self):
        fake = FakeLlmClient(default_text="Xin lỗi, tôi chưa hiểu.")
        tools = [{"name": "get_leave_balance"}]
        r = fake.generate("hệ thống", USER, tools=tools)
        self.assertEqual(r["text"], "Xin lỗi, tôi chưa hiểu.")
        name, kwargs = fake.calls[0]
        self.assertEqual(name, "generate")
        self.assertEqual(kwargs["tools"], tools)
        self.assertEqual(kwargs["messages"], USER)

    def test_callable_reply_sees_tools(self):
        fake = FakeLlmClient(replies=[lambda s, m, t: {"tool_call": {"name": t[0]["name"], "arguments": {}}}])
        r = fake.generate("s", USER, tools=[{"name": "get_my_leave_requests"}])
        self.assertEqual(r["tool_call"]["name"], "get_my_leave_requests")

    def test_parse_tool_arguments(self):
        self.assertEqual(parse_tool_arguments(None), {})
        self.assertEqual(parse_tool_arguments({"a": 1}), {"a": 1})
        with self.assertRaises(LlmBadResponse):
            parse_tool_arguments("[1, 2]")


if __name__ == "__main__":
    unittest.main()
