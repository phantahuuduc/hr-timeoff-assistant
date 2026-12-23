"""Kiểm thử HTA-12 — phân loại ý định ba nhãn (T-INT-01, T-INT-02). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_intent_router

Bộ 30 câu mẫu ở ``data/intent_samples.jsonl`` dùng lại đúng 30 câu (mã I-01 → I-30) trong
bộ đánh giá của vùng 04 (PR #16), quy đổi về ba nhãn của SRS: ``policy_question`` →
``policy_query``; ``leave_balance``, ``leave_request``, ``my_requests``,
``pending_approvals``, ``calendar_conflict`` → ``data_action``; ``out_of_scope`` giữ nguyên.

Ở đây ``FakeLlmClient`` thay mô hình thật, nên các test kiểm tra phần mã của bộ định tuyến
(đọc kết quả, chế độ hỗn hợp, bảng nhánh, cách chấm điểm), không đo độ chính xác của mô hình.
Độ chính xác ≥ 90% đo bằng ``evaluate()`` với nhà cung cấp thật khi DEC-02 có lớp cài đặt.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from ..adapters.fake_llm import FakeLlmClient
from ..application.intent_router import (
    BRANCH_KNOWLEDGE,
    BRANCH_REFUSE,
    BRANCH_TOOLS,
    CLASSIFY_PROMPT,
    MAX_CLASSIFY_CHARS,
    OUT_OF_SCOPE_REPLY,
    IntentRouter,
    evaluate,
    normalize_text,
)
from ..ports.llm import INTENT_LABELS, LlmClient, LlmRateLimited, LlmTimeout

SAMPLES_PATH = Path(__file__).parent / "data" / "intent_samples.jsonl"


def load_samples() -> list[dict]:
    with SAMPLES_PATH.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class RawClient(LlmClient):
    """Trả nguyên văn chuỗi mô hình trả về, để thử JSON hỏng và nhãn lạ."""

    def __init__(self, raw):
        self.raw = raw

    def _classify(self, text, labels):
        return self.raw

    def _generate(self, system, messages, tools):  # pragma: no cover - không dùng
        raise NotImplementedError

    def _embed(self, texts):  # pragma: no cover - không dùng
        raise NotImplementedError


def ticking_clock(*values):
    """Đồng hồ giả: mỗi lần gọi trả giá trị kế tiếp (giây)."""
    it = iter(values)
    return lambda: next(it)


class TestClassify(unittest.TestCase):
    def test_returns_label_and_confidence_from_model(self):
        llm = FakeLlmClient(intents={"Tôi còn mấy ngày phép?": ("data_action", 0.95)})
        result = IntentRouter(llm).classify("Tôi còn mấy ngày phép?")
        self.assertEqual(result.intent, "data_action")
        self.assertAlmostEqual(result.confidence, 0.95)
        self.assertFalse(result.mixed)

    def test_sends_three_srs_labels_to_model(self):
        llm = FakeLlmClient()
        IntentRouter(llm).classify("Nghỉ cưới mấy ngày?")
        kind, payload = llm.calls[0]
        self.assertEqual(kind, "classify")
        self.assertEqual(payload["labels"], ("policy_query", "data_action", "out_of_scope"))

    def test_empty_text_does_not_call_model(self):
        for text in ("", "   \n\t ", None, 123):
            llm = FakeLlmClient()
            result = IntentRouter(llm).classify(text)
            self.assertEqual(result.intent, "out_of_scope")
            self.assertEqual(result.confidence, 0.0)
            self.assertEqual(llm.calls, [], f"không được gọi mô hình với {text!r}")

    def test_whitespace_is_collapsed_before_sending(self):
        llm = FakeLlmClient()
        IntentRouter(llm).classify("  Tôi   còn\nmấy ngày   phép? ")
        self.assertEqual(llm.calls[0][1]["text"], "Tôi còn mấy ngày phép?")

    def test_long_text_is_cut_before_sending(self):
        llm = FakeLlmClient()
        IntentRouter(llm).classify("a" * (MAX_CLASSIFY_CHARS + 500))
        self.assertEqual(len(llm.calls[0][1]["text"]), MAX_CLASSIFY_CHARS)

    def test_broken_json_becomes_out_of_scope(self):
        result = IntentRouter(RawClient("đây không phải JSON")).classify("Tôi còn mấy ngày phép?")
        self.assertEqual((result.intent, result.confidence), ("out_of_scope", 0.0))

    def test_unknown_label_becomes_out_of_scope(self):
        raw = '{"intent": "leave_balance", "confidence": 0.99}'
        result = IntentRouter(RawClient(raw)).classify("Tôi còn mấy ngày phép?")
        self.assertEqual(result.intent, "out_of_scope")

    def test_latency_is_measured_in_milliseconds(self):
        llm = FakeLlmClient()
        router = IntentRouter(llm, clock=ticking_clock(10.0, 10.35))
        self.assertEqual(router.classify("Nghỉ cưới mấy ngày?").latency_ms, 350)


class TestMixedMode(unittest.TestCase):
    """REQ-INT-02: data_action độ tin cậy dưới 0,8 thì chạy thêm nhánh tri thức."""

    def classify(self, intent, confidence):
        llm = FakeLlmClient(intents=lambda text: (intent, confidence))
        return IntentRouter(llm).classify("câu bất kỳ")

    def test_low_confidence_data_action_is_mixed(self):
        result = self.classify("data_action", 0.6)
        self.assertTrue(result.mixed)
        self.assertEqual(result.branches, (BRANCH_TOOLS, BRANCH_KNOWLEDGE))

    def test_threshold_itself_is_not_mixed(self):
        self.assertFalse(self.classify("data_action", 0.8).mixed)

    def test_low_confidence_policy_query_is_not_mixed(self):
        result = self.classify("policy_query", 0.3)
        self.assertFalse(result.mixed)
        self.assertEqual(result.branches, (BRANCH_KNOWLEDGE,))


class TestBranches(unittest.TestCase):
    def test_each_label_routes_to_one_branch(self):
        expected = {
            "policy_query": (BRANCH_KNOWLEDGE,),
            "data_action": (BRANCH_TOOLS,),
            "out_of_scope": (BRANCH_REFUSE,),
        }
        for label, branches in expected.items():
            llm = FakeLlmClient(intents=lambda text, label=label: (label, 0.99))
            result = IntentRouter(llm).classify("câu bất kỳ")
            self.assertEqual(result.branches, branches, label)
            self.assertEqual(result.to_dict()["branches"], list(branches))

    def test_out_of_scope_reply_names_scope_and_other_channel(self):
        # T-INT-02: từ chối ngắn, nêu phạm vi hỗ trợ, gợi ý kênh phù hợp
        self.assertIn("ngoài phạm vi", OUT_OF_SCOPE_REPLY)
        self.assertIn("phòng Nhân sự", OUT_OF_SCOPE_REPLY)
        self.assertLess(len(OUT_OF_SCOPE_REPLY), 400)


class TestProviderErrors(unittest.TestCase):
    """Lỗi nhà cung cấp không bị đổi thành out_of_scope: Orchestrator lo câu dự phòng."""

    def test_rate_limit_is_raised(self):
        llm = FakeLlmClient(fail_with=LlmRateLimited("429"))
        with self.assertRaises(LlmRateLimited):
            IntentRouter(llm).classify("Tôi còn mấy ngày phép?")

    def test_timeout_is_retried_once_then_raised(self):
        llm = FakeLlmClient(fail_with=LlmTimeout("quá 20 giây"))
        with self.assertRaises(LlmTimeout):
            IntentRouter(llm).classify("Tôi còn mấy ngày phép?")
        self.assertEqual(len(llm.calls), 2)


class TestPrompt(unittest.TestCase):
    def test_prompt_lists_exactly_the_three_labels(self):
        for label in INTENT_LABELS:
            self.assertIn(label, CLASSIFY_PROMPT)
        self.assertIn('{"intent"', CLASSIFY_PROMPT)
        self.assertIn("0.8", CLASSIFY_PROMPT)

    def test_normalize_text(self):
        self.assertEqual(normalize_text("  a \n b  "), "a b")
        self.assertEqual(normalize_text(None), "")


class TestSampleSet(unittest.TestCase):
    """Bộ 30 câu mẫu của T-INT-01 và hàm chấm điểm."""

    @classmethod
    def setUpClass(cls):
        cls.samples = load_samples()

    def test_has_30_unique_samples_with_srs_labels(self):
        self.assertEqual(len(self.samples), 30)
        self.assertEqual(len({s["id"] for s in self.samples}), 30)
        for sample in self.samples:
            self.assertIn(sample["label"], INTENT_LABELS, sample["id"])
            self.assertTrue(sample["question"].strip(), sample["id"])

    def test_every_label_has_at_least_five_samples(self):
        for label in INTENT_LABELS:
            count = sum(1 for s in self.samples if s["label"] == label)
            self.assertGreaterEqual(count, 5, label)

    def test_evaluate_scores_a_perfect_model(self):
        oracle = {s["question"]: (s["label"], 0.95) for s in self.samples}
        report = evaluate(IntentRouter(FakeLlmClient(intents=oracle)), self.samples)
        self.assertEqual((report["total"], report["correct"], report["accuracy"]), (30, 30, 1.0))
        self.assertEqual(report["wrong"], [])

    def test_evaluate_lists_wrong_answers(self):
        # Mô hình giả luôn trả out_of_scope: chỉ 8 câu out_of_scope là đúng.
        report = evaluate(IntentRouter(FakeLlmClient(intents=lambda t: "out_of_scope")), self.samples)
        expected_correct = sum(1 for s in self.samples if s["label"] == "out_of_scope")
        self.assertEqual(report["correct"], expected_correct)
        self.assertEqual(len(report["wrong"]), 30 - expected_correct)
        self.assertLess(report["accuracy"], 0.9)


if __name__ == "__main__":
    unittest.main()
