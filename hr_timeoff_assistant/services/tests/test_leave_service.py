"""Kiểm thử HTA-24, HTA-25 với cổng giả: gửi và hủy bản nháp, rút đơn (T-FUNC-04, T-FUNC-05, T-FUNC-06, T-FUNC-10,
T-FUNC-11, T-FUNC-12, T-SEC-07).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_leave_service
"""

from __future__ import annotations

import unittest
from dataclasses import fields, replace
from datetime import date

from ..adapters.odoo_session import OdooSession
from ..application.chat_service import ChatError
from ..application.leave_service import LeaveRequestService
from ..application.tool_registry import ToolContext
from ..domain.leave_request import LeaveCalculatorError
from ..ports.call_log import CallLog
from ..ports.drafts import StoredDraft
from ..ports.leave import LeaveBalance, LeaveRecord, OwnLeave, PublicHoliday
from ..ports.leave_writer import LeaveRefused
from .fakes import FakeEnv, FakeLeave, FakeLeaveWriter, MemoryConversations, MemoryDrafts

DRAFT = StoredDraft(
    id=17, state="pending", is_overdue=False, leave_type_id=3, leave_type="Phép năm", requires_allocation=True,
    date_from=date(2026, 12, 28), date_to=date(2026, 12, 29), reason="Đi khám bệnh", conversation_id=5)


LEAVE = LeaveRecord(88, "Phép năm", date(2026, 12, 28), date(2026, 12, 29), 2.0, "confirm", "/odoo/time-off/88",
                    ("Trần Thị Quản Lý",))


class MemoryLog(CallLog):
    def __init__(self):
        self.rows = []

    def record(self, kind, operation, *, arguments=None, error_code=None, **_numbers):
        self.rows.append((kind, operation, arguments, error_code))


class PgError(Exception):
    pgcode = "40001"


class TestLeaveRequestService(unittest.TestCase):
    def service(self, draft=DRAFT, leave=None, writer=None, post_summary=None):
        self.env = FakeEnv()
        self.drafts = MemoryDrafts(draft)
        self.writer = writer or FakeLeaveWriter()
        self.log = MemoryLog()
        self.conversations = MemoryConversations(owned=(5,))
        self.log_conversations, self.summarized = [], []

        def log_for(conversation_id):
            self.log_conversations.append(conversation_id)
            return self.log

        return LeaveRequestService(
            OdooSession(self.env, today=date(2026, 12, 22)), self.drafts, leave or FakeLeave(), self.writer,
            self.conversations, log_for, post_summary or self.summarized.append)

    def refused(self, call, code):
        with self.assertRaises(ChatError) as caught:
            call()
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.log.rows[-1][3], code)
        return caught.exception.message

    def test_submit_creates_one_leave_and_closes_the_draft(self):
        result = self.service().submit(17)
        self.assertEqual(result, {"leave_id": 88, "leave_name": "Phép năm 28/12–29/12",
                                  "url": "/odoo/time-off/88", "state": "confirm"})
        self.assertEqual(self.writer.created, [DRAFT])
        self.assertEqual(self.drafts.closed, [(17, "submitted", 88)])
        self.assertEqual(self.summarized, [88])

    def test_one_day_leave_name(self):
        service = self.service(replace(DRAFT, date_to=DRAFT.date_from))
        self.assertEqual(service.submit(17)["leave_name"], "Phép năm 28/12")

    def test_second_submit_is_refused(self):
        service = self.service()
        service.submit(17)
        message = self.refused(lambda: service.submit(17), "DRAFT_ALREADY_PROCESSED")
        self.assertIn("đã được gửi", message)
        self.assertIn("[Mở đơn](/odoo/time-off/88)", message)
        self.assertEqual(len(self.writer.created), 1)

    def test_submitted_draft_whose_leave_is_gone_has_no_link(self):
        service = self.service(replace(DRAFT, state="submitted"))
        message = self.refused(lambda: service.submit(17), "DRAFT_ALREADY_PROCESSED")
        self.assertIn("Time Off", message)
        self.assertNotIn("](", message)

    def test_result_is_saved_in_the_history(self):
        for state, text in (("confirm", "Đã gửi đơn nghỉ, đơn đang chờ duyệt."), ("validate", "Đã tạo đơn nghỉ.")):
            with self.subTest(state):
                self.service(writer=FakeLeaveWriter(state=state)).submit(17)
                self.assertEqual(self.conversations.data[5], [
                    {"role": "assistant", "body": f"{text} [Mở đơn](/odoo/time-off/88)"}])

    def test_nothing_is_saved_outside_own_conversation(self):
        for conversation_id in (None, 6):
            with self.subTest(conversation_id):
                self.service(replace(DRAFT, conversation_id=conversation_id)).submit(17)
                self.assertEqual(self.conversations.data, {5: []})

    def test_refused_leave_saves_nothing(self):
        service = self.service(writer=FakeLeaveWriter(error=LeaveRefused()))
        self.refused(lambda: service.submit(17), "LEAVE_VALIDATION_FAILED")
        self.assertEqual(self.conversations.data[5], [])

    def test_cancelled_or_replaced_draft_is_refused(self):
        service = self.service(replace(DRAFT, state="cancelled"))
        self.assertIn("đã hủy", self.refused(lambda: service.submit(17), "DRAFT_ALREADY_PROCESSED"))
        self.assertEqual(self.writer.created, [])

    def test_overdue_draft_expires(self):
        service = self.service(replace(DRAFT, is_overdue=True))
        for _click in range(2):
            self.assertIn("quá hạn", self.refused(lambda: service.submit(17), "DRAFT_EXPIRED"))
        self.assertEqual(self.drafts.closed, [(17, "expired", None)])
        self.assertEqual(self.writer.created, [])

    def test_unknown_draft_is_forbidden(self):
        service = self.service()
        for call in (service.submit, service.cancel):
            self.refused(lambda call=call: call(99), "FORBIDDEN")

    def test_cancel(self):
        service = self.service()
        self.assertEqual(service.cancel(17), {"draft_id": 17, "state": "cancelled"})
        self.refused(lambda: service.cancel(17), "DRAFT_ALREADY_PROCESSED")
        self.refused(lambda: service.submit(17), "DRAFT_ALREADY_PROCESSED")
        self.assertEqual(self.writer.created, [])

    def test_refusal_is_explained_and_keeps_the_draft(self):
        own = OwnLeave("Nghỉ ốm", date(2026, 12, 29), date(2026, 12, 30), "validate")
        holiday = PublicHoliday("Quốc khánh", DRAFT.date_from, DRAFT.date_to)
        poor = [LeaveBalance("Phép năm", allocated=5, taken=3.5, pending=0, remaining=1.5)]
        rich = [LeaveBalance("Phép năm", allocated=12, taken=0, pending=0, remaining=12)]
        cases = [
            ("trùng ngày", FakeLeave(poor, own_leaves=[own]), LeaveRefused(True),
             "Nghỉ ốm từ 29/12/2026 đến 30/12/2026 (đã duyệt)"),
            ("lịch vừa có ngày lễ", FakeLeave(rich, days=0.0, holidays=[holiday]), LeaveRefused(), "không bị trừ phép"),
            ("lịch thiếu ngày lễ", FakeLeave(rich, days=2.0, missing=[holiday]), LeaveRefused(), "Nạp ngày lễ"),
            ("ngày bắt buộc", FakeLeave(poor, days=2.0), LeaveRefused(True), "yêu cầu đi làm"),
            ("thiếu số dư", FakeLeave(poor, days=2.0), LeaveRefused(), "cần 2 ngày, anh/chị còn 1,5 ngày"),
            ("chưa được cấp", FakeLeave([], days=2.0), LeaveRefused(), "còn 0 ngày"),
            ("lý do khác", FakeLeave(rich, days=2.0), LeaveRefused(), "Odoo không nhận đơn này"),
            ("loại phép bị lưu trữ", FakeLeave(rich), LeaveCalculatorError("INVALID_LEAVE_TYPE"),
             "không dùng được"),
        ]
        for name, leave, error, expected in cases:
            with self.subTest(name):
                service = self.service(leave=leave, writer=FakeLeaveWriter(error=error))
                self.assertIn(expected, self.refused(lambda s=service: s.submit(17), "LEAVE_VALIDATION_FAILED"))
                self.assertEqual(self.drafts.closed, [])

    def test_type_without_allocation_never_blames_the_balance(self):
        service = self.service(replace(DRAFT, requires_allocation=False), writer=FakeLeaveWriter(error=LeaveRefused()))
        self.assertNotIn("Số dư", self.refused(lambda: service.submit(17), "LEAVE_VALIDATION_FAILED"))

    def test_broken_summary_does_not_lose_the_leave(self):
        name = "Nguyễn Văn A"  # ngoài dòng raise, vì log có in dòng mã gây lỗi

        def broken(_leave_id):
            raise ValueError(name)

        with self.assertLogs("services.application.leave_service", "WARNING") as logs:
            result = self.service(post_summary=broken).submit(17)
        self.assertEqual(result["leave_id"], 88)
        self.assertEqual(self.env.cr.rolled_back, 1)
        self.assertNotIn("Nguyễn", "".join(logs.output))

    def test_write_conflict_reaches_odoo(self):
        def conflict(_leave_id):
            raise PgError

        with self.assertRaises(PgError):
            self.service(post_summary=conflict).submit(17)

    def test_log_has_ids_and_dates_only(self):
        service = self.service()
        service.submit(17)
        self.assertEqual(self.log.rows, [("tool", "submit_leave_request", {
            "draft_id": 17, "leave_id": 88, "date_from": "2026-12-28", "date_to": "2026-12-29"}, None)])
        self.assertEqual(self.log_conversations, [5])

    def test_tools_cannot_reach_the_writer(self):  # BR-02
        self.assertEqual({f.name for f in fields(ToolContext)}, {"session", "leave", "approvals", "drafts", "question"})

    # --- rút đơn đang chờ duyệt (HTA-25) --------------------------------------------

    def withdrawal(self, writer=None, **change):
        return self.service(leave=FakeLeave(requests=[replace(LEAVE, **change)]), writer=writer)

    def test_withdraw_deletes_the_waiting_leave(self):  # T-FUNC-10
        for state in ("confirm", "validate1"):
            with self.subTest(state):
                result = self.withdrawal(state=state).withdraw(88)
                self.assertEqual(result, {"leave_id": 88, "withdrawn": True})
                self.assertEqual(self.writer.withdrawn, [88])
                self.assertEqual(self.conversations.data[5], [{"role": "assistant", "body": "Đã rút đơn nghỉ."}])
                self.assertEqual(self.log.rows, [("tool", "withdraw_leave_request", {
                    "leave_id": 88, "date_from": "2026-12-28", "date_to": "2026-12-29"}, None)])
                self.assertEqual(self.log_conversations, [5])

    def test_withdraw_without_an_open_conversation(self):
        service = self.withdrawal()
        self.conversations.data.clear()
        self.assertTrue(service.withdraw(88)["withdrawn"])
        self.assertEqual(self.log_conversations, [None])

    def test_what_cannot_be_withdrawn(self):  # T-FUNC-11
        cases = (({"state": "validate"}, "đã được duyệt"), ({"state": "refuse"}, "bị từ chối"),
                 ({"state": "cancel"}, "đã hủy"), ({"date_from": date(2026, 12, 21)}, "ngày nghỉ đã qua"))
        for change, expected in cases:
            with self.subTest(expected):
                service = self.withdrawal(**change)
                message = self.refused(lambda s=service: s.withdraw(88), "LEAVE_NOT_WITHDRAWABLE")
                self.assertIn(expected, message)
                self.assertIn("[Mở đơn](/odoo/time-off/88)", message)
                self.assertEqual((self.writer.withdrawn, self.conversations.data[5]), ([], []))

    def test_leave_starting_today_can_still_be_withdrawn(self):
        self.assertTrue(self.withdrawal(date_from=date(2026, 12, 22)).withdraw(88)["withdrawn"])

    def test_odoo_refuses_the_withdrawal(self):
        service = self.withdrawal(writer=FakeLeaveWriter(error=LeaveRefused()))
        message = self.refused(lambda: service.withdraw(88), "LEAVE_NOT_WITHDRAWABLE")
        self.assertIn("[Mở đơn](/odoo/time-off/88)", message)
        self.assertEqual(self.conversations.data[5], [])

    def test_unknown_leave_is_forbidden(self):  # T-FUNC-12
        for leave in (FakeLeave(), FakeLeave(error=LeaveCalculatorError("NO_EMPLOYEE"))):
            service = self.service(leave=leave)
            self.assertIn("không tìm thấy", self.refused(lambda s=service: s.withdraw(88), "FORBIDDEN"))
            self.assertEqual(self.log.rows[-1][2], {"leave_id": 88})
            self.assertEqual(self.writer.withdrawn, [])

    # --- hiện lại thẻ khi tải lại trang (HTA-83, T-CHAT-07) ------------------------

    def test_waiting_card_has_everything_the_first_card_had(self):
        warnings = [{"code": "TEAM_OVERLAP", "text": "Có 1 đồng nghiệp cùng phòng nghỉ."}]
        leave = FakeLeave([LeaveBalance("Phép năm", allocated=12, taken=6, pending=1, remaining=5)], days=2.0)
        card = self.service(replace(DRAFT, warnings=warnings), leave=leave).waiting_card(5)
        self.assertEqual(card, {
            "kind": "create_leave", "draft_id": 17, "warnings": warnings,
            "summary": {"leave_type": "Phép năm", "date_from": "2026-12-28", "date_to": "2026-12-29",
                        "number_of_days": 2.0, "balance_before": 5, "balance_after": 3.0, "balance_unit": "day",
                        "reason": "Đi khám bệnh"}})
        self.assertEqual((self.drafts.closed, self.writer.created, self.log.rows), ([], [], []))

    def test_no_card_when_it_cannot_be_confirmed(self):
        for change in ({"state": "submitted"}, {"state": "cancelled"}, {"state": "expired"}, {"is_overdue": True},
                       {"conversation_id": 6}, {"conversation_id": None}):
            with self.subTest(change):
                self.assertIsNone(self.service(replace(DRAFT, **change)).waiting_card(5))

    def test_broken_card_does_not_break_the_history(self):
        service = self.service(leave=FakeLeave(error=LeaveCalculatorError("INVALID_LEAVE_TYPE")))
        with self.assertLogs("services.application.leave_service", "WARNING") as logs:
            self.assertIsNone(service.waiting_card(5))
        self.assertNotIn("khám bệnh", str(logs.output))
        self.assertEqual(self.env.cr.rolled_back, 1)
        with self.assertRaises(PgError):  # tranh chấp ghi thì Odoo phải chạy lại cả yêu cầu
            self.service(leave=FakeLeave(error=PgError())).waiting_card(5)
