"""LocalEmbedder: khuôn gửi đi, đổi lỗi, ngưỡng theo mô hình (HTA-15, DEC-18). Không gọi mạng, không cần gói openai."""

import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.local_embedding import MODEL, LocalEmbedder
from ..application.embedding_service import EmbeddingService
from ..ports.embedding import EmbeddingUnavailable
from ..ports.llm import LlmBadResponse, LlmError, LlmNotConfigured, LlmRateLimited, LlmTimeout


def sdk_error(name, status=None, base=Exception):
    error = type(name, (base,), {"__module__": "openai._exceptions"})("http://embedding:80 bí mật")
    if status:
        error.status_code = status
    return error


class FakeSdk:
    """Đúng hình dạng Embeddings API: trả kết quả xáo thứ tự để bắt lỗi quên sắp theo ``index``."""

    def __init__(self, *errors, drop=0):
        self.errors, self.drop, self.requests = list(errors), drop, []
        self.embeddings = SimpleNamespace(create=self._create)

    def _create(self, **params):
        self.requests.append(params)
        if self.errors:
            raise self.errors.pop(0)
        data = [SimpleNamespace(index=i, embedding=[float(i), 1.0]) for i in range(len(params["input"]) - self.drop)]
        return SimpleNamespace(data=data[::-1])


class TestLocalEmbedder(unittest.TestCase):
    def test_question_and_passage_get_different_prefixes(self):
        sdk = FakeSdk()
        embedder = LocalEmbedder(sdk_client=sdk)
        self.assertEqual(embedder.embed(["Điều 5", "Điều 6"]), [[0.0, 1.0], [1.0, 1.0]])
        self.assertEqual(embedder.embed_query("Nghỉ cưới?"), [0.0, 1.0])
        self.assertEqual([r["input"] for r in sdk.requests],
                         [["passage: Điều 5", "passage: Điều 6"], ["query: Nghỉ cưới?"]])
        self.assertEqual({(r["model"], r["encoding_format"]) for r in sdk.requests}, {(MODEL, "float")})

    def test_nothing_to_embed_means_no_call(self):
        sdk = FakeSdk()
        self.assertEqual((LocalEmbedder(sdk_client=sdk).embed([]), sdk.requests), ([], []))

    def test_errors_are_translated_and_keep_no_original_text(self):
        connection = type("APIConnectionError", (Exception,), {"__module__": "openai._exceptions"})
        cases = ((sdk_error("APIConnectionError"), EmbeddingUnavailable),
                 (sdk_error("InternalServerError", 503), EmbeddingUnavailable),
                 (sdk_error("APITimeoutError", base=connection), LlmTimeout),
                 (sdk_error("RateLimitError", 429), LlmRateLimited),
                 (sdk_error("BadRequestError", 400), LlmError))
        for error, expected in cases:
            with self.subTest(type(error).__name__), self.assertRaises(LlmError) as caught:
                LocalEmbedder(sdk_client=FakeSdk(error)).embed(["a"])
            self.assertIs(type(caught.exception), expected)
            self.assertNotIn("bí mật", str(caught.exception))
        with self.assertRaises(KeyError):  # lỗi lập trình thì không nuốt
            LocalEmbedder(sdk_client=FakeSdk(KeyError("x"))).embed(["a"])

    def test_missing_vectors_are_an_error(self):
        with self.assertRaises(LlmBadResponse):
            LocalEmbedder(sdk_client=FakeSdk(drop=1)).embed(["a", "b"])

    def test_sdk_points_to_the_docker_service(self):
        built = []
        fake = SimpleNamespace(OpenAI=lambda **kwargs: built.append(kwargs) or FakeSdk())
        with mock.patch.dict(sys.modules, {"openai": fake}):
            LocalEmbedder("http://embedding:80/").embed(["a"])
        self.assertEqual((built[0]["base_url"], built[0]["max_retries"]), ("http://embedding:80/v1", 0))
        with mock.patch.dict(sys.modules, {"openai": None}), self.assertRaises(LlmNotConfigured):
            LocalEmbedder().embed(["a"])


class TestEmbeddingService(unittest.TestCase):
    def test_question_uses_its_own_encoding_and_is_retried(self):
        sdk, waits = FakeSdk(sdk_error("APIConnectionError")), []
        service = EmbeddingService(LocalEmbedder(sdk_client=sdk), sleep=waits.append)
        self.assertEqual(service.embed_query("hỏi"), [0.0, 1.0])
        self.assertEqual(([r["input"] for r in sdk.requests], waits), ([["query: hỏi"]] * 2, [1]))

    def test_threshold_follows_the_model(self):
        self.assertEqual(EmbeddingService(LocalEmbedder()).min_score, 0.85)
        fake = FakeLlmClient()  # như OpenAI: không phân biệt câu hỏi với đoạn văn
        self.assertEqual(EmbeddingService(fake).min_score, 0.62)
        self.assertEqual(EmbeddingService(fake).embed_query("a"), fake.embed(["a"])[0])


if __name__ == "__main__":
    unittest.main()
