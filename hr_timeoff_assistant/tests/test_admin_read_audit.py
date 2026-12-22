"""HTA-52: quản trị đọc dữ liệu hội thoại của người khác thì ghi nhật ký (T-SEC-09, REQ-SEC-03, SDS 8.2.1)."""
from odoo.tests import new_test_user, tagged

from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_audit")
class TestAdminReadAudit(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(
            cls.env, login="hta_audit_admin", groups="base.group_user,base.group_system")
        cls.conv_a = cls._new_conversation(cls.user_a, "Tôi còn bao nhiêu ngày phép năm?")
        cls.conv_b = cls._new_conversation(cls.user_b, "Quy chế nghỉ ốm thế nào?")
        cls.conv_admin = cls._new_conversation(cls.admin, "Câu của chính quản trị viên")
        cls.draft_a = cls._new_draft(cls.user_a, cls.employee_a, cls.conv_a)

    def _audit_rows(self):
        return self.Log.search([("kind", "=", "admin_read")])

    def _as(self, user, model):
        return self.env[model].with_user(user)

    # --- quản trị đọc của người khác: có nhật ký -------------------------------

    def test_read_conversation_of_other_user(self):
        self._as(self.admin, self.Conversation._name).browse(self.conv_a.id).read(["name"])
        row = self._audit_rows()
        self.assertEqual(len(row), 1)
        self.assertEqual(row.user_id, self.admin)
        self.assertEqual(row.conversation_id, self.conv_a)
        self.assertEqual(row.operation, "hr.timeoff.assistant.conversation")
        self.assertEqual(row.arguments, {"owner_id": self.user_a.id, "record_ids": [self.conv_a.id]})
        self.assertTrue(row.create_date)

    def test_log_holds_no_message_content(self):
        self._as(self.admin, self.Message._name).browse(self.conv_a.message_ids.ids).read(["content"])
        row = self._audit_rows()
        self.assertEqual(row.conversation_id, self.conv_a)
        # BR-11: chỉ định danh, không nguyên văn câu hỏi.
        dumped = str(row.read(["operation", "arguments", "error_code"]))
        self.assertNotIn("phép năm", dumped)

    def test_search_read_is_logged(self):
        # Odoo 19: search_read không đi qua read(), nên phải được móc riêng.
        self._as(self.admin, self.Conversation._name).search_read(
            [("id", "in", [self.conv_a.id, self.conv_b.id])], ["name"])
        self.assertEqual(sorted(self._audit_rows().mapped("conversation_id").ids),
                         sorted([self.conv_a.id, self.conv_b.id]))

    def test_web_search_read_is_logged_once_per_conversation(self):
        # Giao diện danh sách: hai phiên của hai người → hai dòng, không nhân đôi.
        self._as(self.admin, self.Conversation._name).web_search_read(
            [("id", "in", [self.conv_a.id, self.conv_b.id])], {"name": {}})
        rows = self._audit_rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(sorted(r.arguments["owner_id"] for r in rows),
                         sorted([self.user_a.id, self.user_b.id]))

    def test_web_read_is_logged(self):
        self._as(self.admin, self.Conversation._name).browse(self.conv_a.id).web_read({"name": {}})
        self.assertEqual(len(self._audit_rows()), 1)

    def test_draft_is_logged(self):
        self._as(self.admin, self.Draft._name).browse(self.draft_a.id).read(["reason"])
        row = self._audit_rows()
        self.assertEqual(row.operation, "hr.timeoff.assistant.draft")
        self.assertEqual(row.arguments["owner_id"], self.user_a.id)

    def test_messages_of_one_conversation_give_one_row(self):
        Message = self.Message
        Message.create({"conversation_id": self.conv_a.id, "role": "assistant", "content": "Còn 5 ngày."})
        self._as(self.admin, Message._name).browse(self.conv_a.message_ids.ids).read(["role"])
        row = self._audit_rows()
        self.assertEqual(len(row), 1)
        self.assertEqual(sorted(row.arguments["record_ids"]), sorted(self.conv_a.message_ids.ids))

    # --- ba trường hợp không được sinh nhật ký ---------------------------------

    def test_admin_reading_own_conversation(self):
        self._as(self.admin, self.Conversation._name).browse(self.conv_admin.id).read(["name"])
        self.assertFalse(self._audit_rows())

    def test_plain_user_reading_own_conversation(self):
        self._as(self.user_a, self.Conversation._name).browse(self.conv_a.id).read(["name"])
        self._as(self.user_a, self.Conversation._name).search_read([], ["name"])
        self.assertFalse(self._audit_rows())

    def test_module_code_running_as_superuser(self):
        # Mã của chính module (tác vụ định kỳ, controller đọc cấu hình…) không phải người đọc.
        self.Conversation.sudo().browse(self.conv_a.id).read(["name"])
        self.assertFalse(self._audit_rows())

    # --- route call_kw mở con trỏ ghi được, không phải chỉ-đọc ------------------

    def test_read_methods_are_not_readonly(self):
        # Nếu cờ này về True, Odoo sẽ chạy trên con trỏ chỉ-đọc, ghi nhật ký thì lỗi
        # ReadOnlySqlTransaction, in traceback và chạy lại cả yêu cầu (SDS 8.2.1).
        for model in (self.Conversation, self.Message, self.Draft):
            cls = type(model)
            for name in ("read", "search_read", "web_read", "web_search_read"):
                with self.subTest(model=model._name, method=name):
                    self.assertIs(getattr(cls, name)._readonly, False)

    def test_other_models_keep_readonly(self):
        # Chỉ ba model có nội dung hội thoại đổi cờ; chính bảng nhật ký vẫn giữ hành vi gốc.
        self.assertIsNot(getattr(type(self.Log).read, "_readonly", True), False)
