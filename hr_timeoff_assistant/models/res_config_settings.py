"""Trang cài đặt trợ lý: Settings → Nhân sự → Trợ lý nghỉ phép (HTA-07; REQ-CORE-02, REQ-CORE-05; SDS 7.1, 7.4).

Mọi giá trị lưu ở ``ir.config_parameter`` với tiền tố ``hr_timeoff_assistant.``. Khóa API không bao giờ
hiển thị lại: ô nhập luôn trống khi mở trang, để trống khi lưu nghĩa là giữ khóa cũ (T-CORE-02).
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

PREFIX = "hr_timeoff_assistant."
PARAM_ENABLED = PREFIX + "assistant_enabled"
PARAM_RATE_LIMIT = PREFIX + "rate_limit_per_user_hour"
PARAM_PROVIDER = PREFIX + "ai_provider"
PARAM_API_KEY = PREFIX + "api_key"
PARAM_MODEL = PREFIX + "model"

DEFAULT_RATE_LIMIT = 60  # REQ-CORE-05
# Tên mô hình của nhà cung cấp nào bắt đầu bằng gì (DEC-02).
MODEL_PREFIX = {"openai": "gpt-", "claude": "claude-"}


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
        [("openai", "OpenAI"), ("claude", "Claude (Anthropic)")],
        string="Nhà cung cấp AI",
        config_parameter=PARAM_PROVIDER,
        default="openai",
    )
    hta_api_key_input = fields.Char(string="Khóa API", copy=False)
    hta_api_key_set = fields.Boolean(string="Đã lưu khóa API", readonly=True)
    hta_model = fields.Selection(
        [
            ("gpt-6.2-sol", "OpenAI gpt-6.2-sol"),
            ("gpt-6-luna", "OpenAI gpt-6-luna"),
            ("claude-sonnet-5-5", "Claude Sonnet 5.5"),
            ("claude-haiku-5-5", "Claude Haiku 5.5"),
        ],
        string="Mô hình",
        config_parameter=PARAM_MODEL,
        default="gpt-6.2-sol",
    )
    hta_temperature = fields.Float(
        string="Temperature",
        config_parameter=PREFIX + "temperature",
        default=0.2,
    )
    hta_max_output_tokens = fields.Integer(
        string="Số token đầu ra tối đa",
        config_parameter=PREFIX + "max_output_tokens",
        default=2048,
    )
    hta_similarity_threshold = fields.Float(
        string="Ngưỡng tương đồng",
        config_parameter=PREFIX + "similarity_threshold",
        default=0.62,
    )

    @api.constrains("hta_rate_limit_per_user_hour", "hta_temperature", "hta_max_output_tokens",
                    "hta_similarity_threshold", "hta_provider", "hta_model")
    def _check_hta_values(self):
        for rec in self:
            if rec.hta_rate_limit_per_user_hour < 1:
                raise ValidationError("Số lượt hỏi mỗi giờ phải từ 1 trở lên. Muốn ngừng trợ lý, hãy tắt ô bật trợ lý.")
            if not 0.0 <= rec.hta_temperature <= 1.0:
                raise ValidationError("Temperature phải nằm trong khoảng 0,0 đến 1,0.")
            if rec.hta_max_output_tokens < 1:
                raise ValidationError("Số token đầu ra tối đa phải lớn hơn 0.")
            if not 0.0 <= rec.hta_similarity_threshold <= 1.0:
                raise ValidationError("Ngưỡng tương đồng phải nằm trong khoảng 0,0 đến 1,0.")
            if rec.hta_provider and rec.hta_model and not rec.hta_model.startswith(MODEL_PREFIX[rec.hta_provider]):
                raise ValidationError("Mô hình trợ lý không thuộc nhà cung cấp AI đã chọn.")

    @api.model
    def get_values(self):
        res = super().get_values()
        params = self.env["ir.config_parameter"].sudo()
        res.update(
            hta_assistant_enabled=params.get_param(PARAM_ENABLED, "True") != "False",
            hta_api_key_input=False,
            hta_api_key_set=bool(params.get_param(PARAM_API_KEY)),
        )
        # Giá trị lạ (đặt tay, bản cũ) làm hỏng việc lưu cả trang Settings của Odoo, nên quay về mặc định.
        for name, key in (("hta_provider", PARAM_PROVIDER), ("hta_model", PARAM_MODEL)):
            field = self._fields[name]
            stored = params.get_param(key)
            if stored and stored not in dict(field.selection):
                res[name] = field.default(self)
        return res

    def set_values(self):
        super().set_values()
        params = self.env["ir.config_parameter"].sudo()
        params.set_param(PARAM_ENABLED, str(self.hta_assistant_enabled))
        key = (self.hta_api_key_input or "").strip()
        if key:
            params.set_param(PARAM_API_KEY, key)
            # Bản ghi tạm còn nằm trong cơ sở dữ liệu tới khi Odoo dọn, không để khóa sót ở đó.
            self.hta_api_key_input = False
