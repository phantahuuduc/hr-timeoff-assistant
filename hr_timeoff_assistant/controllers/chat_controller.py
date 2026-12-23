"""HTA-10: endpoint ``chat/send`` và ``chat/history`` (SDS 7.1–7.4; REQ-CHAT-02, REQ-CHAT-03).

Controller chỉ làm bốn việc: kiểm tra đầu vào, kiểm tra quyền sở hữu phiên, lưu tin nhắn,
gọi ``Orchestrator``. Không truy vấn ``hr.leave``, không gọi thẳng mô hình (AGENTS.md mục 3).
Mọi thao tác dữ liệu chạy bằng ``request.env`` của người đang đăng nhập; record rule của
HTA-05 là lớp chặn thứ hai sau phép kiểm tra ``user_id`` ở đây.

Phản hồi luôn theo khuôn SDS 7.2: ``{"status": "ok", "data": {...}}`` hoặc
``{"status": "error", "error": {"code": ..., "message": <câu tiếng Việt>}}``. Không bao giờ
trả traceback, tên model hay khóa API (NFR-14, REQ-SEC-05).
Câu báo lỗi nhà cung cấp do ``services/fallback.py`` chọn theo nhánh đang chạy (HTA-13); lỗi
lập trình bất ngờ ở mọi đoạn của endpoint được ``_run`` bắt, trả ``INTERNAL_ERROR``, để Odoo không
gửi traceback về trình duyệt.

Các endpoint ``chat/confirm``, ``chat/cancel``, ``chat/withdraw`` thêm vào lớp này ở HTA-24,
HTA-25 (Tín), dùng lại ``_ok``, ``_error`` và ``_own_conversation``.
"""

import logging
import os
from datetime import datetime

import pytz
from odoo import fields, http
from odoo.http import request
from odoo.service.model import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..services.fallback import internal_reply, provider_reply
from ..services.llm_client import LlmError, create_llm_client
from ..services.log_service import LogService
from ..services.orchestrator import Orchestrator
from ..services.tool_loop import ToolLoop
from ..services.tools import registry

_logger = logging.getLogger(__name__)

MAX_MESSAGE_CHARS = 2000  # SDS 7.3
HISTORY_LIMIT = 50  # REQ-CHAT-03

# Tên tham số cấu hình. HTA-07 (trang Settings) ghi vào đúng hai khóa này.
PARAM_PROVIDER = "hr_timeoff_assistant.ai_provider"
PARAM_API_KEY = "hr_timeoff_assistant.api_key"
# Biến môi trường (tệp .env) được ưu tiên hơn Settings, như .env.example đã ghi.
PROVIDER_KEY_ENV = {"openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY"}

ERROR_MESSAGES = {
    "EMPTY_MESSAGE": "Anh/chị chưa nhập nội dung câu hỏi.",
    "MESSAGE_TOO_LONG": "Câu hỏi dài hơn 2.000 ký tự. Anh/chị vui lòng rút gọn rồi gửi lại.",
    # Cố ý không phân biệt "không tồn tại" với "không phải của bạn" (SDS 7.4.2).
    "FORBIDDEN": "Không mở được phiên hội thoại này.",
    # Câu cho lỗi nhà cung cấp do services/fallback.py chọn theo nhánh (HTA-13); dòng dưới chỉ
    # là câu mặc định khi một mã lạ lọt tới _error.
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


def _local_now(user):
    return datetime.now(pytz.timezone(user.tz or "UTC"))


def _today_start_utc(user):
    """0 giờ hôm nay theo múi giờ của người dùng, đổi sang UTC để so với trường Datetime."""
    local_midnight = _local_now(user).replace(hour=0, minute=0, second=0, microsecond=0)
    return local_midnight.astimezone(pytz.utc).replace(tzinfo=None)


class ChatController(http.Controller):

    @http.route("/hr_timeoff_assistant/chat/send", type="jsonrpc", auth="user", methods=["POST"])
    def send(self, message=None, conversation_id=None, **kwargs):
        return self._run("chat/send", self._send, message, conversation_id)

    @http.route("/hr_timeoff_assistant/chat/history", type="jsonrpc", auth="user", methods=["POST"])
    def history(self, conversation_id=None, limit=HISTORY_LIMIT, **kwargs):
        return self._run("chat/history", self._history, conversation_id, limit)

    def _run(self, endpoint, handler, *args):
        """Chạy một endpoint; lỗi bất ngờ ở BẤT KỲ đoạn nào cũng không đưa traceback về trình duyệt.

        Odoo 19 gửi nguyên traceback trong khóa "debug" của JSON-RPC khi controller ném lỗi
        (``odoo/http.py``, ``serialize_exception``), trái NFR-14. Endpoint mới của HTA-24, HTA-25
        gọi qua đây.

        Handler chạy trong savepoint (góp ý của Đô ở PR #39): lỗi giữa chừng thì mọi thứ handler đã
        ghi đều bị hoàn tác, người dùng thấy lỗi thì đúng là chưa có gì được lưu. Với ``chat/confirm``
        (HTA-24) điều này tránh cảnh đơn đã tạo mà người dùng tưởng lỗi rồi tạo lại. Savepoint cũng
        đưa cursor về trạng thái dùng được sau lỗi SQL, nên lỗi cơ sở dữ liệu cũng trả câu dự phòng.
        Riêng xung đột ghi đồng thời thì ném lên để Odoo tự chạy lại cả yêu cầu
        (``odoo/service/model.py``, ``retrying``).
        """
        try:
            with request.env.cr.savepoint():
                return handler(*args)
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            raise
        except Exception:
            _logger.exception("%s: lỗi không lường trước", endpoint)
            code, reply = internal_reply()
            return _error(code, message=reply)

    def _send(self, message, conversation_id):
        env = request.env
        if not isinstance(message, str) or not message.strip():
            return _error("EMPTY_MESSAGE")
        text = message.strip()
        if len(text) > MAX_MESSAGE_CHARS:
            return _error("MESSAGE_TOO_LONG")

        Conversation = env["hr.timeoff.assistant.conversation"]
        if conversation_id:
            conversation = self._own_conversation(conversation_id)
            if not conversation:
                return _error("FORBIDDEN")
        else:
            conversation = Conversation.create({})  # user_id mặc định là người đang đăng nhập

        Message = env["hr.timeoff.assistant.message"]
        Message.create({"conversation_id": conversation.id, "role": "user", "content": text})

        try:
            llm = self._llm_client(env)
            # "Hôm nay" theo múi giờ người dùng: 6 giờ sáng ở Việt Nam vẫn là hôm qua theo UTC.
            tools = ToolLoop(llm, registry, env, LogService(env, conversation.id), _local_now(env.user).date())
            result = Orchestrator(llm, tools=tools).handle(text)
        except LlmError as exc:
            branch = getattr(exc, "branch", None)
            # Không ghi nội dung câu hỏi vào log (BR-11), chỉ mã lỗi, nhánh và phiên.
            _logger.warning("chat/send: lỗi nhà cung cấp %s ở phiên %s, nhánh %s",
                            exc.code, conversation.id, branch or "phân loại")
            # Quản trị xem được sự cố trong nhật ký trợ lý (Research 7.2), kể cả lỗi ở bước phân loại.
            if not getattr(exc, "logged", False):
                LogService(env, conversation.id).record(
                    "provider_error", branch or "classify", error_code=exc.code)
            code, reply = provider_reply(exc, branch)
            # Trả kèm conversation_id: tin nhắn người dùng đã lưu, giao diện giữ được phiên.
            return _error(code, message=reply, conversation_id=conversation.id)

        reply = Message.create({
            "conversation_id": conversation.id,
            "role": "assistant",
            "content": result["answer"],
            "intent": result["intent"],
            "confidence": result["confidence"],
            "latency_ms": result["classify_ms"],
            "tool_calls": result["tool_calls"] or False,
            "token_in": result["token_in"],
            "token_out": result["token_out"],
        })
        return _ok({
            "message_id": reply.id,
            "conversation_id": conversation.id,
            "answer": result["answer"],
            "citations": result["citations"],
            "pending_action": result["pending_action"],
            "intent": result["intent"],
        })

    def _history(self, conversation_id, limit):
        env = request.env
        if conversation_id:
            conversation = self._own_conversation(conversation_id)
            if not conversation:
                return _error("FORBIDDEN")
        else:
            # REQ-CHAT-03: mở lại panel trong ngày thì khôi phục phiên gần nhất; sang ngày mới thì không.
            conversation = env["hr.timeoff.assistant.conversation"].search([
                ("user_id", "=", env.uid),
                ("state", "=", "open"),
                ("last_activity", ">=", _today_start_utc(env.user)),
            ], order="last_activity desc, id desc", limit=1)
            if not conversation:
                return _ok({"conversation_id": None, "messages": []})

        limit = _as_id(limit) or HISTORY_LIMIT
        limit = min(limit, HISTORY_LIMIT)
        messages = env["hr.timeoff.assistant.message"].search(
            [("conversation_id", "=", conversation.id)], order="create_date desc, id desc", limit=limit)
        return _ok({
            "conversation_id": conversation.id,
            "messages": [{
                "id": m.id,
                "role": m.role,
                "body": m.content,
                "citations": [],  # HTA-15/16 điền khi có model chunk
                "intent": m.intent or None,
                "created_at": fields.Datetime.to_string(m.create_date),
            } for m in reversed(messages)],
        })

    # --- dùng chung cho các endpoint của trợ lý ---------------------------

    def _own_conversation(self, conversation_id):
        """Phiên của chính người gọi, hoặc recordset rỗng.

        Lọc thêm ``user_id`` dù đã có record rule: nhóm quản trị có rule đọc toàn bộ hội thoại
        (HTA-05), nhưng không được gửi tin hay xem lịch sử phiên người khác qua widget."""
        cid = _as_id(conversation_id)
        if not cid:
            return request.env["hr.timeoff.assistant.conversation"]
        return request.env["hr.timeoff.assistant.conversation"].search(
            [("id", "=", cid), ("user_id", "=", request.env.uid)], limit=1)

    def _llm_client(self, env):
        """Tạo LlmClient theo cấu hình. Test thay hàm này bằng FakeLlmClient.

        ``sudo()`` chỉ để đọc ``ir.config_parameter`` — cấu hình chung, không phải dữ liệu
        cá nhân (SDS 7.1). Thiếu cấu hình thì ``create_llm_client`` ném LlmNotConfigured."""
        params = env["ir.config_parameter"].sudo()
        provider = (os.environ.get("AI_PROVIDER") or params.get_param(PARAM_PROVIDER) or "").strip().lower()
        key_env = PROVIDER_KEY_ENV.get(provider)
        api_key = (os.environ.get(key_env) if key_env else None) or params.get_param(PARAM_API_KEY) or None
        return create_llm_client(provider, api_key=api_key)
