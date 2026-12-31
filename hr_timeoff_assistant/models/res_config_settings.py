"""Trang cài đặt trợ lý: Settings → Nhân sự → Trợ lý nghỉ phép
(HTA-07, HTA-65, HTA-74, HTA-78, HTA-79; REQ-CORE-02, REQ-CORE-03, REQ-CORE-05, REQ-LEAVE-05, REQ-RAG-04;
SDS 3.3.8, 5.1, 5.3.3, 7.1, 7.4).

Mọi giá trị lưu ở ``ir.config_parameter`` với tiền tố ``hr_timeoff_assistant.``. Khóa API không bao giờ
hiển thị lại: ô nhập luôn trống khi mở trang, để trống khi lưu nghĩa là giữ khóa cũ (T-CORE-02).
Mỗi nhà cung cấp có tham số khóa riêng, nên đổi nhà cung cấp không làm khóa cũ bị gửi sang bên mới.
"""
import os

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

from ..services.bootstrap import (
    recommended_similarity_threshold,
    similarity_threshold,
    similarity_threshold_param,
    test_connection,
)
from ..services.domain import model_settings
from ..services.domain.team_absence_warning import DEFAULT_PERCENT
from .resource_calendar_leaves import PARAM_BUILTIN

PREFIX = "hr_timeoff_assistant."
PARAM_ENABLED = PREFIX + "assistant_enabled"
PARAM_RATE_LIMIT = PREFIX + "rate_limit_per_user_hour"
PARAM_PROVIDER = PREFIX + "ai_provider"
PARAM_MODEL = PREFIX + "model"
PARAM_TEMPERATURE = PREFIX + "temperature"
PARAM_MAX_TOKENS = PREFIX + "max_output_tokens"
PARAM_TEAM_ABSENCE = PREFIX + "team_absence_percent"

DEFAULT_RATE_LIMIT = 60  # REQ-CORE-05
PROVIDERS = [("deepseek", "DeepSeek"), ("openai", "OpenAI"), ("claude", "Claude (Anthropic)")]
DEFAULT_PROVIDER = "deepseek"  # DEC-15
KEY_PARAMS = {provider: f"{PREFIX}api_key_{provider}" for provider, _label in PROVIDERS}
PROVIDER_KEY_ENV = {"openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}
# Tên mô hình của nhà cung cấp nào bắt đầu bằng gì (DEC-02, DEC-15).
MODEL_PREFIX = {"deepseek": "deepseek-", "openai": "gpt-", "claude": "claude-"}
DEFAULT_MODEL = {"deepseek": "deepseek-flash", "openai": "gpt-6.2-sol", "claude": "claude-sonnet-5-5"}
MODELS = [
    ("deepseek-flash", "DeepSeek deepseek-flash"),
    ("gpt-6.2-sol", "OpenAI gpt-6.2-sol"),
    ("gpt-6-luna", "OpenAI gpt-6-luna"),
    ("claude-sonnet-5-5", "Claude Sonnet 5.5"),
    ("claude-haiku-5-5", "Claude Haiku 5.5"),
]


def valid_model(provider, model):
    """Mô hình đã lưu, hoặc mặc định của ``provider`` khi giá trị lưu là lạ hay của nhà cung cấp khác."""
    if model in dict(MODELS) and model.startswith(MODEL_PREFIX[provider]):
        return model
    return DEFAULT_MODEL[provider]


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # Không dùng config_parameter: Odoo xóa tham số khi ô Boolean bị bỏ chọn, lần mở sau lại đọc
    # mặc định True, tức là không bao giờ tắt được trợ lý.
    hta_assistant_enabled = fields.Boolean(string="Bật trợ lý nghỉ phép", default=True)
    hta_rate_limit_per_user_hour = fields.Integer(
        string="Số lượt hỏi tối đa mỗi người mỗi giờ",
        config_parameter=PARAM_RATE_LIMIT,
        default=DEFAULT_RATE_LIMIT,
    )
    hta_provider = fields.Selection(
        PROVIDERS,
        string="Nhà cung cấp AI",
        config_parameter=PARAM_PROVIDER,
        default=DEFAULT_PROVIDER,
    )
    hta_api_key_input = fields.Char(string="Khóa API", copy=False)
    hta_api_key_set = fields.Boolean(string="Đã lưu khóa API", compute="_compute_hta_api_key_set")
    hta_model = fields.Selection(
        MODELS,
        string="Mô hình",
        config_parameter=PARAM_MODEL,
        default=DEFAULT_MODEL[DEFAULT_PROVIDER],
    )
    hta_temperature = fields.Float(
        string="Temperature",
        config_parameter=PARAM_TEMPERATURE,
        default=model_settings.DEFAULT_TEMPERATURE,
    )
    hta_max_output_tokens = fields.Integer(
        string="Số token đầu ra tối đa",
        config_parameter=PARAM_MAX_TOKENS,
        default=model_settings.DEFAULT_MAX_OUTPUT_TOKENS,
    )
    # Không dùng config_parameter: tên tham số đổi theo mô hình embedding (DEC-18). Tham số cũ
    # "similarity_threshold" luôn được lưu 0,62 dù đang dùng e5-small, nên không đọc lại.
    hta_similarity_threshold = fields.Float(string="Ngưỡng tương đồng", digits=(4, 3))
    hta_recommended_threshold = fields.Float(string="Ngưỡng đề xuất", digits=(4, 3), readonly=True)
    hta_team_absence_percent = fields.Integer(
        string="Ngưỡng cảnh báo nhiều người cùng nghỉ (%)",
        config_parameter=PARAM_TEAM_ABSENCE,
        default=DEFAULT_PERCENT,
    )

    # Không dùng config_parameter, cùng lý do với hta_assistant_enabled.
    hta_builtin_holidays = fields.Boolean(string="Dùng bảng ngày lễ Việt Nam có sẵn", default=True)
    hta_holiday_problem = fields.Char(string="Ngày lễ Việt Nam", compute="_compute_hta_holiday_problem")

    @api.depends("company_id")
    def _compute_hta_holiday_problem(self):
        """HTA-65: quên đổi quốc gia hay múi giờ thì ngày lễ không tự nạp, quản trị phải thấy ngay ở đây."""
        for rec in self:
            rec.hta_holiday_problem = self.env["resource.calendar.leaves"]._vietnam_holiday_problem(rec.company_id)

    @api.depends("hta_provider")
    def _compute_hta_api_key_set(self):
        params = self.env["ir.config_parameter"].sudo()
        for rec in self:
            rec.hta_api_key_set = bool(rec.hta_provider and params.get_param(KEY_PARAMS[rec.hta_provider]))

    @api.onchange("hta_provider")
    def _onchange_hta_provider(self):
        """Đổi nhà cung cấp: chọn mô hình của bên mới và bỏ khóa vừa gõ cho bên cũ mà chưa lưu."""
        self.hta_api_key_input = False
        if self.hta_provider and not (self.hta_model or "").startswith(MODEL_PREFIX[self.hta_provider]):
            self.hta_model = DEFAULT_MODEL[self.hta_provider]

    @api.constrains("hta_rate_limit_per_user_hour", "hta_temperature", "hta_max_output_tokens",
                    "hta_similarity_threshold", "hta_provider", "hta_model", "hta_team_absence_percent")
    def _check_hta_values(self):
        for rec in self:
            if rec.hta_rate_limit_per_user_hour < 1:
                raise ValidationError("Số lượt hỏi mỗi giờ phải từ 1 trở lên. Muốn ngừng trợ lý, hãy tắt ô bật trợ lý.")
            if not 0.0 <= rec.hta_temperature <= 1.0:
                raise ValidationError("Temperature phải nằm trong khoảng 0,0 đến 1,0.")
            if not model_settings.MIN_OUTPUT_TOKENS <= rec.hta_max_output_tokens <= model_settings.MAX_OUTPUT_TOKENS:
                raise ValidationError(
                    "Số token đầu ra tối đa phải từ 256 đến 128.000. Thấp hơn thì câu trả lời bị cắt giữa chừng.")
            if not 0.0 <= rec.hta_similarity_threshold <= 1.0:
                raise ValidationError("Ngưỡng tương đồng phải nằm trong khoảng 0,0 đến 1,0.")
            if not 1 <= rec.hta_team_absence_percent <= 100:
                raise ValidationError("Ngưỡng cảnh báo nhiều người cùng nghỉ phải từ 1 đến 100 phần trăm.")
            if rec.hta_provider and rec.hta_model and not rec.hta_model.startswith(MODEL_PREFIX[rec.hta_provider]):
                raise ValidationError("Mô hình trợ lý không thuộc nhà cung cấp AI đã chọn.")

    @api.model
    def get_values(self):
        res = super().get_values()
        params = self.env["ir.config_parameter"].sudo()
        # Giá trị lạ (đặt tay, bản cũ) làm hỏng việc lưu cả trang Settings của Odoo, nên quay về mặc định.
        provider = params.get_param(PARAM_PROVIDER)
        if provider not in KEY_PARAMS:
            provider = DEFAULT_PROVIDER
        res.update(
            hta_assistant_enabled=params.get_param(PARAM_ENABLED, "True") != "False",
            hta_builtin_holidays=params.get_param(PARAM_BUILTIN) != "False",
            hta_api_key_input=False,
            hta_provider=provider,
            hta_model=valid_model(provider, params.get_param(PARAM_MODEL)),
            hta_temperature=model_settings.temperature(params.get_param(PARAM_TEMPERATURE)),
            hta_max_output_tokens=model_settings.max_output_tokens(params.get_param(PARAM_MAX_TOKENS)),
            hta_similarity_threshold=similarity_threshold(self.env),
            hta_recommended_threshold=recommended_similarity_threshold(),
        )
        return res

    def set_values(self):
        super().set_values()
        params = self.env["ir.config_parameter"].sudo()
        params.set_param(PARAM_ENABLED, str(self.hta_assistant_enabled))
        params.set_param(PARAM_BUILTIN, str(self.hta_builtin_holidays))
        # Để nguyên mức đề xuất thì không lưu gì: sau này đo lại ngưỡng trong mã là có tác dụng ngay.
        threshold = self.hta_similarity_threshold
        follows_model = float_compare(threshold, recommended_similarity_threshold(), precision_digits=3) == 0
        params.set_param(similarity_threshold_param(), False if follows_model else repr(threshold))
        key = (self.hta_api_key_input or "").strip()
        if key and self.hta_provider:
            params.set_param(KEY_PARAMS[self.hta_provider], key)
            # Bản ghi tạm còn nằm trong cơ sở dữ liệu tới khi Odoo dọn, không để khóa sót ở đó.
            self.hta_api_key_input = False

    def _test_connection_llm_factory(self):
        """Điểm nối để test truyền ``FakeLlmClient`` mà không gọi mạng (HTA-79)."""
        return None

    def action_test_connection(self):
        """Nút Kiểm tra kết nối trên trang Settings (HTA-79; REQ-CORE-03, UC-07).

        Ưu tiên khóa vừa nhập trên form (nếu quản trị muốn thử trước khi lưu), rồi tới biến môi trường
        của nhà cung cấp đang chọn, cuối cùng tới khóa đã lưu trong ``ir.config_parameter``.
        """
        self.ensure_one()
        provider = (self.hta_provider or DEFAULT_PROVIDER).strip().lower()
        model_name = self.hta_model or DEFAULT_MODEL.get(provider, "")
        params = self.env["ir.config_parameter"].sudo()
        key_env = PROVIDER_KEY_ENV.get(provider)
        typed_key = (self.hta_api_key_input or "").strip()
        env_key = os.environ.get(key_env) if key_env else None
        saved_key = params.get_param(KEY_PARAMS[provider]) if provider in KEY_PARAMS else None
        if typed_key:
            api_key = typed_key
            key_source = "khóa vừa gõ trên form"
        elif env_key:
            api_key = env_key
            key_source = f"biến môi trường {key_env}"
        elif saved_key:
            api_key = saved_key
            key_source = "khóa đã lưu trong Settings"
        else:
            api_key = None
            key_source = None
        try:
            result = test_connection(
                provider,
                api_key=api_key or None,
                model_name=model_name,
                llm_factory=self._test_connection_llm_factory(),
            )
        finally:
            # Bản ghi tạm còn nằm trong cơ sở dữ liệu tới khi Odoo dọn, không để khóa sót ở đó.
            if self.hta_api_key_input:
                self.hta_api_key_input = False
        message = result.message
        if key_source:
            message = f"{message} Nguồn khóa: {key_source}."
        if typed_key:
            message = f"{message} Khóa này chưa được lưu, anh/chị gõ lại rồi bấm Save."
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Kiểm tra kết nối AI",
                "message": message,
                "type": "success" if result.ok else "danger",
                "sticky": bool(typed_key),
            },
        }
