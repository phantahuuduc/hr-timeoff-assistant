"""DeepSeekClient: khuôn gửi đi, khuôn nhận về, đổi lỗi (HTA-62, DEC-15).

Truy vết: HTA-62 → DEC-15, NFR-04, NFR-14 → SDS 5.1, 9.1 → T-CHAT-02 (lỗi nhà cung cấp ra đúng mã).

Không gọi mạng, không cần khóa, không cần cài gói openai. SDK giả có đúng hình dạng dữ liệu Chat
Completions; lỗi giả có ``__module__`` là ``openai._exceptions`` để giống lỗi thật của SDK.
"""

import json
import os
import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from services.adapters import deepseek_llm
from services.adapters.deepseek_llm import BASE_URL, MAX_ATTEMPTS, DeepSeekClient
from services.adapters.llm_factory import create_llm_client
from services.application.tool_loop import ToolLoop
from services.application.tool_registry import ToolRegistry
from services.ports.call_log import CallLog
from services.ports.llm import (
    CLASSIFY_PROMPT,
    LlmAuthError,
    LlmBadResponse,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)
from services.tests.fakes import fake_context

FAKE_KEY = "khoa-gia-cho-test"
USER = [{"role": "user", "content": "Tôi còn mấy ngày phép?"}]
TOOL = {"name": "get_balance", "description": "Số dư phép", "parameters": {"type": "object", "properties": {}}}


def _sdk_error(name, status=None, base=Exception):
    err = type(name, (base,), {"__module__": "openai._exceptions"})(f"key {FAKE_KEY} is invalid")
    if status:
        err.status_code = status
    return err


def _timeout():
    connection = type("APIConnectionError", (Exception,), {"__module__": "openai._exceptions"})
    return _sdk_error("APITimeoutError", base=connection)


def _call(name, arguments, call_id="c1"):
    return SimpleNamespace(id=call_id, type="function", function=SimpleNamespace(name=name, arguments=arguments))


def _reply(content=None, calls=None, finish="stop"):
    message = SimpleNamespace(role="assistant", content=content, tool_calls=calls)
    return SimpleNamespace(choices=[SimpleNamespace(index=0, finish_reason=finish, message=message)],
                           usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7))


class FakeSdk:
    """Ghi lại tham số mỗi lần gọi; trả lần lượt các phần tử trong ``results`` (ngoại lệ thì ném)."""

    def __init__(self, *results):
        self.results = list(results)
        self.requests = []
        create = SimpleNamespace(create=self._create)
        self.chat = SimpleNamespace(completions=create)
        self.embeddings = create

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        result = self.results.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


def _client(*results, **kwargs):
    sdk = FakeSdk(*results)
    return DeepSeekClient(api_key=FAKE_KEY, sdk_client=sdk, **kwargs), sdk


class TestDeepSeekClassify(unittest.TestCase):
    def test_asks_for_json_without_thinking(self):
        client, sdk = _client(_reply('{"intent": "data_action", "confidence": 0.9}'))
        self.assertEqual(client.classify("tôi còn mấy ngày phép"), {"intent": "data_action", "confidence": 0.9})
        request = sdk.requests[0]
        self.assertEqual(request["extra_body"], {"thinking": {"type": "disabled"}})
        self.assertEqual(request["response_format"], {"type": "json_object"})
        self.assertEqual(request["temperature"], 0)
        self.assertEqual(request["messages"], [{"role": "system", "content": CLASSIFY_PROMPT},
                                               {"role": "user", "content": "tôi còn mấy ngày phép"}])
        # Chế độ json_object đòi chữ "JSON" có trong prompt, thiếu là lỗi 400.
        self.assertIn("JSON", CLASSIFY_PROMPT)

    def test_blank_or_truncated_is_an_error_not_a_refusal(self):
        for reply in (_reply("   "), _reply(None), _reply('{"intent":"data_ac', finish="length")):
            with self.subTest(reply=reply), self.assertRaises(LlmBadResponse):
                _client(reply)[0].classify("Tôi còn mấy ngày phép?")


class TestDeepSeekGenerate(unittest.TestCase):
    def test_returns_first_tool_call_and_tokens(self):
        calls = [_call("get_balance", '{"year": 2026}'), _call("other", "{}", "c2")]
        client, sdk = _client(_reply(None, calls, "tool_calls"))
        self.assertEqual(client.generate("hệ thống", USER, [TOOL]), {
            "text": "", "token_in": 11, "token_out": 7,
            "tool_call": {"name": "get_balance", "arguments": {"year": 2026}, "call_id": "c1"}})
        self.assertEqual(sdk.requests[0]["tools"], [{"type": "function", "function": TOOL}])

    def test_settings_apply_to_answers_but_not_to_classification(self):  # HTA-78
        client, sdk = _client(_reply('{"intent": "data_action", "confidence": 0.9}'), _reply("Còn 9 ngày."),
                              temperature=0.0, max_output_tokens=500)
        client.classify("tôi còn mấy ngày phép")
        client.generate("hệ thống", USER)
        classify, generate = sdk.requests
        self.assertEqual((classify["temperature"], classify["max_tokens"]), (0, 200))
        self.assertEqual((generate["temperature"], generate["max_tokens"]), (0.0, 500))

        client, sdk = _client(_reply('{"intent": "data_action", "confidence": 0.9}'), _reply("Còn 9 ngày."),
                              temperature=0.8)
        client.classify("tôi còn mấy ngày phép")
        client.generate("hệ thống", USER)
        self.assertEqual([request["temperature"] for request in sdk.requests], [0, 0.8])

    def test_without_settings_nothing_extra_is_sent(self):
        client, sdk = _client(_reply("Còn 9 ngày."))
        client.generate("hệ thống", USER)
        self.assertNotIn("temperature", sdk.requests[0])
        self.assertEqual(sdk.requests[0]["max_tokens"], 2048)

    def test_tool_result_is_sent_back(self):
        history = [
            *USER,
            {"role": "assistant", "content": "", "tool_call": {
                "name": "get_balance", "arguments": {"năm": 2026}, "call_id": "c1"}},
            {"role": "tool", "content": '{"left": 9}', "name": "get_balance", "call_id": "c1"},
        ]
        client, sdk = _client(_reply("Còn 9 ngày."))
        out = client.generate("hệ thống", history)
        self.assertEqual((out["text"], out["tool_call"]), ("Còn 9 ngày.", None))
        self.assertNotIn("tools", sdk.requests[0])
        self.assertEqual(sdk.requests[0]["messages"], [
            {"role": "system", "content": "hệ thống"},
            USER[0],
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "get_balance", "arguments": '{"năm": 2026}'}}]},
            {"role": "tool", "tool_call_id": "c1", "content": '{"left": 9}'},
        ])

    def test_incomplete_answer_is_not_returned(self):
        for reason, attempts in (("length", 1), ("insufficient_system_resource", MAX_ATTEMPTS)):
            client, sdk = _client(*[_reply("Anh/chị còn", finish=reason)] * MAX_ATTEMPTS)
            with self.subTest(reason=reason), _no_pause(), self.assertRaises(LlmBadResponse) as caught:
                client.generate("hệ thống", USER)
            self.assertIn(reason, str(caught.exception))
            self.assertEqual(len(sdk.requests), attempts)
        with self.assertRaises(LlmBadResponse):
            _client(SimpleNamespace(choices=[], usage=None))[0].generate("hệ thống", USER)

    def test_whole_tool_loop(self):
        registry = ToolRegistry()
        seen = []

        @registry.tool(name="get_balance", description="Số dư phép", schema=TOOL["parameters"])
        def balance(ctx, **kwargs):
            seen.append(kwargs)
            return {"left": 9}

        client, sdk = _client(_reply(None, [_call("get_balance", "{}")], "tool_calls"), _reply("Còn 9 ngày."))
        out = ToolLoop(client, registry, fake_context(), _NullLog()).run("Tôi còn mấy ngày phép?")
        self.assertEqual((out["answer"], seen), ("Còn 9 ngày.", [{}]))
        self.assertEqual([m["role"] for m in sdk.requests[1]["messages"]], ["system", "user", "assistant", "tool"])
        self.assertEqual(json.loads(sdk.requests[1]["messages"][-1]["content"])["left"], 9)


class _NullLog(CallLog):
    def record(self, *args, **kwargs):
        pass


class TestDeepSeekErrors(unittest.TestCase):
    def test_sdk_errors_become_port_errors_without_key(self):
        cases = ((_sdk_error("AuthenticationError", 401), LlmAuthError, 1),
                 (_sdk_error("PermissionDeniedError", 403), LlmAuthError, 1),
                 (_sdk_error("APIStatusError", 402), LlmAuthError, 1),  # hết số dư
                 (_sdk_error("RateLimitError", 429), LlmRateLimited, 1),
                 (_sdk_error("InternalServerError", 503), LlmError, MAX_ATTEMPTS),
                 (_timeout(), LlmTimeout, MAX_ATTEMPTS))
        for error, expected, attempts in cases:
            client, sdk = _client(*[error] * MAX_ATTEMPTS)
            with self.subTest(expected=expected), _no_pause(), self.assertRaises(LlmError) as caught:
                client.classify("hỏi")
            self.assertIs(type(caught.exception), expected)
            self.assertIn("DeepSeek", str(caught.exception))
            self.assertNotIn(FAKE_KEY, str(caught.exception))
            self.assertIsNone(caught.exception.__cause__)
            self.assertEqual(len(sdk.requests), attempts)

    def test_non_sdk_errors_are_not_swallowed(self):
        with self.assertRaises(KeyError):
            _client(KeyError("lỗi lập trình"))[0].classify("hỏi")


class TestDeepSeekRetry(unittest.TestCase):
    """29/12/2026: DeepSeek trả 500 cho 7/33 lượt gọi, có lượt 15 giây sau mới báo lỗi."""

    def test_server_errors_are_retried_until_an_answer(self):
        client, sdk = _client(_sdk_error("InternalServerError", 500), _timeout(),
                              _reply("dở", finish="insufficient_system_resource"), _reply("Còn 9 ngày."))
        with _no_pause():
            self.assertEqual(client.generate("hệ thống", USER)["text"], "Còn 9 ngày.")
        self.assertEqual(len(sdk.requests), 4)

    def test_slow_request_gets_a_parallel_one(self):
        sdk = _SlowFirst(_reply("Còn 9 ngày."))
        self.addCleanup(sdk.release.set)
        with mock.patch.object(deepseek_llm, "HEDGE_AFTER", 0.02):
            out = DeepSeekClient(api_key=FAKE_KEY, sdk_client=sdk).generate("hệ thống", USER)
        self.assertEqual((out["text"], len(sdk.requests)), ("Còn 9 ngày.", 2))

    def test_rate_limit_on_the_parallel_request_does_not_lose_the_first(self):
        sdk = _SlowFirst(_sdk_error("RateLimitError", 429), first=_reply("Còn 9 ngày."))
        self.addCleanup(sdk.release.set)
        with mock.patch.object(deepseek_llm, "HEDGE_AFTER", 0.02):
            threading.Timer(0.2, sdk.release.set).start()
            out = DeepSeekClient(api_key=FAKE_KEY, sdk_client=sdk).generate("hệ thống", USER)
        # Bị 429 thì thôi gửi thêm, nhưng vẫn chờ lượt đầu.
        self.assertEqual((out["text"], len(sdk.requests)), ("Còn 9 ngày.", 2))

    def test_timeout_covers_all_attempts_together(self):  # NFR-04
        sdk = _SlowFirst(None, always_slow=True)
        self.addCleanup(sdk.release.set)
        client = DeepSeekClient(api_key=FAKE_KEY, sdk_client=sdk)
        client.TIMEOUT = 0.2
        start = time.monotonic()
        with mock.patch.object(deepseek_llm, "HEDGE_AFTER", 0.02), _no_pause(), self.assertRaises(LlmTimeout):
            client.classify("hỏi")
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(len(sdk.requests), MAX_ATTEMPTS)


def _no_pause():
    return mock.patch.object(deepseek_llm, "RETRY_PAUSE", 0)


class _SlowFirst(FakeSdk):
    """Lượt đầu (hoặc mọi lượt) treo tới khi test gọi ``release.set()``."""

    def __init__(self, *results, first=None, always_slow=False):
        super().__init__(*results)
        self.first, self.always_slow, self.release = first, always_slow, threading.Event()

    def _create(self, **kwargs):
        if self.requests and not self.always_slow:
            return super()._create(**kwargs)
        self.requests.append(kwargs)
        self.release.wait(10)
        return self.first


class TestDeepSeekEmbedding(unittest.TestCase):
    def test_deepseek_never_embeds(self):
        """DEC-18: vector lấy từ bootstrap.embedding_service, không gửi đoạn quy chế sang DeepSeek."""
        client, sdk = _client()
        with self.assertRaises(LlmNotConfigured):
            client.embed(["đoạn văn"])
        self.assertEqual(sdk.requests, [])


class TestDeepSeekConfiguration(unittest.TestCase):
    def test_factory_needs_the_deepseek_key(self):
        client = create_llm_client("deepseek", api_key="khoa-chat")
        self.assertIsInstance(client, DeepSeekClient)
        self.assertEqual(client._api_key, "khoa-chat")
        with self.assertRaises(LlmNotConfigured):
            create_llm_client("deepseek", api_key="")

    def test_sdk_points_to_deepseek_without_its_own_retry(self):
        built = []
        fake_openai = SimpleNamespace(OpenAI=lambda **kwargs: built.append(kwargs) or FakeSdk(_reply("Chào.")))
        with mock.patch.dict(sys.modules, {"openai": fake_openai}):
            DeepSeekClient(api_key=FAKE_KEY).generate("hệ thống", USER)
        self.assertEqual(built, [{"api_key": FAKE_KEY, "base_url": BASE_URL, "timeout": 20, "max_retries": 0}])

    def test_model_can_be_changed_without_code(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_MODEL": ""}):
            self.assertEqual(DeepSeekClient(api_key=FAKE_KEY).model, "deepseek-flash")
        with mock.patch.dict(os.environ, {"DEEPSEEK_MODEL": "mo-hinh-khac"}):
            self.assertEqual(DeepSeekClient(api_key=FAKE_KEY).model, "mo-hinh-khac")

    def test_sdk_not_installed_is_not_configured(self):
        with mock.patch.dict(sys.modules, {"openai": None}), self.assertRaises(LlmNotConfigured):
            DeepSeekClient(api_key=FAKE_KEY).classify("hỏi")


if __name__ == "__main__":
    unittest.main()
