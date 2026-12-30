"""Kiểm thử HTA-72 — bỏ câu mô hình tự đoán trạng thái đơn (SDS 5.4.3, T-CHAT-04). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_status_claim
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.tool_loop import STATUS_REPLY, ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.status_claim import claims_status, without_status_claims
from .fakes import FakeEnv, fake_context

BALANCE = "Phép năm của anh/chị: được cấp 12 ngày, đã dùng 4 ngày, đang chờ duyệt 0 ngày, còn lại 8 ngày."
GUESS = "Về đơn của anh/chị: đơn nghỉ phép năm từ 11/01/2027 đến 12/01/2027 hiện đang chờ duyệt."


class TestClaims(unittest.TestCase):
    def test_claims(self):
        # Ba câu đầu là nguyên văn DeepSeek trả lời ngày 30/12/2026, trong khi đơn đã được duyệt.
        for text in (GUESS,
                     "Về đơn nghỉ ngày 11/01/2027 đến 12/01/2027: đơn đang ở trạng thái chờ duyệt, chưa được duyệt.",
                     "Đơn 11/01/2027 đến 12/01/2027 hiện chưa bị trừ phép, vì đơn còn đang chờ duyệt.",
                     "Đơn này đã được duyệt.", "Đơn của anh/chị chưa được duyệt.", "Đơn ngày 11/01 bị từ chối."):
            with self.subTest(text):
                self.assertTrue(claims_status(text))

    def test_other_sentences_stay(self):
        for text in (BALANCE, "Anh/chị không có đơn nào đang chờ duyệt.", "Đơn đang chờ duyệt thì rút được.",
                     "Đã dùng 4 ngày, tính các đơn đã được duyệt của anh/chị.",
                     "Sau khi gửi, đơn của anh/chị sẽ ở trạng thái chờ duyệt.", ""):
            with self.subTest(text):
                self.assertEqual(without_status_claims(text), text)

    def test_only_the_guess_is_dropped(self):
        self.assertEqual(without_status_claims(f"{GUESS}\n\n{BALANCE}"), BALANCE)
        self.assertEqual(without_status_claims(f"{BALANCE} {GUESS}"), BALANCE)
        self.assertEqual(without_status_claims(f"Về đơn của anh/chị:\n- Đơn 11/01: chờ duyệt\n\n{BALANCE}"), BALANCE)
        self.assertEqual(without_status_claims(GUESS), "")


class TestToolLoop(unittest.TestCase):
    def ask(self, data, *replies):
        registry = ToolRegistry()
        registry.tool("look", "Tra.", {"type": "object", "properties": {}})(lambda ctx: data)
        env = FakeEnv()
        self.llm = FakeLlmClient(replies=list(replies))
        loop = ToolLoop(self.llm, registry, fake_context(env, date(2026, 12, 30)), OdooCallLog(env, 3))
        return loop.run("Tôi còn bao nhiêu ngày phép năm?")["answer"]

    LOOK = {"tool_call": {"name": "look", "arguments": {}, "call_id": "c1"}}

    def test_a_guess_next_to_the_balance_is_dropped(self):
        self.assertEqual(self.ask({"remaining": 8}, self.LOOK, f"{GUESS}\n\n{BALANCE}"), BALANCE)

    def test_only_a_guess_gives_the_raw_figures(self):
        self.assertIn("8", self.ask({"remaining": 8}, self.LOOK, GUESS))

    def test_a_status_that_was_looked_up_stays(self):
        self.assertEqual(self.ask({"conflicts": [{"state": "chờ duyệt"}]}, self.LOOK, GUESS), GUESS)

    def test_without_a_lookup_the_model_is_asked_again(self):
        self.assertEqual(self.ask({"remaining": 8}, GUESS, self.LOOK), "Tôi tra được dữ liệu sau:\n- còn lại: 8")
        self.assertEqual(self.ask({"remaining": 8}, GUESS, GUESS), STATUS_REPLY)


if __name__ == "__main__":
    unittest.main()
