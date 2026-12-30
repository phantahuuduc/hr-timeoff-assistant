"""HTA-10, HTA-24: endpoint ``chat/send``, ``chat/history``, ``chat/confirm``, ``chat/cancel``
(SDS 7.1–7.4; REQ-CHAT-02, REQ-CHAT-03, REQ-FUNC-05).

Controller chỉ làm bốn việc: kiểm tra đầu vào, kiểm tra quyền sở hữu phiên, lưu tin nhắn,
gọi ``Orchestrator``. Không truy vấn ``hr.leave``, không gọi thẳng mô hình (AGENTS.md mục 3).
Mọi thao tác dữ liệu chạy bằng ``request.env`` của người đang đăng nhập; record rule của
HTA-05 là lớp chặn thứ hai sau phép kiểm tra ``user_id`` ở đây.

Phản hồi luôn theo khuôn SDS 7.2: ``{"status": "ok", "data": {...}}`` hoặc
``{"status": "error", "error": {"code": ..., "message": <câu tiếng Việt>}}``. Không bao giờ
trả traceback, tên model hay khóa API (NFR-14, REQ-SEC-05). HTA-13: câu báo lỗi nhà cung cấp do
``services/application/fallback.py`` chọn theo nhánh; lỗi bất ngờ ở mọi đoạn của endpoint được
``_run`` bắt, hoàn tác và trả ``INTERNAL_ERROR``.

HTA-24: ``chat/confirm`` và ``chat/cancel`` gọi ``LeaveRequestService``, chỉ nhận ``draft_id``. HTA-25:
``chat/withdraw`` cũng gọi lớp này, chỉ nhận ``leave_id``.

HTA-07: ``config/public`` và việc đọc công tắc, hạn mức lượt hỏi từ Settings (REQ-CORE-02, REQ-CORE-05).
"""

import logging
import os

from odoo import http
from odoo.http import request
from odoo.service.model import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..models.res_config_settings import (
    DEFAULT_RATE_LIMIT,
    KEY_PARAMS,
    PARAM_ENABLED,
    PARAM_PROVIDER,
    PARAM_RATE_LIMIT,
)
from ..services import bootstrap
from ..services.adapters.llm_factory import LlmNotConfigured, create_llm_client
from ..services.application.chat_service import ChatError
from ..services.application.error_log import describe_error
from ..services.application.fallback import internal_reply
from ..services.application.rate_limiter import ChatLimits
from ..services.application.tools import registry

_logger = logging.getLogger(__name__)

# HTA-28: khóa cấm gửi cho AI, khai thêm ngoài danh sách mặc định, cách nhau bằng dấu phẩy.
PARAM_FORBIDDEN_KEYS = "hr_timeoff_assistant.forbidden_keys"
# Biến môi trường (tệp .env) được ưu tiên hơn Settings, như .env.example đã ghi.
PROVIDER_KEY_ENV = {"openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}

ERROR_MESSAGES = {
    "EMPTY_MESSAGE": "Anh/chị chưa nhập nội dung câu hỏi.",
    "MESSAGE_TOO_LONG": "Câu hỏi dài hơn 2.000 ký tự. Anh/chị vui lòng rút gọn rồi gửi lại.",
    # Cố ý không phân biệt "không tồn tại" với "không phải của bạn" (SDS 7.4.2).
    "FORBIDDEN": "Không mở được phiên hội thoại này.",
    "ASSISTANT_DISABLED": "Trợ lý đang tạm tắt. Anh/chị có thể xem số dư và tạo đơn ở mục Time Off của Odoo.",
    "PROVIDER_NOT_CONFIGURED": "Trợ lý chưa được cấu hình. Anh/chị vui lòng liên hệ quản trị viên.",
    "PROVIDER_TIMEOUT": "Trợ lý đang phản hồi chậm. Anh/chị vui lòng thử lại sau ít phút.",
    "PROVIDER_RATE_LIMITED": "Trợ lý đang quá tải. Anh/chị vui lòng thử lại sau ít phút.",
    "PROVIDER_ERROR": "Trợ lý tạm thời gặp sự cố. Anh/chị vui lòng thử lại sau.",
}


def _ok(data):
    return {"status": "ok", "data": data}


def _error(code, message=None, **extra):
    error = {"code": code, "message": message or ERROR_MESSAGES.get(code, ERROR_MESSAGES["PROVIDER_ERROR"])}
    error.update(extra)
    return {"status": "error", "error": error}


def _as_id(value):
    """Định danh từ trình duyệt là dữ liệu không tin cậy: chỉ nhận số nguyên dương."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _conversation_arg(value):
    """None là phiên mới; định danh hỏng thành 0, không khớp phiên nào nên bị từ chối."""
    return (_as_id(value) or 0) if value else None


class ChatController(http.Controller):

    @http.route("/hr_timeoff_assistant/chat/send", type="jsonrpc", auth="user", methods=["POST"])
    def send(self, message=None, conversation_id=None, **kwargs):
        return self._run(lambda chat: chat.send(message, _conversation_arg(conversation_id)))

    @http.route("/hr_timeoff_assistant/chat/history", type="jsonrpc", auth="user", methods=["POST"])
    def history(self, conversation_id=None, limit=None, **kwargs):
        return self._run(lambda chat: chat.history(_conversation_arg(conversation_id), _as_id(limit)))

    @http.route("/hr_timeoff_assistant/chat/confirm", type="jsonrpc", auth="user", methods=["POST"])
    def confirm(self, draft_id=None, **kwargs):
        """Nơi duy nhất tạo ``hr.leave``, và chỉ khi người dùng đã bấm nút trên thẻ (BR-02)."""
        return self._run(lambda leaves: leaves.submit(_as_id(draft_id) or 0), bootstrap.leave_request_service)

    @http.route("/hr_timeoff_assistant/chat/cancel", type="jsonrpc", auth="user", methods=["POST"])
    def cancel(self, draft_id=None, **kwargs):
        return self._run(lambda leaves: leaves.cancel(_as_id(draft_id) or 0), bootstrap.leave_request_service)

    @http.route("/hr_timeoff_assistant/chat/withdraw", type="jsonrpc", auth="user", methods=["POST"])
    def withdraw(self, leave_id=None, **kwargs):
        """Nơi duy nhất xóa ``hr.leave``, và chỉ khi người dùng đã bấm **Xác nhận rút** (BR-02)."""
        return self._run(lambda leaves: leaves.withdraw(_as_id(leave_id) or 0), bootstrap.leave_request_service)

    @http.route("/hr_timeoff_assistant/config/public", type="jsonrpc", auth="user", methods=["POST"])
    def public_config(self, **kwargs):
        """Ba cờ cho widget. Không trả khóa, tên mô hình hay tham số nào khác (REQ-SEC-05)."""
        limits = self._limits(request.env)
        try:
            self._llm_client(request.env)
            configured = True
        except LlmNotConfigured:
            configured = False
        return _ok({
            "assistant_enabled": limits.enabled,
            "provider_configured": configured,
            "rate_limit_per_hour": limits.per_hour,
        })

    # --- dùng chung cho các endpoint của trợ lý ---------------------------

    def _run(self, use_case, service_for=None):
        """Chạy một ca sử dụng; lỗi bất ngờ ở bất kỳ đoạn nào cũng không đưa traceback về trình duyệt.

        ``service_for(env)`` dựng lớp ca sử dụng, để trống là ``ChatService``.

        Odoo 19 gửi nguyên traceback trong khóa "debug" của JSON-RPC khi controller ném lỗi
        (``odoo/http.py``, ``serialize_exception``), trái NFR-14. Ca sử dụng chạy trong savepoint:
        lỗi giữa chừng thì mọi thứ đã ghi trong lượt đó bị hoàn tác, người dùng thấy lỗi thì đúng là
        chưa có gì được lưu (với ``chat/confirm`` của HTA-24: không có đơn tạo rồi mà tưởng lỗi).
        ``ChatError`` được bắt BÊN TRONG savepoint: lỗi nhà cung cấp phải giữ tin nhắn người dùng
        đã lưu (SDS 7.4.2), bắt ở ngoài thì savepoint hoàn tác mất tin nhắn đó. Xung đột ghi đồng
        thời thì ném lên để Odoo tự chạy lại cả yêu cầu (``odoo/service/model.py``, ``retrying``).
        """
        env = request.env
        try:
            with env.cr.savepoint():
                service = (service_for or self._chat_service)(env)
                try:
                    return _ok(use_case(service))
                except ChatError as exc:
                    if exc.conversation_id is None:
                        extra = {"retry_after": exc.retry_after} if exc.retry_after else {}
                        return _error(exc.code, exc.message, **extra)
                    # Không ghi nội dung câu hỏi vào log (BR-11), chỉ mã lỗi và phiên.
                    _logger.warning("Trợ lý: lỗi nhà cung cấp %s ở phiên %s", exc.code, exc.conversation_id)
                    return _error(exc.code, exc.message, conversation_id=exc.conversation_id)
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            raise
        except Exception as exc:
            # Không dùng _logger.exception: câu báo lỗi có thể chép lại câu hỏi hoặc họ tên (BR-11).
            _logger.error("Trợ lý: lỗi không lường trước: %s", describe_error(exc))
            code, reply = internal_reply()
            return _error(code, reply)

    def _chat_service(self, env):
        # sudo() chỉ để đọc cấu hình chung, như _llm_client bên dưới.
        forbidden = env["ir.config_parameter"].sudo().get_param(PARAM_FORBIDDEN_KEYS)
        return bootstrap.chat_service(env, lambda: self._llm_client(env), registry,
                                      limits=self._limits(env), extra_forbidden_keys=forbidden or None)

    def _limits(self, env):
        """``sudo()`` chỉ để đọc cấu hình chung (SDS 7.1). Tham số sửa tay bị hỏng thì dùng mặc định."""
        params = env["ir.config_parameter"].sudo()
        per_hour = _as_id(params.get_param(PARAM_RATE_LIMIT)) or DEFAULT_RATE_LIMIT
        return ChatLimits(enabled=params.get_param(PARAM_ENABLED, "True") != "False", per_hour=per_hour)

    def _llm_client(self, env):
        """Tạo LlmClient theo cấu hình. Test thay hàm này bằng FakeLlmClient.

        ``sudo()`` chỉ để đọc ``ir.config_parameter`` — cấu hình chung, không phải dữ liệu
        cá nhân (SDS 7.1). Thiếu cấu hình thì ``create_llm_client`` ném LlmNotConfigured.

        Settings lưu khóa riêng cho từng nhà cung cấp (``KEY_PARAMS``). Chỉ đọc khóa của đúng bên sắp gọi,
        nên khóa OpenAI không bao giờ bị gửi sang DeepSeek (góp ý ở PR #48, #49)."""
        params = env["ir.config_parameter"].sudo()
        provider = (os.environ.get("AI_PROVIDER") or params.get_param(PARAM_PROVIDER) or "").strip().lower()
        key_env = PROVIDER_KEY_ENV.get(provider)
        api_key = os.environ.get(key_env) if key_env else None
        if not api_key and provider in KEY_PARAMS:
            api_key = params.get_param(KEY_PARAMS[provider])
        return create_llm_client(provider, api_key=api_key or None, **bootstrap.llm_options(env, provider))
