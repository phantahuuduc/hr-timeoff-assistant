"""Kiểm thử HTA-23 trong Odoo thật: lập bản nháp đơn nghỉ (T-FUNC-03; REQ-FUNC-04, BR-02, BR-06).

Chạy bằng quyền nhân viên thường qua ``bootstrap.tool_context``. Phần xác nhận và hủy bản nháp (HTA-24) ở
``test_leave_confirm.py``. Luật thuần của công cụ ở ``services/tests/test_prepare_request.py``.
"""
from datetime import date, datetime, timedelta

from odoo import fields
from odoo.tests import new_test_user, tagged

from ..services.adapters.odoo_conversation import OdooConversationStore
from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

MONDAY = date(2027, 3, 1)
VN_TZ = "Asia/Ho_Chi_Minh"


@tagged("post_install", "-at_install", "hta_draft")
class TestPrepareDraft(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.annual = cls.env["hr.leave.type"].create({
            "name": "HTA phép năm", "requires_allocation": True,
            "allocation_validation_type": "no_validation", "request_unit": "day"})
        cls.env["hr.leave.allocation"].create({
            "name": "HTA cấp cho A", "employee_id": cls.employee_a.id, "holiday_status_id": cls.annual.id,
            "number_of_days": 5, "date_from": date(date.today().year, 1, 1)})
        calendar = cls.env.company.resource_calendar_id.copy({"name": "HTA lịch VN", "tz": VN_TZ})
        (cls.employee_a | cls.employee_b).resource_calendar_id = calendar
        (cls.employee_a | cls.employee_b).tz = VN_TZ
        cls.conversation = cls.Conversation.create({"user_id": cls.user_a.id})

    def prepare(self, user=None, date_from=MONDAY, date_to=MONDAY + timedelta(days=1), **arguments):
        user = user or self.user_a
        context = tool_context(self.env(user=user), self.conversation.id if user == self.user_a else None)
        return registry.dispatch(context, "prepare_leave_request", {
            "leave_type_name": self.annual.name, "date_from": str(date_from), "date_to": str(date_to), **arguments,
        }, from_model=False)

    def leaves(self):
        return self.env["hr.leave"].search_count([])

    def test_draft_belongs_to_the_asker_and_makes_no_leave(self):
        before = self.leaves()
        draft = self.Draft.browse(self.prepare(reason="Việc gia đình")["draft_id"])
        self.assertEqual(self.leaves(), before)
        self.assertEqual((draft.user_id, draft.employee_id, draft.conversation_id),
                         (self.user_a, self.employee_a, self.conversation))
        self.assertEqual((draft.holiday_status_id, draft.number_of_days, draft.reason, draft.state),
                         (self.annual, 2.0, "Việc gia đình", "pending"))
        self.assertFalse(draft.leave_id)
        self.assertAlmostEqual(draft.expires_at, fields.Datetime.now() + timedelta(minutes=15),
                               delta=timedelta(minutes=1))

    def test_times_match_the_leave_odoo_would_create(self):
        draft = self.Draft.browse(self.prepare()["draft_id"])
        leave = self.env["hr.leave"].with_user(self.user_a).create({
            "employee_id": self.employee_a.id, "holiday_status_id": self.annual.id,
            "request_date_from": MONDAY, "request_date_to": MONDAY + timedelta(days=1)})
        self.assertEqual((draft.date_from, draft.date_to, draft.number_of_days),
                         (leave.date_from, leave.date_to, leave.number_of_days))
        self.assertLess(draft.date_from, datetime(2027, 3, 1, 5))  # sáng ở Việt Nam, không phải sáng UTC

    def test_card_balance_comes_from_odoo(self):
        summary = self.prepare()["pending_action"]["summary"]
        self.assertEqual((summary["balance_before"], summary["balance_after"]), (5.0, 3.0))

    def test_last_draft_is_kept_for_redoing_the_request(self):  # HTA-72: "tạo lại đơn vừa hủy"
        self.assertIsNone(tool_context(self.env(user=self.user_a), self.conversation.id).drafts.last())
        first = self.Draft.browse(self.prepare(reason="Về quê")["draft_id"])
        self.Draft.browse(first.id).write({"state": "cancelled"})
        for conversation_id in (self.conversation.id, None, self.Conversation.create({"user_id": self.user_a.id}).id):
            with self.subTest(conversation_id):  # mở phiên mới vẫn nhớ
                last = tool_context(self.env(user=self.user_a), conversation_id).drafts.last()
                self.assertEqual((last.id, last.leave_type, last.reason, last.date_from, last.date_to),
                                 (first.id, self.annual.name, "Về quê", MONDAY, MONDAY + timedelta(days=1)))
        new_chat = self.Conversation.create({"user_id": self.user_a.id})
        elsewhere = tool_context(self.env(user=self.user_a), new_chat.id).drafts
        self.assertIsNone(elsewhere.last(here_only=True))
        self.assertIsNone(tool_context(self.env(user=self.user_b)).drafts.last())  # không lấy của người khác
        self.env.cr.execute("UPDATE hr_timeoff_assistant_draft SET create_date = create_date - interval '2 days'")
        self.env.invalidate_all()
        self.assertIsNone(tool_context(self.env(user=self.user_a)).drafts.last())
        self.assertIsNotNone(tool_context(self.env(user=self.user_a), self.conversation.id).drafts.last())

    def test_weekend_only_makes_no_draft(self):
        before = self.Draft.search_count([])
        with self.assertRaises(ToolError) as caught:
            self.prepare(date_from=MONDAY + timedelta(days=5), date_to=MONDAY + timedelta(days=6))
        self.assertEqual(caught.exception.code, "NO_WORKING_DAY")
        self.assertEqual(self.Draft.search_count([]), before)

    def test_type_not_granted_to_the_asker_is_refused(self):
        with self.assertRaises(ToolError) as caught:  # B chưa được cấp loại phép này
            self.prepare(user=self.user_b)
        self.assertEqual(caught.exception.code, "NO_ALLOCATION")

    def test_user_without_employee_is_refused(self):
        stranger = new_test_user(self.env, login="hta_no_employee", groups="base.group_user")
        with self.assertRaises(ToolError) as caught:
            self.prepare(user=stranger)
        self.assertEqual(caught.exception.code, "NO_EMPLOYEE")

    def test_reply_is_linked_to_its_draft(self):
        result = self.prepare()
        reply = {"answer": result["answer"], "intent": "data_action", "confidence": 1.0, "classify_ms": 1,
                 "tool_calls": [], "token_in": 0, "token_out": 0}
        store = OdooConversationStore(self.env(user=self.user_a))
        with_card = store.add_reply(self.conversation.id, {**reply, "pending_action": result["pending_action"]})
        without = store.add_reply(self.conversation.id, {**reply, "pending_action": None})
        self.assertEqual(self.Message.browse(with_card).draft_id.id, result["draft_id"])
        self.assertFalse(self.Message.browse(without).draft_id)
