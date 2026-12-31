"""Kiểm thử widget trên trình duyệt thật (HTA-69; REQ-CHAT-01, REQ-CHAT-03, REQ-CHAT-05, REQ-CORE-02; T-CHAT-03).

Các tour ở ``static/tests/tours/widget_tour.js`` gọi máy chủ thật, chỉ thay mô hình AI bằng ``FakeLlmClient``. Cần
Chrome và gói ``websocket-client``; ảnh ``odoo:19.0`` không có nên trên CI các ca tour tự bỏ qua, phải chạy ở máy có
Chrome.
"""
import json

from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers.chat_controller import ChatController
from ..models.res_config_settings import PARAM_ENABLED
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.ports.llm import LlmNotConfigured


@tagged("post_install", "-at_install", "hta_widget")
class TestWidget(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login="hta_widget_nv", groups="base.group_user")
        cls.env["hr.employee"].create({"name": "HTA widget", "user_id": cls.user.id})

    def run_tour(self, name):
        self.start_tour("/odoo", name, login="hta_widget_nv")

    def fake_llm(self):
        client = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=["Đây là câu trả lời thử."])
        self.patch(ChatController, "_llm_client", lambda controller, env: client)
        return client

    def test_chat_survives_closing_menus_and_reload(self):
        llm = self.fake_llm()
        self.run_tour("hta_widget_chat")
        self.assertEqual([kind for kind, _args in llm.calls], ["classify", "generate"], "chỉ gửi đúng một câu")
        self.run_tour("hta_widget_reload")
        self.assertEqual(len(llm.calls), 2, "tải lại trang không được gọi lại mô hình")
        messages = self.env["hr.timeoff.assistant.message"].search([("conversation_id.user_id", "=", self.user.id)])
        self.assertEqual(sorted(messages.mapped("role")), ["assistant", "user"])
        self.run_tour("hta_widget_paste_enter")

    def test_disabled_assistant_locks_the_input(self):
        self.fake_llm()
        self.env["ir.config_parameter"].sudo().set_param(PARAM_ENABLED, "False")
        self.run_tour("hta_widget_disabled")

    def test_missing_key_locks_the_input(self):
        self._without_key()
        self.run_tour("hta_widget_not_configured")

    def test_public_config_has_three_flags_only(self):
        """Không cần trình duyệt nên chạy cả trên CI."""
        self._without_key()
        self.authenticate("hta_widget_nv", "hta_widget_nv")
        response = self.url_open(
            "/hr_timeoff_assistant/config/public", data=json.dumps({"jsonrpc": "2.0", "method": "call", "params": {}}),
            headers={"Content-Type": "application/json"})
        self.assertEqual(response.json()["result"], {"status": "ok", "data": {
            "assistant_enabled": True, "provider_configured": False, "rate_limit_per_hour": 60}})

    def _without_key(self):
        params = self.env["ir.config_parameter"].sudo()
        params.search([("key", "=like", "hr_timeoff_assistant.%")]).unlink()

        def no_key(controller, env):
            raise LlmNotConfigured("thiếu khóa")

        self.patch(ChatController, "_llm_client", no_key)
