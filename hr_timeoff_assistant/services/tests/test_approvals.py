"""Kiểm thử HTA-26: get_pending_approvals (T-APPR-01, T-SEC-06; REQ-APPR-02, REQ-APPR-03, REQ-SEC-05).

Ai được duyệt đơn nào là việc của Odoo, kiểm ở ``tests/test_approvals.py``.
"""

import json
import unittest
from datetime import date, timedelta

from ..adapters.fake_llm import FakeLlmClient
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..application.tools.approvals import DECIDE_IN_ODOO, MAX_LINES
from ..ports.approvals import PendingApproval
from .fakes import FakeEnv, fake_context

NAME = "get_pending_approvals"
MANAGER = "hr_holidays.group_hr_holidays_responsible"
TODAY = date(2026, 12, 22)


def pending(name="Lê Thị Chi", start=date(2026, 12, 28), end=date(2026, 12, 30), days=3.0, waited=2, second=False,
            leave_id=17):
    return PendingApproval(name, "Phép năm", start, end, days, TODAY - timedelta(days=waited), second,
                           f"/odoo/time-off-approval/{leave_id}")


def manager_context(*approvals):
    return fake_context(FakeEnv(groups=[MANAGER]), today=TODAY, approvals=approvals)


def answer(*approvals):
    return registry.dispatch(manager_context(*approvals), NAME, {})["answer"]


class TestAnswer(unittest.TestCase):

    def test_one_request(self):
        self.assertEqual(answer(pending()), "\n".join([
            "Có 1 đơn nghỉ đang chờ anh/chị duyệt:",
            "- Lê Thị Chi: Phép năm, từ 28/12/2026 đến 30/12/2026, 3 ngày, đã chờ 2 ngày",
            "  [Mở đơn](/odoo/time-off-approval/17)",
            "",
            DECIDE_IN_ODOO,
        ]))

    def test_single_half_day_sent_today_second_approval(self):
        day = date(2026, 12, 28)
        self.assertIn("- Lê Thị Chi: Phép năm, ngày 28/12/2026, 0,5 ngày, gửi hôm nay, chờ duyệt lần hai\n",
                      answer(pending(start=day, end=day, days=0.5, waited=0, second=True)))

    def test_nothing_is_waiting(self):
        self.assertEqual(answer(), "Hiện không có đơn nghỉ nào đang chờ anh/chị duyệt.")

    def test_long_list_is_cut_and_says_how_many_are_left(self):
        text = answer(*(pending(leave_id=i) for i in range(MAX_LINES + 3)))
        self.assertIn(f"Có {MAX_LINES + 3} đơn nghỉ", text)
        self.assertEqual(text.count("[Mở đơn]"), MAX_LINES)
        self.assertIn("Còn 3 đơn nữa. [Mở danh sách đơn chờ duyệt](/odoo/time-off-approval)", text)


class TestPermissionAndPrivacy(unittest.TestCase):

    def ask(self, ctx, replies):
        self.logged = []
        test = self

        class Log:
            def record(self, *args, **kwargs):
                test.logged.append((args, kwargs))

        self.llm = FakeLlmClient(replies=replies)
        return ToolLoop(self.llm, registry, ctx, Log()).run("Có đơn nào đang chờ tôi duyệt không?")

    def test_only_managers_are_offered_the_tool(self):
        def names(ctx):
            return {declared["name"] for declared in registry.declarations(ctx)}
        self.assertIn(NAME, names(manager_context()))
        self.assertNotIn(NAME, names(fake_context()))

    def test_employee_is_refused_even_if_the_model_calls_it(self):  # UC-05 (a): từ chối và ghi nhật ký
        ctx = fake_context(approvals=[pending()])
        with self.assertRaises(ToolError) as caught:
            registry.dispatch(ctx, NAME, {})
        self.assertEqual(caught.exception.code, "TOOL_NOT_ALLOWED")
        out = self.ask(ctx, [{"tool_call": {"name": NAME, "arguments": {}, "call_id": "c1"}}])
        self.assertIn("không có quyền", out["answer"])
        self.assertNotIn("Lê Thị Chi", out["answer"])
        self.assertEqual([kw.get("error_code") for args, kw in self.logged if args[0] == "tool"], ["TOOL_NOT_ALLOWED"])

    def test_names_reach_the_manager_but_never_the_model(self):  # DEC-16
        out = self.ask(manager_context(pending()), [
            {"tool_call": {"name": NAME, "arguments": {}, "call_id": "c1"}}, "Không được gọi lượt này"])
        self.assertIn("Lê Thị Chi", out["answer"])
        self.assertIn(DECIDE_IN_ODOO, out["answer"])  # UC-05 (b)
        self.assertIsNone(out["pending_action"])
        self.assertEqual([kind for kind, _ in self.llm.calls], ["generate"])
        for seen in (self.llm.calls, self.logged, out["tool_calls"]):
            self.assertNotIn("Lê Thị Chi", json.dumps(seen, ensure_ascii=False, default=str))


if __name__ == "__main__":
    unittest.main()
