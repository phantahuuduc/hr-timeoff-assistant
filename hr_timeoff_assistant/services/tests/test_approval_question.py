"""HTA-72: người có quyền duyệt hỏi đơn chờ duyệt thì không nhận danh sách đơn của chính họ (T-APPR-01)."""

import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from ..domain.approval_question import asks_waiting_requests
from .fakes import FakeEnv, fake_context

GROUP = "hr_holidays.group_hr_holidays_responsible"


class TestAsksWaitingRequests(unittest.TestCase):
    def test_general_questions(self):
        for text in ("Có đơn nào đang chờ duyệt không?", "co don nao cho duyet khong", "Còn đơn nào chưa duyệt?",
                     "Đơn nào cần duyệt?", "Có đơn nào chờ tôi duyệt không?", "Các đơn nghỉ đang chờ phê duyệt",
                     "Phòng tôi có đơn nào chờ duyệt không?"):
            with self.subTest(text):
                self.assertTrue(asks_waiting_requests(text))

    def test_own_requests_and_other_questions(self):
        for text in ("Đơn của tôi được duyệt chưa?", "Đơn của tôi còn chờ duyệt không?",
                     "Tôi có đơn nào chờ duyệt không?",
                     "Đơn tôi gửi hôm qua chưa duyệt à?", "Đơn đang chờ ai duyệt?",
                     "Tôi còn mấy ngày phép?", "Rút đơn giúp tôi", ""):
            with self.subTest(text):
                self.assertFalse(asks_waiting_requests(text))


class TestToolLoop(unittest.TestCase):
    def ask(self, text, *groups):
        registry, ran = ToolRegistry(), []
        for name, group in (("get_my_leave_requests", None), ("get_pending_approvals", GROUP)):
            schema = {"type": "object", "properties": {"state": {"type": "string"}} if group is None else {}}
            registry.tool(name, "Xem đơn.", schema, group=group, direct_answer=True, about_others=bool(group))(
                lambda ctx, _name=name, **arguments: ran.append(_name) or {"answer": _name})
        llm = FakeLlmClient(replies=[{"tool_call": {
            "name": "get_my_leave_requests", "arguments": {"state": "waiting"}, "call_id": "c1"}}])
        env = FakeEnv(groups=groups)
        out = ToolLoop(llm, registry, fake_context(env, date(2026, 12, 30)), OdooCallLog(env, 3)).run(text)
        self.assertEqual(ran, [out["answer"]])
        self.assertEqual(out["tool_calls"][0]["name"], out["answer"])
        return out["answer"]

    def test_an_approver_sees_requests_waiting_for_them(self):
        self.assertEqual(self.ask("Có đơn nào đang chờ duyệt không?", GROUP), "get_pending_approvals")

    def test_own_requests_stay_own(self):
        self.assertEqual(self.ask("Đơn của tôi còn chờ duyệt không?", GROUP), "get_my_leave_requests")

    def test_an_employee_still_sees_their_own(self):
        self.assertEqual(self.ask("Có đơn nào đang chờ duyệt không?"), "get_my_leave_requests")


if __name__ == "__main__":
    unittest.main()
