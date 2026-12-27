"""Kiểm thử trang cài đặt trợ lý (HTA-07, HTA-78, HTA-79; REQ-CORE-02, REQ-CORE-03, REQ-CORE-05, REQ-RAG-04;
T-CORE-02..04, T-RAG-02)."""
import os
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

from ..controllers.chat_controller import ChatController
from ..models.res_config_settings import KEY_PARAMS, PARAM_ENABLED, PARAM_MODEL, PARAM_PROVIDER, PREFIX
from ..services import bootstrap
from ..services.adapters.fake_knowledge import FakeKnowledgeIndex
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.embedding_service import EmbeddingService
from ..services.application.rag_service import NO_GROUNDING_REPLY
from ..services.ports.knowledge import KnowledgeItem, PolicySource
from ..services.ports.llm import LlmAuthError, LlmTimeout

KEY = "khoa-thu-khong-that"


@tagged("post_install", "-at_install", "hta_settings")
class TestAssistantSettings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Settings = cls.env["res.config.settings"]
        cls.params = cls.env["ir.config_parameter"].sudo()

    def save(self, **values):
        settings = self.Settings.create(values)
        settings.execute()
        return settings

    def reopened(self, name):
        return self.Settings.create({})[name]

    def test_values_are_saved_with_prefix(self):
        with patch.dict(os.environ, {"EMBED_PROVIDER": "local"}):
            self.save(hta_rate_limit_per_user_hour=25, hta_provider="claude", hta_model="claude-sonnet-5-5",
                      hta_temperature=0.0, hta_max_output_tokens=500, hta_similarity_threshold=0.7)
        for name, expected in (("rate_limit_per_user_hour", "25"), ("ai_provider", "claude"),
                               ("model", "claude-sonnet-5-5"), ("temperature", "0.0"),
                               ("max_output_tokens", "500"), ("similarity_threshold_local", "0.7")):
            self.assertEqual(self.params.get_param(PREFIX + name), expected, name)
        self.assertEqual(self.reopened("hta_temperature"), 0.0)

    def test_defaults(self):
        settings = self.Settings.create({})
        self.assertTrue(settings.hta_assistant_enabled)
        self.assertEqual(settings.hta_rate_limit_per_user_hour, 60)
        self.assertEqual((settings.hta_provider, settings.hta_model), ("deepseek", "deepseek-flash"))  # DEC-15

    def test_switch_stays_off_after_reopening(self):
        # Với config_parameter, Odoo xóa tham số khi bỏ chọn và ô này sẽ tự bật lại.
        self.save(hta_assistant_enabled=False)
        self.assertEqual(self.params.get_param(PARAM_ENABLED), "False")
        self.assertFalse(self.reopened("hta_assistant_enabled"))
        self.save(hta_assistant_enabled=True)
        self.assertTrue(self.reopened("hta_assistant_enabled"))

    def test_api_key_is_never_shown_again(self):
        saved = self.save(hta_api_key_input=f"  {KEY} ")
        self.assertEqual(self.params.get_param(KEY_PARAMS["deepseek"]), KEY)
        self.assertFalse(saved.hta_api_key_input)  # không sót trong bản ghi tạm
        self.assertFalse(self.reopened("hta_api_key_input"))
        self.assertTrue(self.reopened("hta_api_key_set"))

    def test_blank_key_keeps_the_old_one(self):
        self.save(hta_api_key_input=KEY)
        self.save(hta_api_key_input="", hta_temperature=0.3)
        self.assertEqual(self.params.get_param(KEY_PARAMS["deepseek"]), KEY)

    def test_switching_provider_with_blank_key_does_not_carry_the_old_key(self):
        self.save(hta_provider="openai", hta_model="gpt-6.2-sol", hta_api_key_input=KEY)
        saved = self.save(hta_provider="deepseek", hta_model="deepseek-flash")
        self.assertFalse(self.params.get_param(KEY_PARAMS["deepseek"]))
        self.assertFalse(saved.hta_api_key_set)
        # Quay lại OpenAI thì khóa cũ của OpenAI vẫn còn, không phải nhập lại.
        self.assertTrue(self.save(hta_provider="openai", hta_model="gpt-6.2-sol").hta_api_key_set)

    def test_form_switches_model_and_drops_unsaved_key(self):
        self.params.set_param(KEY_PARAMS["deepseek"], KEY)
        self.env.user.group_ids += self.env.ref("hr.group_hr_manager")
        form = Form(self.Settings)
        self.assertTrue(form.hta_api_key_set)
        form.hta_api_key_input = "khoa-go-do"
        form.hta_provider = "openai"
        self.assertEqual(form.hta_model, "gpt-6.2-sol")
        self.assertFalse(form.hta_api_key_input)
        self.assertFalse(form.hta_api_key_set)

    def test_invalid_values_are_rejected(self):
        for values in ({"hta_rate_limit_per_user_hour": 0}, {"hta_temperature": 1.5}, {"hta_max_output_tokens": 0},
                       {"hta_max_output_tokens": 255}, {"hta_max_output_tokens": 128001},
                       {"hta_similarity_threshold": -0.1},
                       {"hta_provider": "deepseek", "hta_model": "gpt-6.2-sol"},
                       {"hta_provider": "claude", "hta_model": "gpt-6.2-sol"}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                self.Settings.create(values)

    def test_unknown_stored_choice_does_not_break_the_settings_page(self):
        self.params.set_param(PARAM_PROVIDER, "gemini")
        self.params.set_param(PARAM_MODEL, "gemini-2.5-flash")
        self.save()
        self.assertEqual(self.params.get_param(PARAM_PROVIDER), "deepseek")
        self.params.set_param(PARAM_MODEL, "gpt-6.2-sol")  # hợp lệ nhưng của nhà cung cấp khác
        self.save()
        self.assertEqual(self.params.get_param(PARAM_MODEL), "deepseek-flash")

    def test_form_has_the_assistant_block(self):
        self.env.user.group_ids += self.env.ref("hr.group_hr_manager")
        form = Form(self.Settings)
        form.hta_assistant_enabled = False
        form.hta_rate_limit_per_user_hour = 10
        form.save().execute()
        self.assertEqual(self.params.get_param(PREFIX + "rate_limit_per_user_hour"), "10")
        self.assertEqual(self.params.get_param(PARAM_ENABLED), "False")

    def test_normal_user_cannot_open_settings(self):
        user = new_test_user(self.env, login="hta_settings_nv", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.Settings.with_user(user).create({})

    def test_action_test_connection_success_with_fake_llm(self):
        fake = FakeLlmClient(replies=["OK"])
        settings = self.Settings.create({"hta_provider": "deepseek", "hta_model": "deepseek-flash"})
        with patch.object(type(settings), "_test_connection_llm_factory", return_value=lambda: fake):
            action = settings.action_test_connection()
        self.assertEqual(action["type"], "ir.actions.client")
        self.assertEqual(action["tag"], "display_notification")
        self.assertEqual(action["params"]["type"], "success")
        self.assertIn("deepseek-flash", action["params"]["message"])
        self.assertIn("ms", action["params"]["message"])
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0][0], "generate")

    def test_action_test_connection_failure_does_not_leak_api_key(self):
        for exc, snippet in (
            (LlmAuthError(f"401 unauthorized {KEY}"), "không hợp lệ"),
            (LlmTimeout(f"timeout {KEY}"), "Quá thời gian chờ"),
        ):
            with self.subTest(exc=type(exc).__name__):
                fake = FakeLlmClient(fail_with=exc)
                settings = self.Settings.create(
                    {"hta_provider": "deepseek", "hta_model": "deepseek-flash", "hta_api_key_input": KEY}
                )
                with patch.object(type(settings), "_test_connection_llm_factory", return_value=lambda: fake):
                    action = settings.action_test_connection()
                self.assertEqual(action["type"], "ir.actions.client")
                self.assertEqual(action["tag"], "display_notification")
                self.assertEqual(action["params"]["type"], "danger")
                self.assertIn("Kết nối thất bại", action["params"]["message"])
                self.assertIn(snippet, action["params"]["message"])
                self.assertNotIn(KEY, action["params"]["message"])

    def test_action_test_connection_without_key_reports_not_configured(self):
        self.params.set_param(KEY_PARAMS["deepseek"], "")
        settings = self.Settings.create({"hta_provider": "deepseek", "hta_model": "deepseek-flash"})
        env_clean = {k: v for k, v in os.environ.items() if k != "DEEPSEEK_API_KEY"}
        with patch.dict(os.environ, env_clean, clear=True):
            action = settings.action_test_connection()
        self.assertEqual(action["params"]["type"], "danger")
        self.assertIn("Chưa cấu hình", action["params"]["message"])

    def test_action_test_connection_clears_unsaved_api_key_input(self):
        self.params.set_param(KEY_PARAMS["deepseek"], "")
        for fake in (FakeLlmClient(replies=["OK"]), FakeLlmClient(fail_with=LlmAuthError("bad key"))):
            with self.subTest(fail=bool(fake.fail_with)):
                settings = self.Settings.create(
                    {"hta_provider": "deepseek", "hta_model": "deepseek-flash", "hta_api_key_input": KEY}
                )
                with patch.object(type(settings), "_test_connection_llm_factory", return_value=lambda: fake):
                    action = settings.action_test_connection()
                self.assertFalse(settings.hta_api_key_input)
                settings.invalidate_recordset()
                self.assertFalse(settings.hta_api_key_input)
                self.assertFalse(self.params.get_param(KEY_PARAMS["deepseek"]))
                self.assertTrue(action["params"]["sticky"])
                self.assertIn("Khóa này chưa được lưu, anh/chị gõ lại rồi bấm Save", action["params"]["message"])
                self.assertIn("khóa vừa gõ trên form", action["params"]["message"])
                self.assertNotIn(KEY, action["params"]["message"])

    def test_action_test_connection_reports_key_source_for_env_and_saved(self):
        fake = FakeLlmClient(replies=["OK"])
        self.params.set_param(KEY_PARAMS["deepseek"], KEY)
        settings = self.Settings.create({"hta_provider": "deepseek", "hta_model": "deepseek-flash"})
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "env-key-only"}, clear=False):
            with patch.object(type(settings), "_test_connection_llm_factory", return_value=lambda: fake):
                env_action = settings.action_test_connection()
        self.assertFalse(env_action["params"]["sticky"])
        self.assertIn("biến môi trường DEEPSEEK_API_KEY", env_action["params"]["message"])
        self.assertNotIn("env-key-only", env_action["params"]["message"])

        env_clean = {k: v for k, v in os.environ.items() if k != "DEEPSEEK_API_KEY"}
        with patch.dict(os.environ, env_clean, clear=True):
            with patch.object(type(settings), "_test_connection_llm_factory", return_value=lambda: fake):
                saved_action = settings.action_test_connection()
        self.assertFalse(saved_action["params"]["sticky"])
        self.assertIn("khóa đã lưu trong Settings", saved_action["params"]["message"])
        self.assertNotIn(KEY, saved_action["params"]["message"])

    def test_settings_view_button_uses_no_save_dialog(self):
        view = self.env.ref("hr_timeoff_assistant.res_config_settings_view_form")
        self.assertIn('name="action_test_connection"', view.arch)
        self.assertIn('noSaveDialog="true"', view.arch)


class StubEmbedder:
    """Ngưỡng như e5-small. Mọi câu hỏi cho cùng một vector, nên điểm chỉ phụ thuộc vector đã nạp."""

    min_score = 0.85

    def embed_query(self, text):
        return [1.0, 0.0]


@tagged("post_install", "-at_install", "hta_settings")
class TestSettingsReachTheModel(TransactionCase):
    """HTA-78: giá trị trên trang cài đặt tới được lớp gọi AI và bước tra quy chế."""

    ENV = {"AI_PROVIDER": "", "DEEPSEEK_API_KEY": KEY, "OPENAI_API_KEY": KEY, "DEEPSEEK_MODEL": "",
           "OPENAI_MODEL_GENERATE": "", "OPENAI_MODEL_CLASSIFY": "", "EMBED_PROVIDER": "local"}

    def setUp(self):
        super().setUp()
        self.params = self.env["ir.config_parameter"].sudo()
        self.params.search([("key", "=like", PREFIX + "%")]).unlink()
        patcher = patch.dict(os.environ, self.ENV)
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, **values):
        self.env["res.config.settings"].create(values).execute()

    def page(self):
        return self.env["res.config.settings"].create({})

    def client(self):
        return ChatController()._llm_client(self.env)

    def test_saved_values_reach_the_client(self):
        self.save(hta_provider="deepseek", hta_model="deepseek-flash", hta_temperature=0.7, hta_max_output_tokens=900)
        client = self.client()
        self.assertEqual((client.model, client.temperature, client.max_output_tokens), ("deepseek-flash", 0.7, 900))

    def test_openai_uses_the_chosen_model_only_for_answers(self):
        self.save(hta_provider="openai", hta_model="gpt-6-luna", hta_max_output_tokens=900)
        client = self.client()
        self.assertEqual((client.models["generate"], client.max_output_tokens), ("gpt-6-luna", 900))
        self.save(hta_provider="openai", hta_model="gpt-6.2-sol")
        self.assertEqual((self.client().models["generate"], self.client().models["classify"]),
                         ("gpt-6.2-sol", "gpt-6-luna"))

    def test_nothing_saved_uses_the_defaults_shown_on_the_page(self):
        self.params.set_param(PARAM_PROVIDER, "deepseek")
        client, page = self.client(), self.page()
        self.assertEqual((client.temperature, client.max_output_tokens), (0.2, 2048))
        self.assertEqual((page.hta_temperature, page.hta_max_output_tokens), (0.2, 2048))
        self.assertEqual(bootstrap.similarity_threshold(self.env), 0.85)
        self.assertEqual((page.hta_similarity_threshold, page.hta_recommended_threshold), (0.85, 0.85))

    def test_environment_model_wins_over_the_page(self):
        self.save(hta_provider="openai", hta_model="gpt-6-luna")
        with patch.dict(os.environ, {"OPENAI_MODEL_GENERATE": "gpt-tu-env"}):
            self.assertEqual(self.client().models["generate"], "gpt-tu-env")
        self.save(hta_provider="deepseek", hta_model="deepseek-flash")
        with patch.dict(os.environ, {"DEEPSEEK_MODEL": "deepseek-tu-env"}):
            self.assertEqual(self.client().model, "deepseek-tu-env")

    def test_model_of_another_provider_is_never_sent(self):
        # .env chọn DeepSeek trong khi Settings đang để OpenAI: không được gọi DeepSeek bằng tên mô hình của OpenAI.
        self.save(hta_provider="openai", hta_model="gpt-6.2-sol", hta_temperature=0.4)
        with patch.dict(os.environ, {"AI_PROVIDER": "deepseek"}):
            client = self.client()
        self.assertEqual((type(client).__name__, client.model, client.temperature),
                         ("DeepSeekClient", "deepseek-flash", 0.4))

    def test_broken_stored_values_reach_neither_the_model_nor_the_page(self):
        self.params.set_param(PARAM_PROVIDER, "deepseek")
        for name, value in (("temperature", "9"), ("max_output_tokens", "1"), ("model", "mo-hinh-la"),
                            ("similarity_threshold_local", "abc")):
            self.params.set_param(PREFIX + name, value)
        client = self.client()
        self.assertEqual((client.model, client.temperature, client.max_output_tokens), ("deepseek-flash", 0.2, 2048))
        self.assertEqual(bootstrap.similarity_threshold(self.env), 0.85)
        self.page().execute()  # giá trị hỏng không được chặn việc lưu cả trang Settings của Odoo
        self.assertEqual(self.params.get_param(PREFIX + "max_output_tokens"), "2048")

    def test_threshold_belongs_to_one_embedding_model(self):
        self.save(hta_similarity_threshold=0.9)
        self.assertEqual(bootstrap.similarity_threshold(self.env), 0.9)
        with patch.dict(os.environ, {"EMBED_PROVIDER": "openai"}):
            self.assertEqual(bootstrap.similarity_threshold(self.env), 0.62)
            self.assertEqual(self.page().hta_similarity_threshold, 0.62)
            self.save(hta_similarity_threshold=0.5)
        self.assertEqual(bootstrap.similarity_threshold(self.env), 0.9)

    def test_old_shared_threshold_is_not_applied(self):
        # Trước HTA-78, bấm Save ở trang Settings là lưu 0,62 của OpenAI. Áp dụng cho e5-small thì không chặn câu nào.
        self.params.set_param(PREFIX + "similarity_threshold", "0.62")
        self.assertEqual(bootstrap.similarity_threshold(self.env), 0.85)

    def test_recommended_threshold_is_not_frozen_by_saving_the_page(self):
        self.save(hta_temperature=0.3)
        self.assertFalse(self.params.get_param(PREFIX + "similarity_threshold_local"))
        self.save(hta_similarity_threshold=0.9)
        self.save(hta_similarity_threshold=0.85)  # trả về mức đề xuất
        self.assertFalse(self.params.get_param(PREFIX + "similarity_threshold_local"))

    def test_mistyped_embedding_provider_does_not_break_the_page(self):
        with patch.dict(os.environ, {"EMBED_PROVIDER": "lcoal"}):
            self.assertEqual(self.page().hta_similarity_threshold, 0.85)

    def test_threshold_decides_whether_the_policy_is_used(self):
        """T-RAG-02: đoạn quy chế có điểm 0,87. Ngưỡng 0,85 thì trả lời, nâng lên 0,9 thì từ chối."""
        question = "Nghỉ kết hôn được mấy ngày?"
        index = FakeKnowledgeIndex()
        item = KnowledgeItem(source=PolicySource(1, "Quy chế nghỉ phép", "leave", "2027-01-01"), chunk_index=0,
                             section_title="Điều 5", text="Kết hôn được nghỉ 03 ngày.", page=0)
        index.upsert([item], [[0.87, (1 - 0.87 ** 2) ** 0.5]])
        user = new_test_user(self.env, login="hta_78_nv", groups="base.group_user")

        def ask():
            llm = FakeLlmClient(intents={question: ("policy_query", 0.95)}, default_text="Được nghỉ 03 ngày [1].")
            documents = type(self.env["hr.timeoff.assistant.document"])
            with patch.object(bootstrap, "knowledge_index", lambda env: index), \
                 patch.object(bootstrap, "embedding_service", lambda env: EmbeddingService(StubEmbedder())), \
                 patch.object(documents, "get_retrievable_documents", lambda records: records.browse(1)):
                reply = bootstrap.chat_service(self.env(user=user), lambda: llm).send(question)
            return reply, [kind for kind, _ in llm.calls]

        reply, calls = ask()
        self.assertEqual((reply["answer"], len(reply["citations"])), ("Được nghỉ 03 ngày [1].", 1))
        self.assertEqual(calls, ["classify", "generate"])
        self.save(hta_similarity_threshold=0.9)
        reply, calls = ask()
        self.assertEqual((reply["answer"], reply["citations"]), (NO_GROUNDING_REPLY, []))
        self.assertEqual(calls, ["classify"])

    def test_page_no_longer_says_the_values_are_ignored(self):
        arch = self.env.ref("hr_timeoff_assistant.res_config_settings_view_form").arch
        self.assertNotIn("chưa áp dụng", arch)
        self.assertIn("hta_recommended_threshold", arch)
