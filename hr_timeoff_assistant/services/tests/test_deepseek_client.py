"""DeepSeekClient: khuôn gửi đi, khuôn nhận về, đổi lỗi, ủy quyền embedding (HTA-62, DEC-15).

Truy vết: HTA-62 → DEC-15, NFR-04, NFR-14 → SDS 5.1, 9.1 → T-CHAT-02 (lỗi nhà cung cấp ra đúng mã).

Không gọi mạng, không cần khóa, không cần cài gói openai. SDK giả có đúng hình dạng dữ liệu Chat
Completions; lỗi giả có ``__module__`` là ``openai._exceptions`` để giống lỗi thật của SDK.
"""

import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from services.adapters.deepseek_llm import BASE_URL, DeepSeekClient
from services.adapters.llm_factory import create_llm_client
from services.adapters.openai_llm import OpenAIClient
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
        for reason in ("length", "insufficient_system_resource"):
            with self.subTest(reason=reason), self.assertRaises(LlmBadResponse) as caught:
                _client(_reply("Anh/chị còn", finish=reason))[0].generate("hệ thống", USER)
            self.assertIn(reason, str(caught.exception))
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
        cases = ((_sdk_error("AuthenticationError", 401), LlmAuthError),
                 (_sdk_error("PermissionDeniedError", 403), LlmAuthError),
                 (_sdk_error("APIStatusError", 402), LlmAuthError),  # hết số dư
                 (_sdk_error("RateLimitError", 429), LlmRateLimited),
                 (_sdk_error("InternalServerError", 503), LlmError))
        for error, expected in cases:
            client, sdk = _client(error)
            with self.subTest(expected=expected), self.assertRaises(LlmError) as caught:
                client.classify("hỏi")
            self.assertIs(type(caught.exception), expected)
            self.assertIn("DeepSeek", str(caught.exception))
            self.assertNotIn(FAKE_KEY, str(caught.exception))
            self.assertIsNone(caught.exception.__cause__)
            self.assertEqual(len(sdk.requests), 1)

    def test_timeout_is_retried_once(self):
        client, sdk = _client(_timeout(), _timeout())
        with self.assertRaises(LlmTimeout):
            client.classify("hỏi")
        self.assertEqual(len(sdk.requests), 2)

    def test_non_sdk_errors_are_not_swallowed(self):
        with self.assertRaises(KeyError):
            _client(KeyError("lỗi lập trình"))[0].classify("hỏi")


class TestDeepSeekEmbedding(unittest.TestCase):
    def test_goes_to_openai_not_deepseek(self):
        openai_sdk = FakeSdk(SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[1.0, 0.5])]))
        client, sdk = _client(embedder=OpenAIClient(api_key="khoa-khac", sdk_client=openai_sdk))
        self.assertEqual(client.embed(["đoạn văn"]), [[1.0, 0.5]])
        self.assertEqual(openai_sdk.requests[0]["model"], "text-embedding-3-small")
        self.assertEqual(sdk.requests, [])

    def test_timeout_is_not_retried_at_two_levels(self):
        openai_sdk = FakeSdk(*(_timeout() for _ in range(4)))
        client, _ = _client(embedder=OpenAIClient(api_key="khoa-khac", sdk_client=openai_sdk))
        with self.assertRaises(LlmTimeout):
            client.embed(["đoạn văn"])
        self.assertEqual(len(openai_sdk.requests), 2)

    def test_without_openai_key_only_embedding_is_unavailable(self):
        client, _ = _client(_reply("Chào anh/chị."))
        self.assertEqual(client.generate("hệ thống", USER)["text"], "Chào anh/chị.")
        with self.assertRaises(LlmNotConfigured):
            client.embed(["đoạn văn"])


class TestDeepSeekConfiguration(unittest.TestCase):
    def test_factory_keeps_the_two_keys_apart(self):
        client = create_llm_client("deepseek", api_key="khoa-chat", embed_api_key="khoa-embedding")
        self.assertIsInstance(client, DeepSeekClient)
        self.assertEqual((client._api_key, client._embedder._api_key), ("khoa-chat", "khoa-embedding"))
        self.assertIsNone(create_llm_client("deepseek", api_key="khoa-chat")._embedder)
        # Chỉ có khóa embedding thì chưa đủ để chat.
        with self.assertRaises(LlmNotConfigured):
            create_llm_client("deepseek", api_key="", embed_api_key="khoa-embedding")
        # OpenAI tự lo cả hai phần nên bỏ qua khóa embedding riêng.
        self.assertIsInstance(create_llm_client("openai", api_key=FAKE_KEY, embed_api_key="x"), OpenAIClient)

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
