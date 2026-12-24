"""Kiểm thử trang cài đặt trợ lý (HTA-07, REQ-CORE-02, REQ-CORE-05, T-CORE-02, T-CORE-03, T-CORE-04)."""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

from ..models.res_config_settings import KEY_PARAMS, PARAM_ENABLED, PARAM_MODEL, PARAM_PROVIDER, PREFIX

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
        self.save(hta_rate_limit_per_user_hour=25, hta_provider="claude", hta_model="claude-sonnet-5-5",
                  hta_temperature=0.0, hta_max_output_tokens=500, hta_similarity_threshold=0.7)
        for name, expected in (("rate_limit_per_user_hour", "25"), ("ai_provider", "claude"),
                               ("model", "claude-sonnet-5-5"), ("temperature", "0.0"),
                               ("max_output_tokens", "500"), ("similarity_threshold", "0.7")):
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
