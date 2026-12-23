"""HTA-05: ACL và record rule (T-SEC-02 — người dùng A không đọc được dữ liệu của B)."""
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import AssistantCase

MODELS = [
    "hr.timeoff.assistant.conversation",
    "hr.timeoff.assistant.message",
    "hr.timeoff.assistant.draft",
    "hr.timeoff.assistant.log",
]


@tagged("post_install", "-at_install", "security", "hta_security")
class TestAssistantSecurity(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.conv_a = cls._new_conversation(cls.user_a, "Câu hỏi riêng của A")
        cls.msg_a = cls.conv_a.message_ids
        cls.draft_a = cls._new_draft(cls.user_a, cls.employee_a, cls.conv_a)
        cls.conv_b = cls._new_conversation(cls.user_b, "Câu hỏi riêng của B")
        cls.log = cls.Log.create({"user_id": cls.user_a.id, "kind": "llm", "operation": "classify"})

    def test_every_model_has_acl(self):
        for model in MODELS:
            count = self.env["ir.model.access"].search_count([("model_id.model", "=", model)])
            self.assertGreater(count, 0, f"{model} chưa có dòng ACL")

    # ---------- T-SEC-02 ----------

    def test_user_b_cannot_see_conversations_of_a(self):
        Conversation = self.Conversation.with_user(self.user_b)
        self.assertEqual(Conversation.search([]), self.conv_b)
        self.assertFalse(Conversation.search([("id", "=", self.conv_a.id)]))
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.conv_a.with_user(self.user_b).read(["name"])

    def test_user_b_cannot_see_messages_of_a(self):
        Message = self.Message.with_user(self.user_b)
        self.assertNotIn(self.msg_a, Message.search([]))
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.msg_a.with_user(self.user_b).read(["content"])

    def test_user_b_cannot_read_or_change_draft_of_a(self):
        Draft = self.Draft.with_user(self.user_b)
        self.assertFalse(Draft.search([]))
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.draft_a.with_user(self.user_b).read(["state"])
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.draft_a.with_user(self.user_b).write({"state": "cancelled"})

    def test_user_b_cannot_post_into_conversation_of_a(self):
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.Message.with_user(self.user_b).create({
                "conversation_id": self.conv_a.id, "role": "user", "content": "chen vao"})

    def test_owner_creates_with_own_rights(self):
        """Luồng thật: controller tạo phiên, tin nhắn, bản nháp bằng quyền người dùng (không sudo)."""
        conversation = self.Conversation.with_user(self.user_b).create({})
        self.assertEqual(conversation.user_id, self.user_b, "Phiên phải thuộc về người tạo")
        self.Message.with_user(self.user_b).create({
            "conversation_id": conversation.id, "role": "user", "content": "Mai tôi nghỉ"})
        draft = self.Draft.with_user(self.user_b).create({
            "employee_id": self.employee_b.id, "conversation_id": conversation.id,
            "holiday_status_id": self.leave_type.id,
            "date_from": "2027-03-03 01:00:00", "date_to": "2027-03-03 10:00:00"})
        self.assertEqual(draft.user_id, self.user_b)
        self.assertEqual(conversation.message_count, 1)

    def test_owner_reads_and_updates_own_data(self):
        self.assertEqual(self.conv_a.with_user(self.user_a).read(["name"])[0]["name"],
                         "Câu hỏi riêng của A")
        self.draft_a.with_user(self.user_a).write({"state": "cancelled"})
        self.assertEqual(self.draft_a.state, "cancelled")

    def test_employee_cannot_delete(self):
        """Nhân viên không có quyền unlink: xóa dữ liệu hội thoại không phải thao tác của người dùng."""
        for record in (self.conv_a, self.msg_a, self.draft_a):
            with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
                record.with_user(self.user_a).unlink()

    # ---------- Nhật ký ----------

    def test_employee_cannot_read_log(self):
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            self.Log.with_user(self.user_a).search([])

    def test_hr_officer_reads_log_but_cannot_write(self):
        self.assertIn(self.log, self.Log.with_user(self.user_hr).search([]))
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            self.log.with_user(self.user_hr).write({"success": False})

    # ---------- Quản trị ----------

    def test_admin_reads_all_but_cannot_edit_others(self):
        admin = self.env.ref("base.user_admin")
        self.assertIn(self.conv_a, self.Conversation.with_user(admin).search([]))
        self.assertIn(self.draft_a, self.Draft.with_user(admin).search([]))
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            self.draft_a.with_user(admin).write({"state": "expired"})
