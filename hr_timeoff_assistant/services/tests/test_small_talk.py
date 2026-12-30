"""Kiểm thử lời chào, cảm ơn và câu hỏi "bạn là ai" (HTA-72, T-INT-01). Python thuần.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_small_talk
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from ..application.orchestrator import Orchestrator
from ..domain.people_mention import People
from ..domain.small_talk import ABILITIES_REPLY, GREETING_REPLY, THANKS_REPLY, small_talk_reply


class _NoModel:
    def __getattr__(self, name):
        raise AssertionError("Lời chào không được gọi mô hình")


class TestSmallTalk(unittest.TestCase):
    def test_greetings_thanks_and_questions_about_the_assistant(self):
        for reply, texts in (
            (GREETING_REPLY, ("Xin chào", "chào bạn", "Hello", "hi", "Chào buổi sáng!", "alo",
                              "chao ban nhe", "hi bot")),
            (THANKS_REPLY, ("Cảm ơn bạn", "cảm ơn nhé", "Cảm ơn bạn nhiều nha", "thanks", "ok cảm ơn", "Tôi cảm ơn")),
            (ABILITIES_REPLY, ("Bạn là ai?", "bạn làm được gì?", "Bạn có thể giúp gì cho tôi?",
                               "Xin chào, bạn là ai?", "bạn có những chức năng gì", "help", "Bạn giúp được gì",
                               "trợ lý làm được những việc gì")),
        ):
            for text in texts:
                with self.subTest(text):
                    self.assertEqual(small_talk_reply(text), reply)

    def test_sentences_with_a_request_go_the_normal_way(self):
        for text in ("Chào bạn, tôi còn mấy ngày phép?", "cảm ơn, cho tôi nghỉ thêm ngày 08/03", "ok", "vâng", "không",
                     "Xin nghỉ phép năm", "ai nghỉ hôm nay", "Bạn làm được gì khi tôi hết phép", "", None, "phép năm",
                     "chào, tôi là Bình", "tôi là ai", "Làm gì khi bị ốm?", "Tôi làm gì để xin nghỉ?"):
            with self.subTest(text):
                self.assertIsNone(small_talk_reply(text))

    def test_labelled_questions_are_not_small_talk(self):
        for path in (Path(__file__).parent / "data").glob("intent_samples*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                question = json.loads(line)["question"]
                with self.subTest(question):
                    self.assertIsNone(small_talk_reply(question))

    def test_answers_without_calling_the_model(self):
        reply = Orchestrator(_NoModel()).handle("Xin chào")
        self.assertEqual((reply["answer"], reply["pending_action"], reply["token_in"]), (GREETING_REPLY, None, 0))

    def test_greeting_with_my_own_name(self):
        people = People(("Vũ Tiến Dũng",), ("Trần Minh An",))
        orchestrator = Orchestrator(_NoModel(), people=lambda: people)
        for text in ("xin chào, tôi là Vũ Tiến Dũng", "chào bạn, tôi là Dũng", "Em chào ạ, em tên là Dũng",
                     "tên tôi là Vũ Tiến Dũng", "xin chao toi la vu tien dung", "Tôi là Dũng đây"):
            with self.subTest(text):
                self.assertEqual(orchestrator.handle(text)["answer"], GREETING_REPLY)
        for text in ("xin chào, tôi là Trần Minh An", "chào bạn, tôi là An"):
            with self.subTest(text):
                self.assertIn("không phải chủ tài khoản", orchestrator.handle(text)["answer"])
        self.assertIsNone(small_talk_reply(people.names_replaced("chào, tôi là Dũng, tôi còn mấy ngày phép?")))


if __name__ == "__main__":
    unittest.main()
