"""Câu gõ không dấu, câu nối tiếp và câu cần cả hai nhánh (HTA-72, SDS 5.2, 5.3.3). Python thuần.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_question_text
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.orchestrator import CARD_NOT_SENT_REPLY, Orchestrator
from ..domain.leave_request import CARD_READY, SUBMITTED
from ..domain.question_text import (
    asks_what_the_rules_say,
    full_question,
    is_unaccented,
    search_text,
    with_accents,
)
from ..domain.request_edit import no_holidays
from ..domain.small_talk import drops_the_request
from ..domain.two_part_question import (
    APPROVER_RULE_QUESTION,
    NEXT_YEAR_RULE_QUESTION,
    PROBATION_RULE_QUESTION,
    asks_about_probation,
    asks_carry_over_rule,
    asks_compensatory_rule,
    asks_half_day_rule,
    asks_next_year_balance,
    asks_own_approver,
)
from ..ports.conversation import PastMessage

TODAY = date(2026, 12, 31)


class TestQuestionText(unittest.TestCase):
    def test_unaccented(self):
        for text in ("nghi om can giay to gi", "le 30/4 nghi may ngay", "How many days left?"):
            self.assertTrue(is_unaccented(text), text)
        for text in ("nghỉ om can giay", "phep nam", "ok", "20/01/2027", "", "di nghi o đau"):
            self.assertFalse(is_unaccented(text), text)

    def test_tools_only_get_accents_added(self):
        same = "Cho tôi nghỉ phép năm ngày 20/01/2027"
        self.assertEqual(with_accents("cho toi nghi phep nam ngay 20/01/2027", same), same)
        # Đổi ngày, đổi chữ hay thêm ý thì giữ câu gốc: đơn nghỉ không được khác lời người dùng.
        for wrong in ("Cho tôi nghỉ phép năm ngày 21/01/2027", "Cho tôi nghỉ ốm ngày 20/01/2027", "", same + " nhé"):
            text = "cho toi nghi phep nam ngay 20/01/2027"
            self.assertEqual(with_accents(text, wrong), text, wrong)
        self.assertEqual(with_accents("Tôi còn mấy phép?", "Tôi còn bao nhiêu phép?"), "Tôi còn mấy phép?")

    def test_national_day_is_not_a_person(self):
        self.assertEqual(with_accents("le quoc khanh nghi may ngay", "Lê Quốc Khánh nghỉ mấy ngày"),
                         "lễ Quốc khánh nghỉ mấy ngày")
        self.assertEqual(with_accents("quoc khanh nghi may ngay", ""), "Quốc khánh nghi may ngay")
        self.assertEqual(with_accents("Lê Quốc Khánh nghỉ ngày nào", ""), "Lê Quốc Khánh nghỉ ngày nào")

    def test_full_question(self):
        self.assertEqual(full_question("nghi om can giay to gi", "Nghỉ ốm cần giấy tờ gì?", has_history=False),
                         "Nghỉ ốm cần giấy tờ gì?")
        self.assertEqual(full_question("nghi cuoi dc may ngay ko", "Nghỉ cưới được mấy ngày không?", has_history=False),
                         "Nghỉ cưới được mấy ngày không?")
        self.assertEqual(full_question("nghi om can giay to gi", "Phép năm được chuyển mấy ngày?", has_history=False),
                         "nghi om can giay to gi")
        self.assertEqual(full_question("Sinh đôi thì sao?", "Sinh đôi thì nghỉ thai sản bao lâu?", has_history=True),
                         "Sinh đôi thì nghỉ thai sản bao lâu?")
        self.assertEqual(full_question("Nghỉ ốm cần gì?", "Nghỉ cưới cần gì?", has_history=False), "Nghỉ ốm cần gì?")
        self.assertEqual(full_question("Ai duyệt?", "x" * 301, has_history=True), "Ai duyệt?")

    def test_search_text_drops_the_opening(self):
        self.assertEqual(search_text("Quy chế nói gì về nghỉ Quốc khánh?"), "nghỉ Quốc khánh được quy định thế nào?")
        self.assertEqual(search_text("Quy chế này có nói về lương và thưởng không?"),
                         "Quy định nghỉ phép: lương và thưởng được quy định thế nào?")
        self.assertEqual(search_text("Đơn bị từ chối thì làm gì?"), "Quy định nghỉ phép: Đơn bị từ chối thì làm gì?")
        for text in ("Theo quy chế, nghỉ cưới mấy ngày?", "Quy chế nghỉ phép gồm những gì?"):
            self.assertEqual(search_text(text), text)
            self.assertFalse(asks_what_the_rules_say(text))

    def test_two_part_questions(self):
        for text in ("Năm sau tôi được bao nhiêu ngày phép?", "nam 2027 toi co may phep", "Sang năm còn mấy ngày phép?",
                     "tôi muốn biết số phép năm sau", "Đến tháng 6 năm sau tôi còn bao nhiêu ngày phép?"):
            self.assertTrue(asks_next_year_balance(text, 2026), text)
        for text in ("Tôi còn bao nhiêu phép năm?", "Phép năm 2026 còn mấy ngày?", "Tết năm sau nghỉ mấy ngày phép?",
                     "Nghỉ từ 31/12 đến 04/01/2027 mất mấy ngày phép?", "Năm sau cho tôi nghỉ 5 ngày phép",
                     "Phép dư chuyển sang năm sau được mấy ngày?"):
            self.assertFalse(asks_next_year_balance(text, 2026), text)
        self.assertTrue(asks_carry_over_rule("Phép dư chuyển sang năm sau được mấy ngày?", 2026))
        self.assertFalse(asks_carry_over_rule("Chuyển đơn phép năm sang 12/01/2027", 2026))
        for text in ("Ai duyệt đơn của tôi?", "don cua toi ai duyet", "Đơn nghỉ của tôi do ai duyệt?"):
            self.assertTrue(asks_own_approver(text), text)
        for text in ("Ai duyệt đơn nghỉ không lương?", "Đơn của tôi được duyệt chưa?"):
            self.assertFalse(asks_own_approver(text), text)
        for text in ("Lễ trùng cuối tuần thì nghỉ bù thế nào?", "le trung cuoi tuan thi sao",
                     "Lễ rơi vào chủ nhật thì sao?"):
            self.assertTrue(asks_compensatory_rule(text), text)
        for text in ("Cuối tuần này có trùng lễ không, tính sao?", "Tết trùng cuối tuần thì nghỉ bù ngày nào?",
                     "Lễ 30/4 trùng chủ nhật nghỉ bù ngày nào?"):
            self.assertFalse(asks_compensatory_rule(text), text)

        for text in ("Thử việc thì sao?", "con thu viec thi sao", "Nhân viên thử việc thì thế nào?"):
            self.assertTrue(asks_about_probation(text), text)
        self.assertFalse(asks_about_probation("Thử việc thì lương bao nhiêu?"))

        self.assertTrue(asks_half_day_rule("nghi nua ngay tinh sao"))
        for text in ("Mai cho tôi nghỉ nửa ngày", "Nghỉ nửa ngày thứ hai có tính phép không?"):
            self.assertFalse(asks_half_day_rule(text), text)

    def test_drops_the_request(self):
        for text in ("Thôi không nghỉ nữa", "thôi", "bỏ đi", "không nghỉ nữa đâu", "hủy đơn này đi"):
            self.assertTrue(drops_the_request(text), text)
        for text in ("thôi được", "không", "thôi nghỉ ngày 21", "rút đơn ngày 20", "hủy đơn ngày 14/12"):
            self.assertFalse(drops_the_request(text), text)


class _Tools:
    today = TODAY

    def __init__(self, answer="số liệu", calls=("get_leave_balance",)):
        self.reply = {"answer": answer, "pending_action": None,
                      "tool_calls": [{"name": name, "arguments": {}, "error_code": None} for name in calls]}
        self.asked = []

    def available(self):
        return True

    def asks_about_team(self, text):
        return False

    def confirms_dates(self, text, context):
        return False

    def resumed_request(self, text, context):
        return None

    is_holiday = staticmethod(no_holidays)

    def is_live(self, name):
        return True

    def is_private(self, name):
        return False

    def run(self, text, context):
        self.asked.append(text)
        return dict(self.reply)


class _Rag:
    def __init__(self):
        self.asked = []

    def answer(self, question):
        self.asked.append(question)
        return {"answer": "quy định [1]", "citations": [{"document_id": 1}]}


class TestOrchestratorUsesTheRewrittenQuestion(unittest.TestCase):
    def _ask(self, text, intent, question="", past=(), confidence=0.95, tools=None):
        self.tools, self.rag = tools or _Tools(), _Rag()
        llm = FakeLlmClient()
        llm.classify = lambda prompt, labels=(): {"intent": intent, "confidence": confidence, "question": question}
        past = [PastMessage(role, said, TODAY) for role, said in past]
        return Orchestrator(llm, tools=self.tools, rag=self.rag).handle(text, past)

    def test_unaccented_policy_question(self):
        self._ask("nghi om can giay to gi", "policy_query", "Nghỉ ốm cần giấy tờ gì?")
        self.assertEqual(self.rag.asked, ["Nghỉ ốm cần giấy tờ gì?"])

    def test_unaccented_question_is_classified_again_with_accents(self):
        llm, rag = FakeLlmClient(), _Rag()
        replies = {"nghi om co tru phep nam khong": {"intent": "data_action", "confidence": 0.9,
                                                     "question": "Nghỉ ốm có trừ phép năm không?"},
                   "Nghỉ ốm có trừ phép năm không?": {"intent": "policy_query", "confidence": 0.9}}
        llm.classify = lambda prompt, labels=(): replies[prompt]
        result = Orchestrator(llm, tools=_Tools(), rag=rag).handle("nghi om co tru phep nam khong")
        self.assertEqual((result["intent"], rag.asked), ("policy_query", ["Nghỉ ốm có trừ phép năm không?"]))

    def test_follow_up_policy_question(self):
        past = [("user", "Nghỉ thai sản bao lâu?"), ("assistant", "6 tháng [1].")]
        self._ask("Sinh đôi thì sao?", "policy_query", "Sinh đôi thì nghỉ thai sản bao lâu?", past)
        self.assertEqual(self.rag.asked, ["Sinh đôi thì nghỉ thai sản bao lâu?"])

    def test_next_year_balance_uses_both_branches(self):
        for intent in ("data_action", "policy_query", "out_of_scope"):
            with self.subTest(intent=intent):
                result = self._ask("Năm sau tôi được bao nhiêu ngày phép?", intent)
                self.assertEqual(result["answer"], "số liệu\n\nquy định [1]")
                self.assertEqual(self.rag.asked, [NEXT_YEAR_RULE_QUESTION])
        past = [("user", "Tôi còn mấy phép?"), ("assistant", "10 ngày.")]
        self._ask("Năm sau thì sao?", "data_action", "Năm sau tôi còn bao nhiêu ngày phép?", past)
        self.assertEqual(self.tools.asked, ["Năm sau tôi còn bao nhiêu ngày phép?"])

    def test_own_approver_and_rules(self):
        self._ask("Ai duyệt đơn của tôi?", "data_action")
        self.assertEqual(self.rag.asked, [APPROVER_RULE_QUESTION])
        for text in ("Quy chế có nói về thưởng không?", "Phép dư có chuyển sang năm sau được không?",
                     "Lễ trùng cuối tuần thì nghỉ bù thế nào?"):
            with self.subTest(text=text):
                self.assertEqual(self._ask(text, "data_action")["answer"], "quy định [1]")
                self.assertEqual(self.tools.asked, [])

    def test_leave_question_is_never_refused_as_off_topic(self):
        for text in ("Đóng bảo hiểm 20 năm thì nghỉ ốm tối đa bao nhiêu ngày?", "Bà ngoại tôi mất", "Vợ tôi sắp sinh"):
            with self.subTest(text=text):
                self._ask(text, "out_of_scope")
                self.assertEqual(self.rag.asked, [text])
        self._ask("Tôi mệt quá, muốn nghỉ", "out_of_scope")
        self.assertEqual(self.tools.asked, ["Tôi mệt quá, muốn nghỉ"])
        for text in ("Lương tháng này bao nhiêu?", "Tôi nghĩ bạn nên nghiêm túc hơn", "Xin phép hỏi giá vàng",
                     "Tôi muốn nghỉ việc thì làm sao?", "Thử việc thì lương bao nhiêu?"):
            with self.subTest(text=text):
                self._ask(text, "out_of_scope")
                self.assertEqual(self.rag.asked, [])

    def test_probation_after_another_topic(self):
        self._ask("Thử việc thì sao?", "policy_query")
        self.assertEqual(len(self.rag.asked), 1)
        self.assertTrue(self.rag.asked[0].startswith(PROBATION_RULE_QUESTION))

    def test_unsupported_note_is_not_put_above_a_grounded_answer(self):
        unsupported = _Tools("Việc này tôi chưa hỗ trợ.", calls=())
        result = self._ask("nghỉ nửa ngày tính sao?", "data_action", confidence=0.6, tools=unsupported)
        self.assertEqual(result["answer"], "quy định [1]")
        # Đang xin nghỉ thì câu hỏi lại của nhánh công cụ phải giữ.
        asking = _Tools("Anh/chị nghỉ ngày nào?", calls=())
        result = self._ask("Tôi muốn nghỉ cưới, cần giấy gì?", "data_action", confidence=0.6, tools=asking)
        self.assertIn("Anh/chị nghỉ ngày nào?", result["answer"])

    def test_changing_mind_before_sending_the_card(self):
        asked = ("user", "Cho tôi nghỉ phép năm ngày 20/01/2027")
        result = self._ask("Thôi không nghỉ nữa", "data_action", past=[asked, ("assistant", CARD_READY)])
        self.assertEqual(result["answer"], CARD_NOT_SENT_REPLY)
        self.assertEqual(self.tools.asked, [])
        self._ask("Thôi không nghỉ nữa", "data_action",
                  past=[asked, ("assistant", CARD_READY), ("assistant", SUBMITTED)])
        self.assertEqual(self.tools.asked, ["Thôi không nghỉ nữa"])  # đã gửi: phải đi rút đơn


if __name__ == "__main__":
    unittest.main()
