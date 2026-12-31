"""Kiểm thử HTA-24, HTA-83 trong Odoo thật: ``chat/confirm``, ``chat/cancel``, thẻ hiện lại trong ``chat/history``
(T-CHAT-07, T-FUNC-04, T-FUNC-05, T-FUNC-06, T-SEC-07; REQ-FUNC-05, REQ-LEAVE-01, BR-02, BR-09, BR-11).

Chạy bằng quyền nhân viên thường. Các bước với cổng giả ở ``services/tests/test_leave_service.py``.
"""
import json
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from ..services.application.chat_service import ChatError
from ..services.application.tools import registry
from ..services.bootstrap import leave_request_service, tool_context
from ..services.domain.leave_request import CANCELLED
from ..services.ports.approvals import SUMMARY_MARKER
from .common import HtaCommon, future_monday

CONFIRM = "/hr_timeoff_assistant/chat/confirm"
CANCEL = "/hr_timeoff_assistant/chat/cancel"
HISTORY = "/hr_timeoff_assistant/chat/history"


class ConfirmCase(HtaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.monday = future_monday(12)
        cls.conversation = cls.env["hr.timeoff.assistant.conversation"].create({"user_id": cls.u_a.id})
        cls.Draft = cls.env["hr.timeoff.assistant.draft"]
        cls.Leave = cls.env["hr.leave"]

    def prepare(self, *args, **kwargs):
        return self.Draft.browse(self.prepare_card(*args, **kwargs)["draft_id"])

    def prepare_card(self, leave_type=None, start=None, days=2, user=None, conversation=None, **arguments):
        user = user or self.u_a
        start = start or self.monday
        conversation = conversation or (self.conversation if user == self.u_a else None)
        context = tool_context(self.env(user=user), conversation.id if conversation else None)
        result = registry.dispatch(context, "prepare_leave_request", {
            "leave_type_name": (leave_type or self.lt_alloc).name, "date_from": str(start),
            "date_to": str(start + timedelta(days=days - 1)), **arguments}, from_model=False)
        return result["pending_action"]

    def leaves_of_a(self):
        return self.Leave.search([("employee_id", "=", self.emp_a.id)])

    def logs(self):
        return self.env["hr.timeoff.assistant.log"].search([("kind", "=", "tool")], order="id")


@tagged("post_install", "-at_install", "hta_confirm")
class TestLeaveConfirm(ConfirmCase):

    def service(self, user=None):
        return leave_request_service(self.env(user=user or self.u_a))

    def refused(self, code, call, *args):
        with self.assertRaises(ChatError) as caught:
            call(*args)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.message

    def test_leave_matches_the_draft(self):
        draft = self.prepare(reason="Việc gia đình")
        result = self.service().submit(draft.id)
        leave = self.Leave.browse(result["leave_id"])
        self.assertEqual(leave.state, "confirm")
        self.assertEqual((leave.employee_id, leave.holiday_status_id, leave.create_uid),
                         (self.emp_a, self.lt_alloc, self.u_a))
        self.assertEqual((leave.date_from, leave.date_to, leave.number_of_days),
                         (draft.date_from, draft.date_to, draft.number_of_days))
        self.assertEqual(leave.private_name, "Việc gia đình")
        self.assertTrue(leave.assistant_origin)
        self.assertEqual(leave.assistant_conversation_id, self.conversation)
        self.assertEqual((draft.state, draft.leave_id), ("submitted", leave))
        self.assertEqual(result["url"], f"/odoo/time-off/{leave.id}")

    def test_dates_survive_time_zones(self):
        """Ngày trên đơn phải đúng ngày trên thẻ, kể cả khi nhân viên và lịch làm việc khác múi giờ."""
        for index, (employee_tz, calendar_tz) in enumerate([
            ("Asia/Ho_Chi_Minh", "Asia/Ho_Chi_Minh"), ("Asia/Ho_Chi_Minh", "UTC"),
            ("Pacific/Auckland", "UTC"), ("America/Los_Angeles", "Asia/Ho_Chi_Minh"),
        ]):
            with self.subTest(employee=employee_tz, calendar=calendar_tz):
                self.emp_a.resource_calendar_id = self.env.company.resource_calendar_id.copy({"tz": calendar_tz})
                self.emp_a.tz = employee_tz
                start = self.monday + timedelta(weeks=index)
                draft = self.prepare(self.lt_free, start=start)
                leave = self.Leave.browse(self.service().submit(draft.id)["leave_id"])
                self.assertEqual((leave.request_date_from, leave.request_date_to), (start, start + timedelta(days=1)))
                self.assertEqual((leave.date_from, leave.date_to), (draft.date_from, draft.date_to))

    def test_half_day_and_hour_types(self):
        for index, unit in enumerate(("half_day", "hour")):
            with self.subTest(unit):
                leave_type = self.env["hr.leave.type"].create({
                    "name": f"HTA loại {unit}", "requires_allocation": False, "request_unit": unit})
                draft = self.prepare(leave_type, start=self.monday + timedelta(weeks=index))
                leave = self.Leave.browse(self.service().submit(draft.id)["leave_id"])
                self.assertEqual((leave.date_from, leave.date_to, leave.number_of_days),
                                 (draft.date_from, draft.date_to, draft.number_of_days))

    def test_approver_summary_is_posted(self):
        leave = self.Leave.browse(self.service().submit(self.prepare().id)["leave_id"])
        notes = leave.message_ids.filtered(lambda m: SUMMARY_MARKER in (m.body or ""))
        self.assertEqual(len(notes), 1)

    def test_type_without_approval_is_validated_by_odoo(self):
        result = self.service().submit(self.prepare(self.lt_free).id)
        self.assertEqual(result["state"], "validate")

    def test_new_card_replaces_the_old_one(self):
        old = self.prepare()
        other = self.env["hr.timeoff.assistant.conversation"].create({"user_id": self.u_a.id})
        elsewhere = self.prepare(start=self.monday + timedelta(weeks=2), conversation=other)
        new = self.prepare(start=self.monday + timedelta(days=7))
        self.assertEqual((old.state, elsewhere.state, new.state), ("cancelled", "pending", "pending"))
        self.refused("DRAFT_ALREADY_PROCESSED", self.service().submit, old.id)
        self.service().submit(new.id)
        self.assertEqual(len(self.leaves_of_a()), 1)

    def test_only_the_owner_can_use_a_draft(self):
        draft = self.prepare()
        # Quản trị đọc được bản nháp của mọi người nhưng không được gửi hộ.
        for user in (self.u_b, self.u_hr, self.env.ref("base.user_admin")):
            for action in ("submit", "cancel"):
                with self.subTest(user=user.login, action=action):
                    self.refused("FORBIDDEN", getattr(self.service(user), action), draft.id)
        self.assertEqual(draft.state, "pending")
        self.assertFalse(self.leaves_of_a())

    def test_tampered_draft_never_creates_a_leave_for_someone_else(self):
        draft = self.prepare(self.lt_free)
        draft.with_user(self.u_a).write({"employee_id": self.emp_b.id})
        leave = self.Leave.browse(self.service().submit(draft.id)["leave_id"])
        self.assertEqual(leave.employee_id, self.emp_a)

    def test_tampered_conversation_gets_no_message(self):
        foreign = self.env["hr.timeoff.assistant.conversation"].create({"user_id": self.u_b.id})
        draft = self.prepare(self.lt_free)
        draft.with_user(self.u_a).write({"conversation_id": foreign.id})
        self.service().submit(draft.id)
        self.assertFalse(foreign.message_ids)

    def test_overlap_is_explained_and_draft_kept(self):
        draft = self.prepare()
        self.new_leave(self.emp_a, self.lt_alloc, self.monday, self.monday)
        message = self.refused("LEAVE_VALIDATION_FAILED", self.service().submit, draft.id)
        self.assertIn(f"ngày {self.monday:%d/%m/%Y} (chờ duyệt)", message)
        self.assertEqual((draft.state, len(self.leaves_of_a())), ("pending", 1))

    def test_over_balance_is_explained_in_numbers(self):
        draft = self.prepare(days=8)  # sáu ngày làm việc, chỉ có năm ngày phép
        message = self.refused("LEAVE_VALIDATION_FAILED", self.service().submit, draft.id)
        self.assertIn("cần 6 ngày, anh/chị còn 5 ngày", message)
        self.assertFalse(self.leaves_of_a())

    def test_mandatory_day_is_explained(self):
        self.env["hr.leave.mandatory.day"].create({
            "name": "Kiểm kê", "start_date": self.monday, "end_date": self.monday,
            "company_id": self.env.company.id})
        message = self.refused("LEAVE_VALIDATION_FAILED", self.service().submit, self.prepare(self.lt_alloc).id)
        self.assertIn("yêu cầu đi làm", message)

    def test_archived_type_is_refused(self):
        draft = self.prepare()
        self.lt_alloc.active = False
        self.assertIn("Loại nghỉ phép", self.refused("LEAVE_VALIDATION_FAILED", self.service().submit, draft.id))

    def test_log_keeps_ids_and_dates_only(self):
        before = self.logs()
        draft = self.prepare(reason="Đi khám bệnh")
        result = self.service().submit(draft.id)
        entry = self.logs() - before
        self.assertEqual((entry.operation, entry.success, entry.user_id, entry.conversation_id),
                         ("submit_leave_request", True, self.u_a, self.conversation))
        self.assertEqual(entry.arguments, {
            "draft_id": draft.id, "leave_id": result["leave_id"], "date_from": str(self.monday),
            "date_to": str(self.monday + timedelta(days=1))})


@tagged("post_install", "-at_install", "hta_confirm")
class TestLeaveConfirmHttp(ConfirmCase, HttpCase):

    def call(self, route, login="nv_a", **params):
        self.authenticate(login, login)
        response = self.url_open(
            route, data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": params}),
            headers={"Content-Type": "application/json"})
        body = response.json()
        self.assertNotIn("error", body, body.get("error"))
        return body["result"]

    def test_confirm_twice_makes_one_leave(self):
        draft = self.prepare()
        first = self.call(CONFIRM, draft_id=draft.id)
        self.assertEqual(first["status"], "ok")
        self.assertEqual(set(first["data"]), {"leave_id", "leave_name", "url", "state"})
        second = self.call(CONFIRM, draft_id=draft.id)
        self.assertEqual(second["error"]["code"], "DRAFT_ALREADY_PROCESSED")
        self.assertIn(f"[Mở đơn]({first['data']['url']})", second["error"]["message"])
        self.assertEqual(self.leaves_of_a().ids, [first["data"]["leave_id"]])
        # Tải lại trang vẫn thấy đơn đã gửi, và chỉ một lần.
        history = self.call(HISTORY, conversation_id=self.conversation.id)["data"]["messages"]
        self.assertEqual([(m["role"], m["body"]) for m in history], [
            ("assistant", f"Đã gửi đơn nghỉ, đơn đang chờ duyệt. [Mở đơn]({first['data']['url']})")])

    def test_reload_brings_back_the_same_card(self):
        """HTA-83: thẻ hiện lại trùng thẻ ban đầu với mọi kiểu loại phép, và bấm được."""
        hourly = self.env["hr.leave.type"].create({
            "name": "HTA theo giờ", "requires_allocation": False, "request_unit": "hour"})
        for index, leave_type in enumerate((hourly, self.lt_free, self.lt_alloc)):
            with self.subTest(leave_type.name):
                card = self.prepare_card(leave_type, start=self.monday + timedelta(weeks=index), reason="Việc nhà")
                self.assertEqual(self.reloaded_card(), card)
        self.assertEqual(self.call(CONFIRM, draft_id=self.reloaded_card()["draft_id"])["status"], "ok")
        self.assertEqual(len(self.leaves_of_a()), 1)

    def test_reload_keeps_the_warnings(self):
        warnings = [{"code": "TEAM_OVERLAP", "text": "Có 1 đồng nghiệp cùng phòng nghỉ."}]
        self.prepare().warnings = warnings
        self.assertEqual(self.reloaded_card()["warnings"], warnings)

    def test_reload_shows_no_card_once_closed_or_expired(self):
        self.assertIsNone(self.reloaded_card())
        self.call(CONFIRM, draft_id=self.prepare().id)
        self.assertIsNone(self.reloaded_card())
        self.call(CANCEL, draft_id=self.prepare(start=self.monday + timedelta(weeks=1)).id)
        self.assertIsNone(self.reloaded_card())
        draft = self.prepare(start=self.monday + timedelta(weeks=2))
        draft.expires_at = fields.Datetime.now() - timedelta(seconds=1)
        self.assertIsNone(self.reloaded_card())
        self.assertEqual(draft.state, "pending")  # mở lịch sử chỉ đọc, không đổi bản nháp

    def test_reload_never_shows_someone_elses_card(self):
        """Người dùng sửa được bản nháp của mình qua RPC: gắn vào phiên của người khác cũng không hiện ở đó."""
        draft = self.prepare(self.lt_free)
        foreign = self.env["hr.timeoff.assistant.conversation"].create({"user_id": self.u_b.id})
        draft.with_user(self.u_a).write({"conversation_id": foreign.id})
        self.assertIsNone(self.reloaded_card("nv_b", foreign))
        self.assertIsNone(self.reloaded_card())

    def reloaded_card(self, login="nv_a", conversation=None):
        history = self.call(HISTORY, login, conversation_id=(conversation or self.conversation).id)
        return history["data"]["pending_action"]

    def test_expired_state_is_saved(self):
        draft = self.prepare()
        draft.expires_at = fields.Datetime.now() - timedelta(minutes=1)
        result = self.call(CONFIRM, draft_id=draft.id)
        self.assertEqual(result["error"]["code"], "DRAFT_EXPIRED")
        self.assertEqual(draft.state, "expired")
        self.assertFalse(self.leaves_of_a())

    def test_cancel(self):
        draft = self.prepare()
        result = self.call(CANCEL, draft_id=draft.id)
        self.assertEqual(result, {"status": "ok", "data": {"draft_id": draft.id, "state": "cancelled"}})
        self.assertEqual(self.call(CONFIRM, draft_id=draft.id)["error"]["code"], "DRAFT_ALREADY_PROCESSED")
        self.assertFalse(self.leaves_of_a())
        # Ghi vào hội thoại để câu sau hiểu "đơn vừa hủy" (HTA-72); bấm hai lần chỉ ghi một câu.
        self.call(CANCEL, draft_id=draft.id)
        notices = draft.conversation_id.message_ids.filtered(lambda m: m.content == CANCELLED)
        self.assertEqual(len(notices), 1)

    def test_bad_or_foreign_id_is_forbidden(self):
        draft = self.prepare()
        for login, draft_id in (("nv_b", draft.id), ("nv_a", None), ("nv_a", "x"), ("nv_a", -1), ("nv_a", 10**9)):
            for route in (CONFIRM, CANCEL):
                with self.subTest(login=login, draft_id=draft_id, route=route):
                    self.assertEqual(self.call(route, login, draft_id=draft_id)["error"]["code"], "FORBIDDEN")
        self.assertEqual(draft.state, "pending")
