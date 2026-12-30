"""Kiểm thử HTA-72: câu hỏi chung về ngày lễ thì trả lời từ quy chế, có nguồn (T-RAG-01; BR-04, BR-14)."""

from __future__ import annotations

import unittest

from ..adapters.fake_llm import FakeLlmClient
from ..application.orchestrator import TOOLS_PENDING_REPLY, Orchestrator
from ..domain.holiday_rule_question import HOLIDAY_RULE_QUESTION, asks_holiday_rule

GENERAL = (
    "Ngày lễ có bị trừ vào phép năm không?",
    "Ngày lễ có bị trừ phép không?",
    "ngay le co bi tru phep nam khong",
    "Nghỉ lễ có tính vào phép năm không ạ?",
    "Các ngày lễ có mất phép không",
    "Cho tôi hỏi nghỉ lễ thì có bị trừ phép không?",
    "Ngày lễ rơi vào kỳ nghỉ phép thì có bị trừ phép không?",
)
# Nêu ngày, nêu dịp, xin nghỉ hoặc hỏi việc khác: giữ nguyên cách phân loại cũ.
OTHER = (
    "Nghỉ ngày 01/01/2027 có bị trừ vào phép năm không?",
    "Ngày lễ 30/4 có bị trừ phép không?",
    "Nghỉ Tết có mất phép không?",
    "Ngày lễ Quốc khánh có bị trừ phép năm không?",
    "Ngày lễ sắp tới có bị trừ phép không?",
    "Ngày lễ đó có bị trừ phép không?",
    "Cuối tuần có bị trừ phép không?",
    "Ngày nghỉ bù có bị trừ phép không?",
    "Ngày mai có bị trừ phép không?",
    "Tạo đơn nghỉ phép năm, ngày lễ không trừ phép",
    "Cho tôi nghỉ phép năm ngày lễ",
    "Năm 2027 được nghỉ lễ bao nhiêu ngày?",
    "Tôi còn bao nhiêu ngày phép năm?",
    "Ngày lễ của Trần Minh An có bị trừ phép không?",
    "",
)


class TestHolidayRuleQuestion(unittest.TestCase):
    def test_general_question(self):
        for text in GENERAL:
            with self.subTest(text):
                self.assertTrue(asks_holiday_rule(text))

    def test_other_questions_are_left_alone(self):
        for text in OTHER:
            with self.subTest(text):
                self.assertFalse(asks_holiday_rule(text))

    def test_general_question_is_answered_from_the_policy(self):
        class Rag:
            asked = []

            def answer(self, question):
                self.asked.append(question)
                return {"answer": "Không [1].", "citations": [{"section_title": "Điều 8. Ngày lễ"}]}

        llm, rag = FakeLlmClient(intents=lambda _text: "data_action"), Rag()
        for text in GENERAL:
            with self.subTest(text):
                result = Orchestrator(llm, rag=rag).handle(text)
                self.assertEqual(result["intent"], "policy_query")
                self.assertEqual(result["citations"][0]["section_title"], "Điều 8. Ngày lễ")
        self.assertEqual(set(rag.asked), {HOLIDAY_RULE_QUESTION})  # câu không dấu tìm không ra Điều 8
        self.assertEqual(llm.calls, [])

    def test_a_named_day_still_goes_to_the_calendar(self):
        llm = FakeLlmClient(intents=lambda _text: "data_action")
        self.assertEqual(Orchestrator(llm).handle(OTHER[0])["answer"], TOOLS_PENDING_REPLY)


if __name__ == "__main__":
    unittest.main()
