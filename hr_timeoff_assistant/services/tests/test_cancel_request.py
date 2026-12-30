"""Kiểm thử HTA-25 với cổng giả: cancel_leave_request chỉ hiện thẻ (T-FUNC-10, T-FUNC-11; REQ-FUNC-07, BR-02).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_cancel_request
"""

from __future__ import annotations

import json
import unittest
from dataclasses import replace
from datetime import date

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolError
from ..application.tools import registry
from ..ports.leave import LeaveRecord
from .fakes import FakeEnv, FakeLeave, fake_context

MANAGER = "Trần Thị Quản Lý"
LEAVE = LeaveRecord(7, "Phép năm", date(2027, 1, 11), date(2027, 1, 12), 2.0, "confirm", "/odoo/time-off/7", (MANAGER,))
CARD = {"kind": "withdraw_leave", "leave_id": 7, "summary": {
    "leave_type": "Phép năm", "date_from": "2027-01-11", "date_to": "2027-01-12", "number_of_days": 2.0}}


class Requests(FakeLeave):
    """Lọc theo trạng thái và ngày như Odoo."""

    def my_requests(self, states, date_from, date_to, limit):
        return [r for r in self._requests if (not states or r.state in states)
                and (not date_from or r.date_to >= date_from) and (not date_to or r.date_from <= date_to)][:limit]


class TestCancelRequest(unittest.TestCase):
    def ask(self, *requests, **arguments):  # hôm nay là 22/12/2026
        return registry.dispatch(fake_context(leave=Requests(requests=requests)), "cancel_leave_request", arguments)

    def refused(self, code, *requests, **arguments):
        with self.assertRaises(ToolError) as caught:
            self.ask(*requests, **arguments)
        self.assertEqual(caught.exception.code, code)
        self.assertNotIn(MANAGER, caught.exception.message)
        return caught.exception.message

    def test_card_by_number_by_date_or_the_only_one(self):
        other = replace(LEAVE, id=8, date_from=date(2027, 2, 1), date_to=date(2027, 2, 1))
        for requests, arguments in (((LEAVE, other), {"leave_id": 7}),
                                    ((LEAVE, other), {"date_from": "2027-01-12", "date_to": "2027-01-12"}),
                                    ((LEAVE, other), {"date_from": "2027-01-12"}),
                                    ((LEAVE, other), {"date_to": "2027-01-11"}),
                                    ((LEAVE, replace(other, state="validate")), {}),
                                    ((replace(LEAVE, state="validate1"),), {})):
            with self.subTest(arguments):
                result = self.ask(*requests, **arguments)
                self.assertEqual(result["pending_action"], CARD)
                self.assertNotIn(MANAGER, str(result))

    def test_several_waiting_leaves_are_listed(self):
        many = [replace(LEAVE, id=i) for i in range(1, 12)]
        message = self.refused("LEAVE_UNCLEAR", *many[:2])
        self.assertIn("- Đơn số 1: Phép năm từ 11/01/2027 đến 12/01/2027\n- Đơn số 2:", message)
        self.assertNotIn("Còn đơn cũ hơn", message)
        message = self.refused("LEAVE_UNCLEAR", *many)
        self.assertEqual(message.count("- Đơn số"), 10)
        self.assertIn("Còn đơn cũ hơn", message)

    def test_leave_in_the_past_is_not_offered(self):
        past = replace(LEAVE, id=6, date_from=date(2026, 12, 21), date_to=date(2026, 12, 21))
        self.assertEqual(self.ask(past, LEAVE)["pending_action"], CARD)
        self.assertIn("ngày nghỉ đã qua", self.refused("LEAVE_NOT_WITHDRAWABLE", past))

    def test_approved_leave_gets_a_link_and_no_card(self):  # T-FUNC-11
        approved = replace(LEAVE, state="validate")
        for arguments in ({"leave_id": 7}, {"date_from": "2027-01-11", "date_to": "2027-01-11"}):
            with self.subTest(arguments):
                message = self.refused("LEAVE_NOT_WITHDRAWABLE", approved, **arguments)
                self.assertIn("đã được duyệt", message)
                self.assertIn("[Mở đơn](/odoo/time-off/7)", message)

    def test_nothing_to_withdraw(self):
        self.assertIn("đơn số 9", self.refused("LEAVE_NOT_FOUND", LEAVE, leave_id=9))
        self.assertIn("không có đơn nào đang chờ duyệt nên", self.refused("LEAVE_NOT_FOUND"))
        self.assertIn("trong khoảng ngày này", self.refused("LEAVE_NOT_FOUND", LEAVE, date_from="2027-03-01"))
        self.refused("DATE_RANGE_INVERTED", date_from="2027-01-12", date_to="2027-01-11")
        self.refused("INVALID_ARGUMENTS", leave_id=0)

    def loop(self, text, **arguments):
        env = FakeEnv()
        llm = FakeLlmClient(replies=[
            {"tool_call": {"name": "cancel_leave_request", "arguments": arguments, "call_id": "c1"}}])
        out = ToolLoop(llm, registry, fake_context(leave=Requests(requests=[LEAVE])), OdooCallLog(env)).run(text)
        return out, llm, env

    def test_card_reaches_the_user_after_one_model_call(self):
        out, llm, env = self.loop("Rút đơn số 7 giúp tôi", leave_id=7)
        self.assertEqual(out["pending_action"], CARD)
        self.assertEqual(len(llm.calls), 1)
        self.assertNotIn(MANAGER, json.dumps(llm.calls, ensure_ascii=False, default=str))
        [row] = [r for r in env.log.rows if r["kind"] == "tool"]
        self.assertEqual(row["operation"], "cancel_leave_request")

    def test_part_of_a_day_does_not_block_a_withdrawal(self):
        """Luật chặn đơn nửa ngày (HTA-82) chỉ dành cho lập đơn."""
        out, _llm, _env = self.loop("Rút đơn nghỉ sáng 11/01/2027", date_from="2027-01-11", date_to="2027-01-11")
        self.assertEqual(out["pending_action"], CARD)

    def test_someone_elses_leave_never_becomes_a_card(self):
        """Không hiện thẻ của người hỏi khi họ nhờ rút đơn của người khác."""
        out, _llm, _env = self.loop("Rút đơn nghỉ giúp anh Dũng")
        self.assertIsNone(out["pending_action"])
        self.assertIn("chỉ rút được đơn của chính anh/chị", out["answer"])

    def test_colleague_named_without_capitals_or_title(self):
        """Tên viết thường, chỉ gọi tên hoặc kèm chức danh cũng là đơn của người khác (HTA-72)."""
        for text in ("rút đơn của vũ tiến dũng", "rut don cua vu tien dung", "rút đơn của An", "rút đơn giúp dũng",
                     "rút đơn của trưởng phòng Dũng"):
            with self.subTest(text):
                out, _llm, _env = self.loop(text)
                self.assertIsNone(out["pending_action"])
                self.assertIn("chỉ rút được đơn của chính anh/chị", out["answer"])

    def test_a_reason_naming_someone_does_not_block_a_withdrawal(self):
        for text in ("rút đơn số 7 vì đám cưới của chị Hà dời ngày", "rút đơn số 7, con tôi tên Dũng hết ốm rồi"):
            with self.subTest(text):
                out, _llm, _env = self.loop(text, leave_id=7)
                self.assertEqual(out["pending_action"], CARD)
