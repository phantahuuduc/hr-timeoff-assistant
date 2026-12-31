"""HTA-62: OpenAIClient gọi đúng SDK openai và đổi lỗi đúng mã (DEC-02, SDS 9.1).

Truy vết: HTA-62 → DEC-02, NFR-04 → SDS 5.1, 9.1, phụ lục A → T-CHAT-02 (lỗi nhà cung cấp ra đúng mã).

Không gọi mạng, không cần khóa, không cần cài gói openai: SDK được thay bằng bản giả có
đúng hình dạng dữ liệu Responses API của openai 3.66.0 (``output`` gồm phần tử ``message`` và
``function_call``, ``usage.input_tokens``) và Embeddings API (``data[i].embedding``). Lỗi giả có
``__module__`` là ``openai._exceptions`` để giống lỗi thật của SDK.
"""

import json
import os
import sys
import unittest
from datetime import date
from types import SimpleNamespace
from unittest import mock

from services.adapters.llm_factory import create_llm_client
from services.adapters.openai_llm import OpenAIClient, to_openai_input, translate_openai_error
from services.application.tool_loop import ToolLoop
from services.application.tool_registry import ToolRegistry
from services.ports.call_log import CallLog
from services.ports.llm import (
    CLASSIFY_PROMPT,
    INTENT_LABELS,
    LlmAuthError,
    LlmBadResponse,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)
from services.tests.fakes import fake_context

FAKE_KEY = "khoa-gia-cho-test"


# ------------------------------------------------------------------ SDK giả


APIError = type("APIError", (Exception,), {"__module__": "openai._exceptions"})
APIConnectionError = type("APIConnectionError", (APIError,), {"__module__": "openai._exceptions"})
APITimeoutError = type("APITimeoutError", (APIConnectionError,), {"__module__": "openai._exceptions"})
APIStatusError = type("APIStatusError", (APIError,), {"__module__": "openai._exceptions"})


def _status_error(name, status):
    cls = type(name, (APIStatusError,), {"__module__": "openai._exceptions"})
    err = cls("Incorrect API key provided: sk-abc***xyz")  # câu gốc giống OpenAI, có một phần khóa
    err.status_code = status
    return err


def _response(text=None, calls=(), input_tokens=11, output_tokens=7, refusal=None, incomplete=None):
    """Kết quả ``responses.create``: danh sách ``output`` gồm tin nhắn và lời gọi công cụ."""
    output = []
    parts = []
    if text is not None:
        parts.append(SimpleNamespace(type="output_text", text=text))
    if refusal is not None:
        parts.append(SimpleNamespace(type="refusal", refusal=refusal))
    if parts:
        output.append(SimpleNamespace(type="message", role="assistant", content=parts))
    output.extend(calls)
    details = SimpleNamespace(reason=incomplete) if incomplete else None
    return SimpleNamespace(output=output, incomplete_details=details,
                           status="incomplete" if incomplete else "completed",
                           usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens))


def _function_call(name, arguments, call_id="call_1"):
    return SimpleNamespace(type="function_call", name=name, arguments=arguments, call_id=call_id, id="fc_1")


class FakeSdk:
    """Ghi lại tham số mỗi lần gọi; trả lần lượt các phần tử trong ``results`` (ngoại lệ thì ném)."""

    def __init__(self, *results):
        self.results = list(results)
        self.requests = []
        self.responses = SimpleNamespace(create=self._create)
        self.embeddings = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        result = self.results.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


def _client(*results, **kwargs):
    sdk = FakeSdk(*results)
    return OpenAIClient(api_key=FAKE_KEY, sdk_client=sdk, **kwargs), sdk


# ------------------------------------------------------------------ test


class TestOpenAIClassify(unittest.TestCase):
    def test_uses_classify_prompt_luna_and_json_mode(self):
        client, sdk = _client(_response('{"intent": "data_action", "confidence": 0.93}'))
        self.assertEqual(client.classify("tôi còn mấy ngày phép"), {"intent": "data_action", "confidence": 0.93})
        req = sdk.requests[0]
        self.assertEqual(req["model"], "gpt-6-luna")
        fmt = req["text"]["format"]
        self.assertEqual(fmt["type"], "json_schema")
        self.assertIs(fmt["strict"], True)
        self.assertEqual(fmt["schema"]["properties"]["intent"]["enum"], list(INTENT_LABELS))
        self.assertEqual(sorted(fmt["schema"]["required"]), ["confidence", "intent", "question"])
        self.assertIs(fmt["schema"]["additionalProperties"], False)
        self.assertEqual(req["instructions"], CLASSIFY_PROMPT)
        self.assertEqual(req["input"], "tôi còn mấy ngày phép")
        self.assertIs(req["store"], False)

    def test_empty_output_is_an_error_not_out_of_scope(self):
        # Hết max_output_tokens thì không có chữ nào; trước đây thành out_of_scope và từ chối nhầm.
        client, _ = _client(_response(incomplete="max_output_tokens"))
        with self.assertRaises(LlmBadResponse) as caught:
            client.classify("Tôi còn mấy ngày phép?")
        self.assertIn("max_output_tokens", str(caught.exception))
        client, _ = _client(_response(text="   "))
        with self.assertRaises(LlmBadResponse):
            client.classify("Tôi còn mấy ngày phép?")

    def test_truncated_output_is_an_error_not_out_of_scope(self):
        # Góp ý của Đô ở PR #36: JSON dở dang do bị cắt không được thành out_of_scope.
        client, _ = _client(_response(text='{"intent":"data_ac', incomplete="max_output_tokens"))
        with self.assertRaises(LlmBadResponse) as caught:
            client.classify("Tôi còn mấy ngày phép?")
        self.assertIn("max_output_tokens", str(caught.exception))

    def test_classify_records_token_usage(self):
        client, _ = _client(_response(text='{"intent": "data_action", "confidence": 0.9}',
                                      input_tokens=40, output_tokens=18))
        client.classify("Tôi còn mấy ngày phép?")
        self.assertEqual(client.last_classify_usage, (40, 18))

    def test_broken_json_falls_back_to_out_of_scope(self):
        client, _ = _client(_response("không phải json"))
        self.assertEqual(client.classify("abc"), {"intent": "out_of_scope", "confidence": 0.0})


class TestOpenAIGenerate(unittest.TestCase):
    def test_plain_answer_and_tokens(self):
        client, sdk = _client(_response("Anh/chị còn 5 ngày phép.", input_tokens=120, output_tokens=9))
        out = client.generate("hệ thống", [{"role": "user", "content": "còn mấy ngày"}])
        self.assertEqual(out, {"text": "Anh/chị còn 5 ngày phép.", "tool_call": None, "token_in": 120, "token_out": 9})
        req = sdk.requests[0]
        self.assertEqual(req["model"], "gpt-6.2-sol")
        self.assertEqual(req["instructions"], "hệ thống")
        self.assertEqual(req["input"], [{"role": "user", "content": "còn mấy ngày"}])
        self.assertIs(req["store"], False)
        # Không có công cụ thì không gửi tools, cũng không gửi parallel_tool_calls.
        self.assertNotIn("tools", req)
        self.assertNotIn("parallel_tool_calls", req)

    def test_token_limit_applies_to_answers_only_and_no_temperature_is_sent(self):  # HTA-78
        client, sdk = _client(_response('{"intent": "data_action", "confidence": 0.9}'), _response("Còn 5 ngày."),
                              max_output_tokens=600)
        client.classify("tôi còn mấy ngày phép")
        client.generate("hệ thống", [{"role": "user", "content": "Tôi còn mấy ngày phép?"}])
        self.assertEqual([request["max_output_tokens"] for request in sdk.requests], [2048, 600])
        for request in sdk.requests:
            self.assertNotIn("temperature", request)

    def test_truncated_answer_is_not_returned_as_complete(self):
        # Góp ý của Đô ở PR #36: câu trả lời bị cắt không được trả như câu hoàn chỉnh.
        client, _ = _client(_response("Anh/chị còn 5 ngày phép, ngoài ra", incomplete="max_output_tokens"))
        with self.assertRaises(LlmBadResponse):
            client.generate("hệ thống", [{"role": "user", "content": "còn mấy ngày"}])

    def test_tool_call_is_parsed_and_tools_declared_strict(self):
        declaration = {"name": "get_leave_balance", "description": "Số dư phép", "parameters": {
            "type": "object", "properties": {"leave_type_name": {"type": "string"}},
            "required": [], "additionalProperties": False}}
        call = _function_call("get_leave_balance", '{"leave_type_name": "Phép năm"}', "call_9")
        client, sdk = _client(_response(calls=[call]))
        out = client.generate("hệ thống", [{"role": "user", "content": "còn mấy ngày"}], [declaration])
        self.assertEqual(out["tool_call"], {"name": "get_leave_balance",
                                            "arguments": {"leave_type_name": "Phép năm"}, "call_id": "call_9"})
        self.assertEqual(out["text"], "")
        req = sdk.requests[0]
        self.assertEqual(req["tools"], [{
            "type": "function", "name": "get_leave_balance", "description": "Số dư phép", "strict": True,
            # SDS 5.1: strict=True. Tham số tùy chọn thành "chuỗi hoặc null" và vẫn phải nằm trong required.
            "parameters": {"type": "object", "properties": {"leave_type_name": {"type": ["string", "null"]}},
                           "required": ["leave_type_name"], "additionalProperties": False},
        }])
        self.assertIs(req["parallel_tool_calls"], False)

    def test_strict_keeps_required_and_extends_enum_with_null(self):
        declaration = {"name": "get_my_leave_requests", "description": "Đơn của tôi", "parameters": {
            "type": "object", "required": ["date_from"], "additionalProperties": False, "properties": {
                "date_from": {"type": "string", "format": "date"},
                "state": {"type": "string", "enum": ["confirm", "validate"]}}}}
        client, sdk = _client(_response("ok"))
        client.generate("s", [{"role": "user", "content": "x"}], [declaration])
        params = sdk.requests[0]["tools"][0]["parameters"]
        self.assertEqual(params["properties"]["date_from"], {"type": "string", "format": "date"})
        expected_state = {"type": ["string", "null"], "enum": ["confirm", "validate", None]}
        self.assertEqual(params["properties"]["state"], expected_state)
        self.assertEqual(params["required"], ["date_from", "state"])
        # Không sửa lây sang khai báo gốc của ToolRegistry.
        self.assertEqual(declaration["parameters"]["properties"]["state"]["type"], "string")

    def test_tool_history_is_converted_for_second_turn(self):
        # Đúng dạng lịch sử mà ToolLoop dựng cho lượt thứ hai (services/tool_loop.py).
        history = [
            {"role": "user", "content": "còn mấy ngày"},
            {"role": "assistant", "content": "", "tool_call": {"name": "get_leave_balance",
                                                              "arguments": {"leave_type_name": "Phép năm"},
                                                              "call_id": "call_9"}},
            {"role": "tool", "content": '{"remaining": 5}', "name": "get_leave_balance", "call_id": "call_9"},
        ]
        client, sdk = _client(_response("Còn 5 ngày."))
        client.generate("hệ thống", history)
        sent = sdk.requests[0]["input"]
        self.assertEqual(len(sent), 3)  # tin nhắn assistant rỗng không được gửi thành phần tử riêng
        self.assertEqual(sent[0], {"role": "user", "content": "còn mấy ngày"})
        self.assertEqual(sent[1]["type"], "function_call")
        self.assertEqual(sent[1]["call_id"], "call_9")
        self.assertEqual(json.loads(sent[1]["arguments"]), {"leave_type_name": "Phép năm"})
        self.assertEqual(sent[2], {"type": "function_call_output", "call_id": "call_9", "output": '{"remaining": 5}'})

    def test_arguments_not_json_is_bad_response(self):
        client, _ = _client(_response(calls=[_function_call("get_leave_balance", "{không phải json")]))
        with self.assertRaises(LlmBadResponse):
            client.generate("hệ thống", [{"role": "user", "content": "x"}], [{"name": "get_leave_balance"}])

    def test_refusal_text_is_returned(self):
        client, _ = _client(_response(refusal="Tôi không thể giúp việc này."))
        out = client.generate("s", [{"role": "user", "content": "x"}])
        self.assertEqual(out["text"], "Tôi không thể giúp việc này.")

    def test_empty_output_gives_empty_text(self):
        # Hết trần token khi đang suy luận: không có phần tử message nào. ToolLoop xử lý chuỗi rỗng.
        client, _ = _client(SimpleNamespace(output=[], usage=None))
        self.assertEqual(client.generate("s", [{"role": "user", "content": "x"}])["text"], "")


class TestOpenAIEmbed(unittest.TestCase):
    def test_vectors_follow_input_order(self):
        data = [SimpleNamespace(index=1, embedding=[0.0, 1.0]), SimpleNamespace(index=0, embedding=[1.0, 0.0])]
        client, sdk = _client(SimpleNamespace(data=data))
        self.assertEqual(client.embed(["a", "b"]), [[1.0, 0.0], [0.0, 1.0]])
        self.assertEqual(sdk.requests[0], {"model": "text-embedding-3-small", "input": ["a", "b"]})


class TestOpenAIErrors(unittest.TestCase):
    def test_auth_error_hides_key_fragment(self):
        client, _ = _client(_status_error("AuthenticationError", 401))
        with self.assertRaises(LlmAuthError) as ctx:
            client.classify("x")
        self.assertEqual(ctx.exception.code, "PROVIDER_ERROR")
        self.assertNotIn("sk-", str(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)  # không giữ lỗi gốc để khỏi lộ khóa qua traceback
        self.assertIn("401", str(ctx.exception))

    def test_permission_denied_is_auth_error(self):
        client, _ = _client(_status_error("PermissionDeniedError", 403))
        with self.assertRaises(LlmAuthError):
            client.classify("x")

    def test_rate_limit_is_not_retried(self):
        client, sdk = _client(_status_error("RateLimitError", 429), _response('{"intent": "policy_query"}'))
        with self.assertRaises(LlmRateLimited) as ctx:
            client.classify("x")
        self.assertEqual(ctx.exception.code, "PROVIDER_RATE_LIMITED")
        self.assertEqual(len(sdk.requests), 1)

    def test_timeout_is_retried_once_then_succeeds(self):
        client, sdk = _client(APITimeoutError("hết giờ"), _response("Được."))
        self.assertEqual(client.generate("s", [{"role": "user", "content": "x"}])["text"], "Được.")
        self.assertEqual(len(sdk.requests), 2)

    def test_timeout_twice_raises_provider_timeout(self):
        client, sdk = _client(APITimeoutError("1"), APITimeoutError("2"), _response("không tới"))
        with self.assertRaises(LlmTimeout) as ctx:
            client.generate("s", [{"role": "user", "content": "x"}])
        self.assertEqual(ctx.exception.code, "PROVIDER_TIMEOUT")
        self.assertEqual(len(sdk.requests), 2)

    def test_other_sdk_errors_become_provider_error(self):
        for err in (_status_error("InternalServerError", 500), _status_error("BadRequestError", 400),
                    APIConnectionError("mất mạng")):
            with self.subTest(error=type(err).__name__):
                client, _ = _client(err)
                with self.assertRaises(LlmError) as ctx:
                    client.classify("x")
                self.assertIs(type(ctx.exception), LlmError)
                self.assertEqual(ctx.exception.code, "PROVIDER_ERROR")

    def test_non_sdk_errors_are_not_swallowed(self):
        # Lỗi lập trình của chính module phải lộ ra, không bị che thành lỗi nhà cung cấp.
        self.assertIsNone(translate_openai_error(KeyError("x")))
        client, _ = _client(KeyError("x"))
        with self.assertRaises(KeyError):
            client.classify("x")


class TestOpenAIWithToolLoop(unittest.TestCase):
    """Nối OpenAIClient với sổ công cụ (HTA-18): với strict=True mô hình luôn điền đủ tham số,
    tham số tùy chọn không dùng thì điền null; công cụ phải nhận như khi không truyền."""

    def test_null_optional_argument_reaches_tool_as_missing(self):
        class NullLog(CallLog):
            def record(self, *args, **kwargs):
                pass

        registry = ToolRegistry()
        received = []

        @registry.tool(name="get_leave_balance", description="Số dư phép của chính người hỏi.",
                       schema={"type": "object", "properties": {"leave_type_name": {"type": "string"}}})
        def get_leave_balance(ctx, leave_type_name=None):
            received.append(leave_type_name)
            return {"remaining": 5}

        client, sdk = _client(
            _response(calls=[_function_call("get_leave_balance", '{"leave_type_name": null}', "call_1")]),
            _response("Anh/chị còn 5 ngày phép."),
        )
        loop = ToolLoop(client, registry, fake_context(today=date(2027, 1, 4)), NullLog())
        out = loop.run("Tôi còn mấy ngày phép?")
        self.assertEqual(received, [None])
        self.assertEqual(out["answer"], "Anh/chị còn 5 ngày phép.")
        second = sdk.requests[1]["input"]
        kinds = [i.get("type", "message") for i in second]
        self.assertEqual(kinds, ["message", "function_call", "function_call_output"])
        self.assertEqual(json.loads(second[2]["output"]), {"remaining": 5})


class TestOpenAIConfiguration(unittest.TestCase):
    def test_factory_builds_client_without_network(self):
        client = create_llm_client("openai", api_key=FAKE_KEY)
        self.assertIsInstance(client, OpenAIClient)
        self.assertIsNone(client._sdk_client)  # SDK chỉ được tạo khi gọi thật

    def test_missing_key_is_not_configured(self):
        for key in (None, ""):
            with self.subTest(key=key), self.assertRaises(LlmNotConfigured):
                create_llm_client("openai", api_key=key)

    def test_models_follow_dec02_and_can_be_overridden(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for env in ("OPENAI_MODEL_GENERATE", "OPENAI_MODEL_CLASSIFY", "OPENAI_MODEL_EMBED"):
                os.environ.pop(env, None)
            self.assertEqual(OpenAIClient(api_key=FAKE_KEY).models,
                             {"generate": "gpt-6.2-sol", "classify": "gpt-6-luna", "embed": "text-embedding-3-small"})
            os.environ["OPENAI_MODEL_GENERATE"] = "gpt-6-sol"
            self.assertEqual(OpenAIClient(api_key=FAKE_KEY).models["generate"], "gpt-6-sol")

    def test_sdk_not_installed_is_not_configured(self):
        client = OpenAIClient(api_key=FAKE_KEY)
        with mock.patch.dict(sys.modules, {"openai": None}), self.assertRaises(LlmNotConfigured):
            client.classify("x")

    def test_plain_messages_pass_through(self):
        self.assertEqual(to_openai_input({"role": "user", "content": "chào"}), [{"role": "user", "content": "chào"}])


if __name__ == "__main__":
    unittest.main()
