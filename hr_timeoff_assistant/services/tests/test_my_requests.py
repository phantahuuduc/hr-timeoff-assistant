"""Kiểm thử HTA-21 với cổng giả: get_my_leave_requests (T-FUNC-07; REQ-FUNC-06, REQ-SEC-05).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_my_requests
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..domain.leave_request import LEAVE_STATE_LABELS, LeaveCalculatorError
from ..ports.leave import LeaveRecord
from .fakes import FakeEnv, FakeLeave, fake_context

MANAGER = "Trần Thị Quản Lý"


def record(number=7, state="confirm", days=2.0, end=date(2027, 1, 12), waiting_for=(MANAGER,)):
    return LeaveRecord(number, "Phép năm", date(2027, 1, 11), end, days, state, f"/odoo/time-off/{number}", waiting_for)


class TestMyRequests(unittest.TestCase):
    def ask(self, requests=(), error=None, **arguments):
        self.leave = FakeLeave(requests=requests, error=error)
        return registry.dispatch(fake_context(leave=self.leave), "get_my_leave_requests", arguments)

    def test_one_line_and_one_link_each(self):
        result = self.ask([record(), record(5, "validate", 0.5, date(2027, 1, 11), ())])
        self.assertEqual(result["answer"], "\n".join([
            "Anh/chị có 2 đơn nghỉ:",
            f"- Đơn số 7: Phép năm, từ 11/01/2027 đến 12/01/2027, 2 ngày, chờ duyệt (người duyệt: {MANAGER})",
            "  [Mở đơn](/odoo/time-off/7)",
            "- Đơn số 5: Phép năm, ngày 11/01/2027, 0,5 ngày, đã duyệt",
            "  [Mở đơn](/odoo/time-off/5)"]))
        self.assertEqual(self.leave.requested, ((), None, None, 11))

    def test_every_state_has_a_vietnamese_label(self):
        result = self.ask([record(i, state) for i, state in enumerate(LEAVE_STATE_LABELS, 1)])
        self.assertEqual([r["state_label"] for r in result["requests"]], list(LEAVE_STATE_LABELS.values()))
        for label in LEAVE_STATE_LABELS.values():
            self.assertIn(label, result["answer"])

    def test_filters_reach_the_port(self):
        result = self.ask(state="waiting", date_from="2027-01-04", date_to="2027-01-08")
        self.assertEqual(self.leave.requested, (("confirm", "validate1"), date(2027, 1, 4), date(2027, 1, 8), 11))
        self.assertEqual(result["answer"],
                         "Anh/chị không có đơn nghỉ nào đang chờ duyệt từ 04/01/2027 đến 08/01/2027.")
        self.ask(state="approved", date_from="2027-01-04")
        self.assertEqual(self.leave.requested, (("validate",), date(2027, 1, 4), None, 11))

    def test_ten_at_most(self):
        result = self.ask([record(i) for i in range(1, 12)])
        self.assertEqual(len(result["requests"]), 10)
        self.assertIn("10 đơn nghỉ gần nhất", result["answer"])
        self.assertIn("Còn đơn cũ hơn. [Mở danh sách đơn của tôi](/odoo/time-off)", result["answer"])
        self.assertNotIn("Còn đơn cũ hơn", self.ask([record(i) for i in range(1, 11)])["answer"])

    def test_errors(self):
        for code, kwargs in (("DATE_RANGE_INVERTED", {"date_from": "2027-01-08", "date_to": "2027-01-04"}),
                             ("NO_EMPLOYEE", {"error": LeaveCalculatorError("NO_EMPLOYEE")}),
                             ("INVALID_ARGUMENTS", {"state": "draft"})):
            with self.subTest(code), self.assertRaises(ToolError) as caught:
                self.ask(**kwargs)
            self.assertEqual(caught.exception.code, code)

    def test_approver_name_never_reaches_the_model(self):
        env = FakeEnv()
        llm = FakeLlmClient(replies=[{"tool_call": {
            "name": "get_my_leave_requests", "arguments": {"state": "waiting"}, "call_id": "c1"}}])
        loop = ToolLoop(llm, registry, fake_context(env, leave=FakeLeave(requests=[record()])), OdooCallLog(env))
        result = loop.run("Đơn của tôi duyệt chưa?")
        self.assertIn(MANAGER, result["answer"])
        self.assertNotIn(MANAGER, json.dumps(llm.calls, ensure_ascii=False, default=str))
        self.assertNotIn(MANAGER, json.dumps(env.log.rows, ensure_ascii=False, default=str))
        self.assertTrue(loop.is_private("get_my_leave_requests"))


if __name__ == "__main__":
    unittest.main()
