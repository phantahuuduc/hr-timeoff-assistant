"""Kiểm thử HTA-18 trong Odoo thật (T-FUNC-09, T-FUNC-13, REQ-FUNC-01).

Phần logic thuần của sổ công cụ và vòng gọi đã test ở ``services/tests``. Ở đây chỉ kiểm những gì
cần Odoo: quyền theo nhóm, bản ghi nhật ký, savepoint, và ``chat/send`` đi trọn vòng qua HTTP.
"""
import json
from unittest.mock import patch

from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers import chat_controller
from ..controllers.chat_controller import ChatController
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_call_log import OdooCallLog
from ..services.application.tool_registry import ToolError, ToolRegistry
from ..services.bootstrap import tool_context
from .common import AssistantCase

NO_PARAMS = {"type": "object", "properties": {}}
MANAGER_GROUP = "hr_holidays.group_hr_holidays_user"


def call(name, **arguments):
    return {"tool_call": {"name": name, "arguments": arguments, "call_id": "c1"}, "token_in": 10, "token_out": 2}


@tagged("post_install", "-at_install", "hta_tools")
class TestToolDispatch(AssistantCase):

    def setUp(self):
        super().setUp()
        self.registry = ToolRegistry()

    def test_tool_runs_as_the_asking_user(self):
        self.registry.tool("whoami", "Người hỏi.", NO_PARAMS)(
            lambda ctx: {"uid": ctx.session.user_id, "su": ctx.leave.env.su, "employee": ctx.leave._employee().id})
        env = self.env(user=self.user_a)
        self.assertEqual(self.registry.dispatch(tool_context(env), "whoami"),
                         {"uid": self.user_a.id, "su": False, "employee": self.employee_a.id})

    def test_group_is_read_from_odoo(self):
        self.registry.tool("approvals", "Đơn chờ duyệt.", NO_PARAMS, group=MANAGER_GROUP)(lambda env: {"ok": True})
        self.assertEqual(self.registry.declarations(tool_context(self.env(user=self.user_a))), [])
        with self.assertRaises(ToolError) as ctx:
            self.registry.dispatch(tool_context(self.env(user=self.user_a)), "approvals")
        self.assertEqual(ctx.exception.code, "TOOL_NOT_ALLOWED")
        self.assertEqual(self.registry.dispatch(tool_context(self.env(user=self.user_hr)), "approvals"), {"ok": True})

    def test_sql_error_in_a_tool_keeps_the_transaction_usable(self):
        @self.registry.tool("broken", "Công cụ hỏng.", NO_PARAMS)
        def broken(ctx):
            ctx.session.env.cr.execute("SELECT khong_ton_tai FROM res_users")

        with self.assertLogs(level="ERROR"), self.assertRaises(ToolError) as ctx:
            self.registry.dispatch(tool_context(self.env(user=self.user_a)), "broken")
        self.assertEqual(ctx.exception.code, "TOOL_FAILED")
        self.assertTrue(self.user_a.exists())  # không có savepoint thì câu này ném InFailedSqlTransaction

    def test_employee_can_be_logged_without_create_right(self):
        # SDS 8.1: không nhóm nào có quyền create trên nhật ký, OdooCallLog phải tự lo.
        conversation = self._new_conversation(self.user_a)
        OdooCallLog(self.env(user=self.user_a), conversation.id).record(
            "tool", "get_leave_balance", arguments={"leave_type_name": "***"}, duration_ms=12)
        row = self.Log.search([("conversation_id", "=", conversation.id)])
        self.assertEqual((row.user_id, row.kind, row.operation, row.success, row.duration_ms),
                         (self.user_a, "tool", "get_leave_balance", True, 12))

    def test_log_failure_keeps_the_transaction_usable(self):
        with self.assertLogs("odoo.addons.hr_timeoff_assistant.services.adapters.odoo_call_log", "WARNING"):
            OdooCallLog(self.env(user=self.user_a)).record("loai_khong_co", "x")
        self.assertTrue(self.user_a.exists())


@tagged("post_install", "-at_install", "hta_tools")
class TestToolsOverHttp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login="hta_tools_a", groups="base.group_user", tz="Asia/Ho_Chi_Minh")

    def setUp(self):
        super().setUp()
        self.registry = ToolRegistry()
        self.registry.tool("get_leave_balance", "Số dư phép.", {
            "type": "object", "properties": {"leave_type_name": {"type": "string"}},
        })(lambda env, leave_type_name=None: {"balances": [{"type": "Phép năm", "remaining": 5}]})
        self.registry.tool("submit_leave_request", "Gửi đơn.", NO_PARAMS, writes_data=True, expose_to_model=False)(
            lambda env: self.fail("mô hình đã tự gửi được đơn"))
        # Không dùng patch.stopall() trong HttpCase (AGENTS.md 9.6).
        for patcher in (patch.object(chat_controller, "registry", self.registry),
                        patch.object(ChatController, "_llm_client", lambda controller, env: self.llm)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def send(self, message, *replies):
        self.llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=replies)
        self.authenticate("hta_tools_a", "hta_tools_a")
        body = self.url_open(
            "/hr_timeoff_assistant/chat/send",
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"message": message}}),
            headers={"Content-Type": "application/json"},
        ).json()
        self.assertNotIn("error", body, body.get("error"))
        self.assertEqual(body["result"]["status"], "ok")
        return body["result"]["data"]

    def logs(self, data, kind="tool"):
        return self.env["hr.timeoff.assistant.log"].search(
            [("conversation_id", "=", data["conversation_id"]), ("kind", "=", kind)])

    def test_balance_question_goes_all_the_way(self):
        data = self.send("Tôi còn mấy ngày phép năm?", call("get_leave_balance", leave_type_name="Phép năm"),
                         {"text": "Anh/chị còn 5 ngày phép năm.", "token_in": 20, "token_out": 8})
        self.assertEqual(data["answer"], "Anh/chị còn 5 ngày phép năm.")
        self.assertIsNone(data["pending_action"])

        reply = self.env["hr.timeoff.assistant.message"].browse(data["message_id"])
        self.assertEqual((reply.token_in, reply.token_out), (30, 10))
        self.assertEqual(reply.tool_calls[0]["name"], "get_leave_balance")

        row = self.logs(data)
        self.assertEqual((row.user_id, row.operation, row.success), (self.user, "get_leave_balance", True))
        self.assertEqual(row.arguments, {"leave_type_name": "***"})
        self.assertEqual(len(self.logs(data, "llm")), 2)

    def test_model_cannot_submit_a_leave(self):  # T-FUNC-13
        before = self.env["hr.leave"].search_count([])
        data = self.send("Gửi đơn luôn đi", call("submit_leave_request"))
        declared = next(args["tools"] for kind, args in self.llm.calls if kind == "generate")
        self.assertEqual([t["name"] for t in declared], ["get_leave_balance"])
        self.assertEqual(self.logs(data).error_code, "TOOL_NOT_ALLOWED")
        self.assertEqual(self.env["hr.leave"].search_count([]), before)
