"""Kiểm thử HTA-25, DEC-22: người duyệt hỏi đơn đã rút, đã duyệt, bị từ chối của nhân viên. Python thuần.

Truy vết: REQ-APPR-02, DEC-16, DEC-22 → SDS 5.4.2 → T-APPR-01, T-SEC-06.
"""

from __future__ import annotations

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..application.orchestrator import Orchestrator
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.people_mention import People
from ..domain.team_request_question import APPROVED, REFUSED, WITHDRAWN, team_request_state
from ..ports.approvals import TeamRequest
from ..ports.call_log import CallLog
from .fakes import FakeEnv, fake_context

RESPONSIBLE, HR = "hr_holidays.group_hr_holidays_responsible", "hr_holidays.group_hr_holidays_user"
PEOPLE = People(("Phạm Quỳnh Chi",), ("Trần Minh An", "Vũ Tiến Dũng", "Đỗ Thu Hà", "Lê Quốc Bình"))


def row(name="Trần Minh An", done="đã rút", by="Trần Minh An", day=4):
    return TeamRequest(name, "Phép năm", date(2027, 1, day), date(2027, 1, day + 3), 4.0, done, date(2026, 12, 31), by)


class TestQuestion(unittest.TestCase):
    QUESTIONS = {
        WITHDRAWN: (
            # Ba câu nhân sự hỏi trong buổi demo ngày 31/12/2026.
            "có đơn nào đã được rút chưa", "đã có đơn nghỉ phép nào rút đơn chưa?", "có nhân viên nào rút đơn không?",
            "có ai rút đơn không", "ai vừa rút đơn", "đơn nào đã bị hủy", "co don nao da duoc rut chua",
            "hôm nay có ai rút đơn nghỉ không", "danh sách đơn đã rút", "liệt kê các đơn đã hủy", "đơn đã rút chưa",
            "Trần Minh An đã rút đơn chưa", "An rút đơn rồi hả", "nhân viên đã rút đơn chưa",
            "cho tôi xem các đơn đã rút",
            "tuần này có bao nhiêu đơn bị rút", "đơn nghỉ của An đã rút chưa", "có nhân viên nào hủy phép không",
            "phòng mình có ai rút đơn không", "cho tôi biết đơn nào đã rút"),
        REFUSED: ("đơn nào bị từ chối", "có đơn nào bị từ chối không", "đơn của An có bị từ chối không"),
        APPROVED: ("đơn nào đã được duyệt", "tôi đã duyệt những đơn nào", "đơn của An đã duyệt chưa"),
    }

    def test_questions_about_the_team(self):
        for state, questions in self.QUESTIONS.items():
            for text in questions:
                with self.subTest(text):
                    self.assertEqual(team_request_state(PEOPLE.names_replaced(text)), state)

    def test_everything_else_takes_the_normal_way(self):
        for text in (
            "rút đơn cho tôi", "rút cho tôi đơn nghỉ phép gần nhất", "tôi muốn rút đơn", "tôi đã rút đơn nào chưa",
            "đơn của tôi đã rút chưa", "tạo lại đơn vừa hủy", "tạo lại đơn vừa mới hủy, giảm bớt lại 1 ngày",
            "cách rút đơn", "đơn đã duyệt có rút được không", "Đơn bị từ chối thì làm gì?", "ai duyệt đơn của tôi",
            "đơn của tôi duyệt chưa", "có đơn nào chờ duyệt không", "quy định rút đơn thế nào", "hủy đơn này đi",
            "nhân viên có được rút đơn không", "đơn nào chưa duyệt", "có đơn nào cần duyệt không",
            "tôi có đơn nào bị từ chối không", "ai là người duyệt đơn", "đơn tôi gửi hôm qua đã được duyệt chưa",
            "Rút đơn đã duyệt cần ai đồng ý?", "Đơn nghỉ phải được duyệt trước mấy ngày?", "rút đơn của An giúp tôi",
        ):
            with self.subTest(text):
                self.assertIsNone(team_request_state(PEOPLE.names_replaced(text)))


class TestAnswers(unittest.TestCase):
    def ask(self, text, *rows, groups=(RESPONSIBLE, HR), replies=(), names=("Trần Minh An", "Vũ Tiến Dũng")):
        context = fake_context(FakeEnv(groups=groups, colleagues=names))
        self.approvals = context.approvals
        self.approvals._team = list(rows)
        self.llm = FakeLlmClient(intents=lambda _text: ("data_action", 0.95), replies=replies)
        self.logged = logged = []

        class Log(CallLog):
            def record(self, kind, operation, **values):
                logged.append((kind, operation, values.get("arguments")))

        return Orchestrator(self.llm, tools=ToolLoop(self.llm, registry, context, Log()),
                            people=context.session.people).handle(text)

    def test_hr_gets_the_withdrawn_requests_without_the_model(self):
        for text in TestQuestion.QUESTIONS[WITHDRAWN][:3]:
            with self.subTest(text):
                answer = self.ask(text, row())["answer"]
                self.assertIn("Có 1 đơn nghỉ trong công ty đã rút hoặc đã hủy:", answer)
                self.assertIn("- Trần Minh An: Phép năm, từ 04/01/2027 đến 07/01/2027, 4 ngày, đã rút ngày 31/12/2026",
                              answer)
                self.assertNotIn(" bởi ", answer)  # tự rút thì không nhắc lại tên
                self.assertEqual(self.llm.calls, [])  # họ tên không ra khỏi máy chủ (DEC-16)
                self.assertEqual(self.logged, [("tool", "get_team_leave_requests", {"state": "withdrawn"})])

    def test_who_did_it(self):
        answer = self.ask("ai rút đơn", row(by="Phạm Quỳnh Chi"))["answer"]
        self.assertIn("đã rút ngày 31/12/2026 bởi Phạm Quỳnh Chi", answer)

    def test_nothing_withdrawn(self):
        self.assertEqual(self.ask("có ai rút đơn không")["answer"].split("\n")[0],
                         "Chưa có đơn nghỉ nào trong công ty đã rút hoặc đã hủy.")

    def test_manager_is_told_the_scope(self):
        answer = self.ask("có ai rút đơn không", groups=[RESPONSIBLE])["answer"]
        self.assertIn("của nhân viên anh/chị phụ trách", answer)

    def test_only_the_person_asked_about(self):
        rows = row(), row("Vũ Tiến Dũng", by="Vũ Tiến Dũng")
        answer = self.ask("An đã rút đơn chưa", *rows)["answer"]
        self.assertIn("Trần Minh An", answer)
        self.assertNotIn("Vũ Tiến Dũng", answer)
        self.assertIn("Chưa có đơn nghỉ nào của người anh/chị hỏi", self.ask("Dũng rút đơn chưa", row())["answer"])

    def test_period_in_the_question(self):
        self.ask("hôm nay có ai rút đơn không")
        self.assertEqual(self.approvals.asked[:3], ("withdrawn", date(2026, 12, 22), date(2026, 12, 22)))
        self.ask("có ai rút đơn không")
        self.assertEqual(self.approvals.asked[:3], ("withdrawn", None, None))

    def test_long_list_is_cut(self):
        answer = self.ask("có ai rút đơn không", *[row(day=n) for n in range(1, 13)])["answer"]
        self.assertEqual(answer.count("Phép năm"), 10)
        self.assertIn("Còn 2 đơn nữa.", answer)

    def test_employee_asks_about_their_own_requests(self):
        self.ask("có đơn nào đã được rút chưa", row(), groups=(), replies=["Anh/chị chưa rút đơn nào."])
        self.assertTrue(self.llm.calls)  # đi đường bình thường, tra đơn của chính họ
        with self.assertRaises(ToolError) as caught:
            registry.dispatch(fake_context(), "get_team_leave_requests", {"state": "withdrawn"})
        self.assertEqual(caught.exception.code, "TOOL_NOT_ALLOWED")


if __name__ == "__main__":
    unittest.main()
