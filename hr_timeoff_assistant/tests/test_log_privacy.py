"""Kiểm thử HTA-29 trong Odoo thật — nhật ký không chứa định danh (T-SEC-05, REQ-SEC-04, BR-11).

Quy tắc che đã test ở ``services/tests/test_log_masking.py``. Ở đây đọc thẳng bảng nhật ký và log máy
chủ sau khi chạy thật, vì đó là hai nơi quản trị viên nhìn thấy.
"""
import json
from unittest.mock import patch

from odoo.models import MAGIC_COLUMNS
from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers import chat_controller
from ..controllers.chat_controller import ChatController
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_call_log import OdooCallLog
from ..services.application.orchestrator import Orchestrator
from ..services.application.tool_loop import ToolLoop
from ..services.application.tool_registry import ToolRegistry
from ..services.application.tools import registry as real_registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

QUESTION = ("Tôi là Trần Thị BIMAT, số 0912345678, căn cước 001099012345, nhà ở 12 Lê Lợi. "
            "Xin nghỉ ngày 28/12/2026 vì đi khám ung thư")
SECRETS = ("BIMAT", "912345678", "0912-34567", "1099012345", "Lê Lợi", "ung thư", "ung_thu")

# Cột của bảng nhật ký. Cột chữ mới có thể chứa câu hỏi: xem lại BR-11 rồi mới thêm vào đây.
LOG_FIELDS = {"user_id", "conversation_id", "kind", "operation", "arguments", "success", "error_code",
              "duration_ms", "token_in", "token_out",
              # Tính từ operation, success, error_code; chỉ nhận giá trị trong danh sách cố định.
              "activity", "outcome"}


def call(name, **arguments):
    return {"tool_call": {"name": name, "arguments": arguments, "call_id": "c1"}}


class LogReader:
    def raw_logs(self, user):
        """Đọc bằng SQL để không bỏ sót cột nào."""
        self.env.flush_all()
        self.env.cr.execute("SELECT to_jsonb(l) FROM hr_timeoff_assistant_log l WHERE user_id = %s ORDER BY id",
                            [user.id])
        return [row for [row] in self.env.cr.fetchall()]

    def assertClean(self, value, message=None):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        for secret in SECRETS:
            self.assertNotIn(secret, text, message)


@tagged("post_install", "-at_install", "hta_log_privacy")
class TestLogTable(LogReader, AssistantCase):

    def test_no_column_can_hold_the_question(self):
        stored = {name for name, field in self.Log._fields.items() if field.store}
        self.assertEqual(stored - set(MAGIC_COLUMNS), LOG_FIELDS)

    def test_no_registered_tool_leaks_what_the_model_filled_in(self):
        """Mọi công cụ thật, kể cả công cụ thêm sau này: mô hình nhét định danh vào từng tham số."""
        env = self.env(user=self.user_a)
        fillers = (QUESTION, "ung_thu", "0912-34567", 912345678, 1099012345, [QUESTION], {"name": QUESTION})
        tried = 0
        for spec in real_registry._tools.values():
            for filler in fillers:
                arguments = {key: "2026-12-28" if prop.get("format") == "date" and filler == QUESTION else filler
                             for key, prop in spec.properties.items()}
                llm = FakeLlmClient(replies=[call(spec.name, **arguments, ghi_chu=QUESTION), "Xong.", "Xong."])
                result = ToolLoop(llm, real_registry, tool_context(env), OdooCallLog(env)).run(QUESTION)
                self.assertClean(result["tool_calls"], spec.name)  # lưu ở message.tool_calls
                tried += 1
        rows = self.raw_logs(self.user_a)
        self.assertEqual(len([r for r in rows if r["kind"] == "tool"]), tried)
        self.assertClean(rows)


@tagged("post_install", "-at_install", "hta_log_privacy")
class TestChatLeavesNoTrace(LogReader, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login="hta_log_a", name="Trần Thị BIMAT", groups="base.group_user",
                                 tz="Asia/Ho_Chi_Minh")
        cls.employee = cls.env["hr.employee"].create({"name": "Trần Thị BIMAT", "user_id": cls.user.id})
        cls.someone_elses = cls.env["hr.timeoff.assistant.conversation"].create({"user_id": cls.env.uid})

    def setUp(self):
        super().setUp()
        self.registry = ToolRegistry()
        for patcher in (patch.object(chat_controller, "registry", self.registry),
                        patch.object(ChatController, "_llm_client", lambda controller, env: self.llm)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def send(self, *replies):
        """Gửi câu hỏi qua HTTP. Trả phản hồi và toàn bộ log máy chủ từ mức INFO, kèm traceback."""
        self.llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=replies)
        self.authenticate("hta_log_a", "hta_log_a")
        with self.assertLogs(level="INFO") as logs:
            body = self.url_open(
                "/hr_timeoff_assistant/chat/send",
                data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"message": QUESTION}}),
                headers={"Content-Type": "application/json"},
            ).json()
        return body["result"], "\n".join(logs.output)

    def test_question_with_personal_data_is_not_logged(self):
        self.registry.tool("prepare_leave_request", "Lập đơn.", {
            "type": "object", "properties": {"reason": {"type": "string"}},
        })(lambda ctx, reason=None: {"ok": True})
        result, server_log = self.send(call("prepare_leave_request", reason=QUESTION), "Xong.")
        self.assertEqual(result["status"], "ok")
        rows = self.raw_logs(self.user)
        self.assertEqual([r["kind"] for r in rows], ["llm", "tool", "llm"])
        self.assertClean(rows)
        self.assertClean(server_log)

    def test_access_error_with_a_name_in_it_stays_out_of_the_server_log(self):
        # Odoo ghi họ tên người đang đăng nhập vào câu báo lỗi quyền.
        conversation_id = self.someone_elses.id
        seen = []

        @self.registry.tool("broken", "Đọc hội thoại của người khác.", {"type": "object", "properties": {}})
        def broken(ctx):
            try:
                ctx.leave.env["hr.timeoff.assistant.conversation"].browse(conversation_id).read(["name"])
            except Exception as exc:
                seen.append(str(exc))
                raise

        result, server_log = self.send(call("broken"))
        self.assertEqual(result["status"], "ok")
        self.assertIn("BIMAT", seen[0], "Odoo không còn ghi tên vào câu lỗi: ca này hết tác dụng")
        self.assertIn("AccessError", server_log)
        self.assertIn("in broken", server_log)  # vẫn đủ để lần ra chỗ hỏng
        self.assertClean(server_log)
        self.assertClean(self.raw_logs(self.user))

    def test_unexpected_error_does_not_print_the_question(self):
        with patch.object(Orchestrator, "handle", side_effect=lambda text, *a, **k: self._fail(text)):
            result, server_log = self.send()
        self.assertEqual(result["error"]["code"], "INTERNAL_ERROR")
        self.assertIn("ValueError", server_log)
        self.assertIn("in _fail", server_log)
        self.assertClean(server_log)

    def _fail(self, text):
        raise ValueError(f"không xử lý được: {text}")
