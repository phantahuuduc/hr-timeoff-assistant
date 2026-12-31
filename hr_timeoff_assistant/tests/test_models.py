"""HTA-04: model hội thoại, tin nhắn, bản nháp, nhật ký."""
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tools import mute_logger
from psycopg2 import IntegrityError

from .common import AssistantCase

TABLES = {
    "hr.timeoff.assistant.conversation": "hr_timeoff_assistant_conversation",
    "hr.timeoff.assistant.message": "hr_timeoff_assistant_message",
    "hr.timeoff.assistant.draft": "hr_timeoff_assistant_draft",
    "hr.timeoff.assistant.log": "hr_timeoff_assistant_log",
}


@tagged("post_install", "-at_install", "hta_models")
class TestAssistantModels(AssistantCase):

    # ---------- Bảng và ràng buộc trong PostgreSQL ----------

    def test_tables_created(self):
        for model, table in TABLES.items():
            self.assertEqual(self.env[model]._table, table)
            self.env.cr.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = %s", (table,))
            self.assertTrue(self.env.cr.fetchone(), f"Chưa có bảng {table}")

    def test_unique_leave_constraint_in_pg_constraint(self):
        self.env.cr.execute("""
            SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint
             WHERE conrelid = 'hr_timeoff_assistant_draft'::regclass AND contype = 'u'
        """)
        rows = self.env.cr.fetchall()
        self.assertTrue(
            any("UNIQUE (leave_id)" in definition for _name, definition in rows),
            f"Không thấy UNIQUE(leave_id) trong pg_constraint: {rows}")

    def test_uses_models_constraint_not_sql_constraints(self):
        draft_class = type(self.Draft)
        self.assertFalse(getattr(draft_class, "_sql_constraints", None),
                         "Odoo 19 bỏ qua _sql_constraints, phải dùng models.Constraint")

    def test_unique_leave_blocks_second_draft(self):
        leave = self._new_leave(self.employee_a)
        first = self._new_draft(self.user_a, self.employee_a)
        second = self._new_draft(self.user_a, self.employee_a)
        first.leave_id = leave
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            second.leave_id = leave
            second.flush_recordset()

    # ---------- Phiên hội thoại ----------

    def test_conversation_defaults_and_computed_fields(self):
        conversation = self._new_conversation(self.user_a)
        self.assertEqual(conversation.user_id, self.user_a)
        self.assertEqual(conversation.employee_id, self.employee_a)
        self.assertEqual(conversation.state, "open")
        self.assertEqual(conversation.message_count, 1)
        self.assertEqual(conversation.name, "Tôi còn bao nhiêu ngày phép năm?")

    def test_conversation_title_is_first_user_message_truncated(self):
        long_text = "Cho tôi hỏi " + "rất " * 30 + "dài"
        conversation = self._new_conversation(self.user_a, long_text)
        self.Message.create({
            "conversation_id": conversation.id, "role": "user", "content": "Câu thứ hai"})
        self.assertLessEqual(len(conversation.name), 61)
        self.assertTrue(conversation.name.startswith("Cho tôi hỏi rất"))
        self.assertTrue(conversation.name.endswith("…"))

    def test_conversation_without_message_has_default_title(self):
        conversation = self.Conversation.with_user(self.user_a).sudo().create({})
        self.assertEqual(conversation.name, "Phiên hội thoại mới")
        self.assertEqual(conversation.message_count, 0)

    def test_new_message_refreshes_last_activity(self):
        conversation = self._new_conversation(self.user_a)
        old = fields.Datetime.now() - timedelta(days=2)
        conversation.last_activity = old
        self.Message.create({
            "conversation_id": conversation.id, "role": "assistant",
            "content": "Bạn còn 12 ngày phép năm.", "intent": "data_action",
            "confidence": 0.93, "tool_calls": [{"name": "get_leave_balance"}]})
        self.assertGreater(conversation.last_activity, old)
        self.assertEqual(conversation.message_count, 2)

    def test_message_intent_labels_match_srs(self):
        labels = [key for key, _label in self.Message._fields["intent"].selection]
        self.assertEqual(labels, ["policy_query", "data_action", "out_of_scope"])

    # ---------- Bản nháp ----------

    def test_draft_defaults(self):
        before = fields.Datetime.now()
        draft = self._new_draft(self.user_a, self.employee_a)
        self.assertEqual(draft.state, "pending")
        self.assertEqual(draft.user_id, self.user_a)
        self.assertFalse(draft.warnings, "Bản nháp mới chưa có cảnh báo")
        lifetime = draft.expires_at - before
        self.assertTrue(timedelta(minutes=14) < lifetime <= timedelta(minutes=15, seconds=5),
                        f"Bản nháp phải hết hạn sau 15 phút, đang là {lifetime}")

    # ---------- Xóa dây chuyền ----------

    def test_delete_conversation_cascades_but_keeps_log(self):
        conversation = self._new_conversation(self.user_a)
        draft = self._new_draft(self.user_a, self.employee_a, conversation)
        message = conversation.message_ids
        log = self.Log.create({
            "user_id": self.user_a.id, "conversation_id": conversation.id,
            "kind": "tool", "operation": "get_leave_balance",
            "arguments": {"leave_type_name": "Phép năm"}, "duration_ms": 120})
        conversation.unlink()
        self.assertFalse(message.exists(), "Xóa phiên phải xóa tin nhắn")
        self.assertFalse(draft.exists(), "Xóa phiên phải xóa bản nháp")
        self.assertTrue(log.exists(), "Nhật ký phải được giữ lại")
        self.assertFalse(log.conversation_id)

    def test_message_keeps_when_draft_deleted(self):
        conversation = self._new_conversation(self.user_a)
        draft = self._new_draft(self.user_a, self.employee_a, conversation)
        message = conversation.message_ids
        message.draft_id = draft
        draft.unlink()
        self.assertTrue(message.exists())
        self.assertFalse(message.draft_id)

    # ---------- Nhật ký ----------

    def test_log_accepts_all_kinds(self):
        kinds = [key for key, _label in self.Log._fields["kind"].selection]
        # admin_read thêm ở HTA-52 (SDS 8.2.1).
        self.assertEqual(kinds, ["tool", "llm", "embed", "rate_limited", "provider_error", "admin_read"])
        for kind in kinds:
            log = self.Log.create({"user_id": self.user_a.id, "kind": kind, "operation": "x"})
            self.assertTrue(log.success)
            self.assertEqual((log.operation, log.display_name), ("x", "Việc khác"))
