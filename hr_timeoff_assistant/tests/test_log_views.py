"""Kiểm thử HTA-53 — màn hình nhật ký của trợ lý (T-OBS-01, REQ-OBS-01, REQ-SEC-03)."""
from datetime import timedelta

from lxml import etree
from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger
from odoo.tools.safe_eval import safe_eval

from .common import AssistantCase

MENU = "hr_timeoff_assistant.menu_assistant_log"
QUESTION = "Tôi bị BIMAT, nghỉ được mấy ngày?"


@tagged("post_install", "-at_install", "hta_log_views")
class TestLogScreen(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(cls.env, login="hta_admin", groups="base.group_system")
        cls.manager = new_test_user(cls.env, login="hta_manager",
                                    groups="base.group_user,hr_holidays.group_hr_holidays_responsible")
        cls.conversation = cls._new_conversation(cls.user_a, QUESTION)
        cls.balance = cls._log(cls.user_a, "tool", "get_leave_balance", conversation_id=cls.conversation.id)
        cls.failed = cls._log(cls.user_b, "tool", "check_leave_conflict", days_ago=3,
                              success=False, error_code="TOOL_FAILED")
        cls.model_call = cls._log(cls.user_a, "llm", "generate", days_ago=30)
        cls.admin_read = cls._log(cls.admin, "admin_read", "hr.timeoff.assistant.message", days_ago=30)
        cls.rows = cls.balance | cls.failed | cls.model_call | cls.admin_read

    @classmethod
    def _log(cls, user, kind, operation, days_ago=0, **values):
        row = cls.Log.create({"user_id": user.id, "kind": kind, "operation": operation, **values})
        if days_ago:
            cls.env.flush_all()
            cls.env.cr.execute("UPDATE hr_timeoff_assistant_log SET create_date = %s WHERE id = %s",
                               [fields.Datetime.now() - timedelta(days=days_ago), row.id])
            row.invalidate_recordset()
        return row

    def as_user(self, user):
        return self.Log.with_user(user)

    def views(self, user):
        action = self.env.ref("hr_timeoff_assistant.action_assistant_log")
        wanted = [(False, "list"), (False, "form"), (action.search_view_id.id, "search")]
        return {kind: etree.fromstring(view["arch"])
                for kind, view in self.as_user(user).get_views(wanted)["views"].items()}

    def filters(self):
        return {node.get("name"): node for node in self.views(self.user_hr)["search"].iter("filter")}

    def test_hr_and_admin_open_the_screen(self):
        for user in (self.user_hr, self.admin):
            with self.subTest(user.login):
                views = self.views(user)
                self.assertEqual(views["list"].tag, "list")  # Odoo 19 không còn <tree>
                columns = {node.get("name") for node in views["list"].iter("field")}
                self.assertLessEqual({"create_date", "user_id", "activity", "details", "outcome", "reason", "operation",
                                      "error_code", "duration_ms", "conversation_label"}, columns)
                for kind in ("list", "form"):
                    for right in ("create", "edit", "delete", "duplicate"):
                        self.assertEqual(views[kind].get(right), "false", f"{kind} {right}")
                shown = self.as_user(user).web_search_read(
                    [("id", "in", self.rows.ids)], {name: {} for name in columns})
                self.assertEqual(shown["length"], 4)

    def test_default_filters_are_not_mistaken_for_fields(self):
        """``search_default_x`` mà ``x`` vừa là trường vừa là bộ lọc thì trình duyệt điền 1 vào ô tìm theo trường;
        trường chọn sẵn giá trị thì màn hình báo lỗi. Máy chủ không thấy lỗi này nên quét mọi màn hình của module."""
        views = self.env["ir.ui.view"].search([("type", "=", "search"), ("model", "=like", "hr.timeoff.assistant.%")])
        self.assertTrue(views)
        for view in views:
            with self.subTest(view.name):
                arch = etree.fromstring(view.arch_db)
                names = {kind: {node.get("name") for node in arch.iter(kind)} for kind in ("field", "filter")}
                self.assertFalse(names["field"] & names["filter"])
        default = {name.removeprefix("search_default_") for name in
                   safe_eval(self.env.ref("hr_timeoff_assistant.action_assistant_log").context)}
        self.assertLessEqual(default, set(self.filters()))

    def test_technical_details_are_for_the_administrator(self):
        for user, shown in ((self.user_hr, False), (self.admin, True)):
            with self.subTest(user.login):
                form = {node.get("name") for node in self.views(user)["form"].iter("field")}
                self.assertEqual({"operation", "arguments", "token_in"} <= form, shown)
                self.assertLessEqual({"activity", "outcome", "reason", "details"}, form)

    def test_menu_is_only_for_hr_and_admin(self):
        menu = self.env.ref(MENU)
        for user, visible in ((self.user_hr, True), (self.admin, True), (self.user_a, False), (self.manager, False)):
            with self.subTest(user.login):
                self.assertEqual(menu.id in self.env["ir.ui.menu"].with_user(user)._visible_menu_ids(), visible)

    def test_filters_return_the_right_rows(self):
        expected = {
            "for_employees": self.balance | self.failed,
            "admin_read": self.admin_read,
            "done": self.balance | self.model_call | self.admin_read,
            "not_done": self.Log,
            "trouble": self.failed,
            "today": self.balance,
            "last_7_days": self.balance | self.failed,
        }
        filters = self.filters()
        self.assertEqual({name for name, node in filters.items() if node.get("domain")}, set(expected))
        for name, rows in expected.items():
            with self.subTest(name):
                domain = safe_eval(filters[name].get("domain")) + [("id", "in", self.rows.ids)]
                self.assertEqual(self.as_user(self.user_hr).search(domain), rows.sorted())
        self.assertEqual(filters["period"].get("date"), "create_date")

    def test_search_by_user_and_by_tool(self):
        fields_searched = {node.get("name") for node in self.views(self.user_hr)["search"].iter("field")}
        self.assertLessEqual({"user_id", "activity", "outcome"}, fields_searched)
        mine = [("id", "in", self.rows.ids)]
        log = self.as_user(self.user_hr)
        self.assertEqual(log.search(mine + [("user_id", "ilike", "hta_user_b")]), self.failed)
        self.assertEqual(log.search(mine + [("activity", "=", "get_leave_balance")]), self.balance)

    def test_hr_reads_plain_words(self):
        """Cột nhân sự nhìn thấy khi mở màn hình không có tên hàm hay mã lỗi; hai thứ đó nằm ở cột ẩn."""
        asked = self._log(self.user_a, "tool", "prepare_leave_request", success=False, error_code="DATES_UNCLEAR")
        sent = self._log(self.user_a, "tool", "submit_leave_request", arguments={
            "draft_id": 3, "date_from": "2027-01-04", "date_to": "2027-01-07", "leave_id": 12})
        shown = [node.get("name") for node in self.views(self.user_hr)["list"].iter("field")
                 if node.get("optional") != "hide"]
        self.assertEqual(shown, ["create_date", "user_id", "activity", "details", "outcome", "reason"])
        self.assertEqual(
            [(row.display_name, row.outcome, row.reason, row.details)
             for row in (asked | sent).with_user(self.user_hr)],
            [("Soạn đơn nghỉ để nhân viên xem lại", "asked", "Người dùng chưa nói rõ nghỉ ngày nào.", ""),
             ("Gửi đơn nghỉ", "done", "", "Từ 04/01/2027 đến 07/01/2027, đơn số 12")])
        read = self._log(self.admin, "admin_read", "hr.timeoff.assistant.message",
                         arguments={"owner_id": self.user_a.id, "record_ids": [1, 2]}).with_user(self.user_hr)
        self.assertEqual((read.display_name, read.details),
                         ("Quản trị đọc tin nhắn của người khác", f"Của {self.user_a.name}, 2 mục"))

    def test_every_group_by_runs(self):
        for name, node in self.filters().items():
            if not node.get("context"):
                continue
            with self.subTest(name):
                key = safe_eval(node.get("context"))["group_by"]
                groups = self.as_user(self.user_hr).formatted_read_group(
                    [("id", "in", self.rows.ids)], [key], ["__count"])
                self.assertEqual(sum(group["__count"] for group in groups), 4)

    def test_nobody_can_change_the_log(self):
        for user in (self.user_hr, self.admin):
            row = self.balance.with_user(user)
            for label, change in (("write", lambda: row.write({"success": False})), ("unlink", row.unlink),
                                  ("create", lambda: row.create({"user_id": user.id, "kind": "tool",
                                                                 "operation": "x"}))):
                with self.subTest(f"{user.login} {label}"), \
                        mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
                    change()


@tagged("post_install", "-at_install", "hta_log_views")
class TestConversationTitleStaysPrivate(AssistantCase):
    """Tiêu đề phiên là chữ người dùng gõ. Odoo đọc tên của trường liên kết bằng quyền hệ thống, nên không
    được để nó hiện ở nhật ký hay đơn nghỉ."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(cls.env, login="hta_admin", groups="base.group_system,"
                                  "hr_holidays.group_hr_holidays_manager")
        for user in (cls.user_hr, cls.admin):
            user.group_ids += cls.env.ref("base.group_allow_export")
        cls.conversation = cls._new_conversation(cls.user_a, QUESTION)
        cls.row = cls.Log.create({"user_id": cls.user_a.id, "kind": "tool", "operation": "get_leave_balance",
                                  "conversation_id": cls.conversation.id})
        cls.leave = cls.env["hr.leave"].create({
            "employee_id": cls.employee_a.id, "holiday_status_id": cls.leave_type.id,
            "request_date_from": "2027-03-01", "request_date_to": "2027-03-01"})
        cls.leave.sudo().assistant_conversation_id = cls.conversation

    def setUp(self):
        super().setUp()
        self.env.flush_all()
        self.env.invalidate_all()  # bộ nhớ đệm của quyền hệ thống không được che lỗi

    def test_log_and_leave_show_only_the_number(self):
        shown = f"Phiên #{self.conversation.id}"
        own = [("id", "=", self.row.id)]
        for user in (self.user_hr, self.admin):
            log = self.Log.with_user(user)
            leave = self.env["hr.leave"].with_user(user).browse(self.leave.id)
            seen = {
                "read": log.browse(self.row.id).read(["conversation_id"]),
                "màn hình": log.web_search_read(own, {"conversation_id": {"fields": {"display_name": {}}}}),
                "nhóm": log.formatted_read_group(own, ["conversation_id"], ["__count"]),
                "cột phiên": log.browse(self.row.id).read(["conversation_label"]),
                "xuất tệp": log.browse(self.row.id).export_data(["conversation_label"]),
                "đơn nghỉ": leave.read(["assistant_conversation_id"]),
            }
            for where, value in seen.items():
                with self.subTest(f"{user.login} {where}"):
                    self.assertIn(shown, str(value))
                    self.assertNotIn("BIMAT", str(value))

    def test_every_column_can_be_exported_by_hr(self):
        """Nút Xuất dữ liệu lấy đúng các cột đang hiện. Cột nào HR không có quyền đọc sẽ làm hỏng cả tệp."""
        arch = self.env.ref("hr_timeoff_assistant.view_assistant_log_list").arch
        columns = [node.get("name") for node in etree.fromstring(arch).iter("field")]
        rows = self.Log.with_user(self.user_hr).browse(self.row.id).export_data(columns)["datas"]
        self.assertEqual(len(rows[0]), len(columns))

    def test_title_cannot_be_guessed_by_searching(self):
        log = self.Log.with_user(self.user_hr)
        for field in ("conversation_id", "conversation_id.name", "conversation_id.message_ids.content"):
            with self.subTest(field):
                self.assertEqual(log.search_count([("id", "=", self.row.id), (field, "ilike", "BIMAT")]), 0)

    def test_owner_still_sees_the_title(self):
        self.assertEqual(self.conversation.with_user(self.user_a).display_name, QUESTION)
