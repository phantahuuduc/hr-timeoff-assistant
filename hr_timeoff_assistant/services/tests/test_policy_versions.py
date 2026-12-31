"""Kiểm thử DEC-21: bản quy chế nào đang áp dụng, và trợ lý trả lời theo bản đó (Python thuần, không cần Odoo).

Truy vết: REQ-DOC-03, REQ-RAG-03, BR-10, DEC-21 → SDS 2.5, 5.3.3 → T-DOC-02, T-DOC-04.
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_knowledge import FakeKnowledgeIndex
from ..adapters.fake_llm import FakeLlmClient
from ..application.context_builder import OLD_POLICY_REPLY, build_context
from ..application.embedding_service import EmbeddingService
from ..application.rag_service import (
    NEWEST_WINS_RULE,
    NO_DOCUMENTS_REPLY,
    OLD_RULES_NOTE,
    RagService,
)
from ..domain.policy_versions import (
    PolicyVersion,
    asks_which_policy,
    in_force,
    names_new_policy,
    names_old_policy,
    superseded,
    upcoming,
)
from ..ports.conversation import PastMessage
from ..ports.knowledge import KnowledgeItem, PolicyShelf, PolicySource

TODAY = date(2027, 1, 15)


def version(number, day, category="leave", order=()):
    return PolicyVersion(number, category, date.fromisoformat(day), order)


class TestWhichVersionIsInForce(unittest.TestCase):
    def ids(self, versions):
        return {category: found.id for category, found in in_force(versions, TODAY).items()}

    def test_newest_effective_date_that_has_come_wins(self):
        versions = [version(1, "2026-01-01"), version(2, "2027-01-01"), version(3, "2027-02-01")]
        self.assertEqual(self.ids(versions), {"leave": 2})
        self.assertEqual([v.id for v in superseded(versions, TODAY)], [1])
        self.assertEqual([v.id for v in upcoming(versions, TODAY)], [3])

    def test_the_switch_happens_on_the_day_itself(self):
        versions = [version(1, "2026-01-01"), version(2, "2027-02-01")]
        self.assertEqual(in_force(versions, date(2027, 1, 31))["leave"].id, 1)
        self.assertEqual(in_force(versions, date(2027, 2, 1))["leave"].id, 2)

    def test_uploading_an_older_document_later_does_not_replace_the_current_one(self):
        self.assertEqual(self.ids([version(1, "2027-01-01", order=("a",)), version(2, "2025-01-01", order=("b",))]),
                         {"leave": 1})

    def test_same_day_the_one_read_last_wins(self):
        self.assertEqual(self.ids([version(1, "2027-01-01", order=("2",)), version(2, "2027-01-01", order=("1",))]),
                         {"leave": 1})

    def test_categories_are_independent(self):
        found = self.ids([version(1, "2027-01-01"), version(2, "2026-01-01", "rule")])
        self.assertEqual(found, {"leave": 1, "rule": 2})
        self.assertEqual(in_force([], TODAY), {})


class TestPolicyQuestions(unittest.TestCase):
    def test_asks_which_policy(self):
        for text in (
            "Công ty đang áp dụng quy chế nào?", "Hiện tại đang áp dụng quy chế nghỉ phép nào", "Có quy chế mới chưa?",
            "Có quy chế mới không", "Quy chế mới áp dụng từ khi nào?", "quy che moi co hieu luc khi nao",
            "Quy chế hiện hành là bản nào?", "Quy chế nghỉ phép là phiên bản mấy?", "Quy chế mới có gì thay đổi?",
            "Quy chế mới khác gì bản cũ?", "Khi nào áp dụng quy chế mới?", "Quy chế đã được cập nhật chưa?",
            "quy che hien tai la ban nao", "Có thay đổi gì về quy chế không?",
        ):
            with self.subTest(text):
                self.assertTrue(asks_which_policy(text))

    def test_questions_about_a_rule_still_go_to_the_document(self):
        for text in (
            "Quy chế mới cho nghỉ kết hôn mấy ngày?", "Quy chế quy định nghỉ ốm thế nào?", "Nghỉ cưới được mấy ngày?",
            "Theo quy chế hiện hành nghỉ tang bao nhiêu ngày?", "Quy chế có nói về nghỉ thai sản không?",
            "Tôi còn mấy ngày phép?", "Phép năm mới có chưa?", "Có đơn mới không?",
            "Quy chế hiện nay báo trước mấy ngày?",
        ):
            with self.subTest(text):
                self.assertFalse(asks_which_policy(text))

    def test_names_new_and_old(self):
        self.assertTrue(names_new_policy("Theo quy chế mới thì nghỉ cưới mấy ngày?"))
        self.assertTrue(names_new_policy("quy che sap ap dung cho nghi cuoi may ngay"))
        self.assertFalse(names_new_policy("Nghỉ cưới mấy ngày?"))
        self.assertTrue(names_old_policy("Theo quy chế cũ nghỉ cưới mấy ngày?"))
        self.assertFalse(names_old_policy("Quy định báo trước mấy ngày?"))


OLD = PolicySource(1, "Quy chế 2026", "leave", "2026-01-01", "1.0")
NEW = PolicySource(2, "Quy chế 2027", "leave", "2027-02-01", "2.0")
RULES = PolicySource(3, "Nội quy", "rule", "2025-01-01", "1.0")
QUESTION = "Nghỉ kết hôn được mấy ngày?"


class TestAnswersFollowTheShelf(unittest.TestCase):
    def ask(self, question, shelf, reply="Được nghỉ 3 ngày [1]."):
        self.llm = FakeLlmClient(replies=[reply])
        index = FakeKnowledgeIndex()
        for source, days in ((OLD, 3), (NEW, 5), (RULES, 1)):
            # Kho còn giữ tên của lúc nạp; tên đúng lấy từ Odoo.
            stale = PolicySource(source.document_id, "Tên cũ trong kho", source.category, "2020-01-01")
            index.upsert([KnowledgeItem(stale, 0, "Điều 5", f"Nghỉ kết hôn {days} ngày")], self.llm.embed(["x"]))
        rag = RagService(self.llm, EmbeddingService(self.llm, sleep=lambda _: None), index,
                         lambda: [source.document_id for source in shelf.in_force], min_score=-1, shelf=lambda: shelf)
        return rag.answer(question)

    def prompt(self):
        return next(call["messages"][0]["content"] for name, call in self.llm.calls if name == "generate")

    def test_only_the_document_in_force_reaches_the_model(self):
        result = self.ask(QUESTION, PolicyShelf((NEW,)))
        self.assertIn("5 ngày", self.prompt())
        self.assertNotIn("3 ngày", self.prompt())
        self.assertEqual([c["document_id"] for c in result["citations"]], [2])

    def test_title_and_date_come_from_odoo(self):
        citation = self.ask(QUESTION, PolicyShelf((OLD,)))["citations"][0]
        self.assertEqual((citation["title"], citation["effective_date"], citation["version"]),
                         ("Quy chế 2026", "2026-01-01", "1.0"))
        self.assertIn("Quy chế 2026 (hiệu lực từ 01/01/2026)", self.prompt())

    def test_two_documents_get_the_newest_wins_rule(self):
        self.ask(QUESTION, PolicyShelf((NEW, RULES)))
        self.assertTrue(self.prompt().startswith(NEWEST_WINS_RULE))
        self.ask(QUESTION, PolicyShelf((NEW,)))
        self.assertFalse(self.prompt().startswith(NEWEST_WINS_RULE))

    def test_an_upcoming_version_is_announced(self):
        answer = self.ask(QUESTION, PolicyShelf((OLD,), (NEW,)))["answer"]
        self.assertTrue(answer.startswith("Được nghỉ 3 ngày [1]."))
        self.assertIn("từ 01/02/2027 công ty áp dụng Quy chế 2027", answer)
        self.assertNotIn("Lưu ý", self.ask(QUESTION, PolicyShelf((RULES,), (NEW,)))["answer"])  # khác danh mục

    def test_asking_for_the_upcoming_version_by_name(self):
        question = "Theo quy chế mới thì nghỉ kết hôn mấy ngày?"
        result = self.ask(question, PolicyShelf((OLD,), (NEW,)), "Được 5 ngày [1].")
        self.assertIn("5 ngày", self.prompt())
        self.assertNotIn("3 ngày", self.prompt())
        self.assertIn("bản này chưa áp dụng", result["answer"])
        # Không có bản nào đang chờ thì "quy chế mới" chính là bản đang áp dụng.
        result = self.ask(question, PolicyShelf((NEW,)), "Được 5 ngày [1].")
        self.assertEqual(result["answer"], "Được 5 ngày [1].")

    def test_asking_for_the_old_version(self):
        self.assertTrue(self.ask("Theo quy chế cũ nghỉ kết hôn mấy ngày?", PolicyShelf((OLD,)))["answer"].endswith(
            OLD_RULES_NOTE))

    def test_overview_is_written_without_the_model(self):
        answer = self.ask("Công ty đang áp dụng quy chế nào?", PolicyShelf((OLD, RULES), (NEW,)))["answer"]
        self.assertIn("- Quy chế 2026 (bản 1.0, hiệu lực từ 01/01/2026)", answer)
        self.assertIn("Sắp áp dụng:\n- Quy chế 2027 (bản 2.0, hiệu lực từ 01/02/2027)", answer)
        self.assertNotIn("generate", [name for name, _ in self.llm.calls])
        compared = self.ask("Quy chế mới có gì khác quy chế cũ?", PolicyShelf((OLD,)))["answer"]
        self.assertIn("không so sánh được", compared)
        self.assertNotIn("không so sánh được", self.ask("Có quy chế mới chưa?", PolicyShelf((OLD,)))["answer"])
        self.assertIn("Chưa có bản mới nào", self.ask("Có quy chế mới chưa?", PolicyShelf((OLD,)))["answer"])

    def test_nothing_in_force_yet(self):
        answer = self.ask(QUESTION, PolicyShelf((), (NEW,)))["answer"]
        self.assertTrue(answer.startswith(NO_DOCUMENTS_REPLY))
        self.assertIn("01/02/2027", answer)


class TestOldAnswersAreNotReused(unittest.TestCase):
    def test_answer_from_a_replaced_policy_is_hidden_from_the_model(self):
        past = [PastMessage("user", QUESTION, TODAY),
                PastMessage("assistant", "Được nghỉ 3 ngày [1].", TODAY, old_policy=True),
                PastMessage("user", "Còn nghỉ ốm?", TODAY),
                PastMessage("assistant", "Cần giấy của bệnh viện [1].", TODAY)]
        said = [m["content"] for m in build_context(past, lambda name: False).messages]
        self.assertEqual(said, [QUESTION, OLD_POLICY_REPLY, "Còn nghỉ ốm?", "Cần giấy của bệnh viện [1]."])


if __name__ == "__main__":
    unittest.main()
