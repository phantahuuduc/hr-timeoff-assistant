"""Nơi duy nhất lắp cổng với bộ chuyển đổi. Controller, cron và nút trên form đều gọi qua đây
(DEC-14, SDS 2.1.3)."""

from __future__ import annotations

import logging
import os
from typing import Callable

from .adapters.chroma_index import ChromaKnowledgeIndex
from .adapters.docx_ingestion import (
    DocumentExtractionError,
    DocumentValidationError,
    extract_docx_blocks,
    extract_docx_text,
    validate_policy_file,
)
from .adapters.llm_factory import create_llm_client
from .adapters.local_embedding import DEFAULT_URL, LocalEmbedder
from .adapters.odoo_approvals import OdooApprovals
from .adapters.odoo_call_log import OdooCallLog
from .adapters.odoo_conversation import OdooConversationStore
from .adapters.odoo_drafts import OdooDraftStore
from .adapters.odoo_leave import OdooLeave
from .adapters.odoo_leave_writer import OdooLeaveWriter
from .adapters.odoo_session import OdooSession
from .adapters.odoo_usage import OdooUsageMeter
from .adapters.openai_llm import OpenAIClient
from .application.approval_summary import (
    ApprovalSummary,
    format_approval_summary_html,
    summary_as_dict,
)
from .application.chat_service import ChatService
from .application.connection_test import ConnectionTestResult, test_llm_connection
from .application.embedding_service import EmbeddingService
from .application.error_log import describe_error
from .application.indexing_service import IndexingError, IndexingService, explain
from .application.leave_service import LeaveRequestService
from .application.orchestrator import Orchestrator
from .application.prompt_builder import forbidden_keys
from .application.rag_service import RagService
from .application.rate_limiter import ChatLimits
from .application.tool_loop import ToolLoop
from .application.tool_registry import ToolContext, ToolRegistry
from .application.tools import registry as default_registry
from .domain import model_settings
from .domain.policy_versions import PolicyVersion, in_force, superseded, upcoming
from .domain.team_absence_warning import DEFAULT_PERCENT, warning_html, warning_text
from .ports.knowledge import KnowledgeError, KnowledgeIndex, PolicyShelf, PolicySource
from .ports.llm import LlmClient, LlmNotConfigured

__all__ = [
    "ApprovalSummary",
    "ConnectionTestResult",
    "DocumentExtractionError",
    "DocumentValidationError",
    "IndexingError",
    "KnowledgeError",
    "PolicyShelf",
    "PolicySource",
    "PolicyVersion",
    "approval_summary_dict",
    "chat_service",
    "compute_approval_summary",
    "embedding_service",
    "extract_docx_blocks",
    "extract_docx_text",
    "in_force",
    "indexing_service",
    "knowledge_index",
    "llm_options",
    "leave_request_service",
    "post_approval_summary",
    "post_team_absence_warning",
    "recommended_similarity_threshold",
    "similarity_threshold",
    "similarity_threshold_param",
    "superseded",
    "team_absence_warning",
    "test_connection",
    "tool_context",
    "upcoming",
    "validate_policy_file",
]

_logger = logging.getLogger(__name__)


def tool_context(env, conversation_id: int | None = None) -> ToolContext:
    return ToolContext(session=OdooSession(env), leave=OdooLeave(env), approvals=OdooApprovals(env),
                       drafts=OdooDraftStore(env, conversation_id))


def chat_service(env, llm_factory: Callable[[], LlmClient], registry: ToolRegistry = default_registry,
                 limits: ChatLimits = ChatLimits(), extra_forbidden_keys: str | None = None) -> ChatService:
    """``extra_forbidden_keys``: khóa cấm quản trị khai thêm, xem ``prompt_builder.forbidden_keys``."""
    forbidden = forbidden_keys(extra_forbidden_keys)

    def assistant_for(conversation_id: int) -> Orchestrator:
        llm = llm_factory()
        rag = RagService(
            llm,
            lambda: embedding_service(env),
            knowledge_index(env),
            lambda: env["hr.timeoff.assistant.document"].get_retrievable_documents().ids,
            min_score=similarity_threshold(env),
            shelf=env["hr.timeoff.assistant.document"].policy_shelf,
        )
        context = tool_context(env, conversation_id)
        return Orchestrator(
            llm,
            tools=ToolLoop(llm, registry, context, OdooCallLog(env, conversation_id), forbidden),
            rag=rag,
            people=context.session.people,
        )

    def call_log_for(conversation_id: int | None) -> OdooCallLog:
        return OdooCallLog(env, conversation_id)

    return ChatService(OdooConversationStore(env), assistant_for, call_log_for,
                       OdooUsageMeter(env), limits, leave_request_service(env).waiting_card)


def leave_request_service(env) -> LeaveRequestService:
    """Gửi, hủy bản nháp hoặc rút đơn khi người dùng bấm nút trên thẻ (HTA-24, HTA-25). Không cần cấu hình AI."""
    return LeaveRequestService(
        OdooSession(env), OdooDraftStore(env), OdooLeave(env), OdooLeaveWriter(env),
        OdooConversationStore(env),
        log_for=lambda conversation_id: OdooCallLog(env, conversation_id),
        post_summary=lambda leave_id: post_approval_summary(env["hr.leave"].browse(leave_id)))


# --- tham số trả lời ở trang Settings (HTA-78, SDS 5.1, 5.3.3) ----------------


# Biến môi trường đổi mô hình trả lời của từng bên; có đặt thì được ưu tiên hơn Settings (SDS 10.3).
MODEL_ENV = {"deepseek": "DEEPSEEK_MODEL", "openai": "OPENAI_MODEL_GENERATE"}


def _model_option(provider: str, model: str) -> dict:
    """Tham số chọn mô hình **trả lời** của từng lớp cài đặt. OpenAI phân loại ý định bằng mô hình riêng."""
    if not model:
        return {}
    return {"deepseek": {"model": model}, "openai": {"models": {"generate": model}}}.get(provider, {})


def llm_options(env, provider: str) -> dict:
    """Mô hình, temperature và số token ở trang Settings, dạng tham số cho ``create_llm_client``.

    ``provider`` là bên đang thật sự được gọi. ``AI_PROVIDER`` có thể khác bên chọn ở Settings, khi đó mô hình
    đã lưu là của bên kia nên bỏ qua. Bước phân loại ý định không nhận các giá trị này."""
    from ..models.res_config_settings import PARAM_MAX_TOKENS, PARAM_MODEL, PARAM_TEMPERATURE, valid_model

    if provider not in MODEL_ENV:
        return {}
    # sudo() chỉ để đọc cấu hình chung, không phải dữ liệu cá nhân (SDS 7.1).
    params = env["ir.config_parameter"].sudo()
    options = {"max_output_tokens": model_settings.max_output_tokens(params.get_param(PARAM_MAX_TOKENS))}
    # Không gửi cho OpenAI: tài liệu của họ ghi có mô hình báo lỗi 400 khi nhận temperature lúc đang suy luận,
    # không nói rõ gpt-6.2-sol, mà mô hình này không cho tắt suy luận. Nhóm chưa có khóa để thử; gửi mà sai thì
    # hỏng mọi câu trả lời.
    if provider == "deepseek":
        options["temperature"] = model_settings.temperature(params.get_param(PARAM_TEMPERATURE))
    if not os.environ.get(MODEL_ENV[provider]):
        options.update(_model_option(provider, valid_model(provider, params.get_param(PARAM_MODEL))))
    return options


# Ngưỡng chỉ có nghĩa với mô hình đã đo ra nó (DEC-18), nên mỗi nhà cung cấp embedding lưu một ngưỡng riêng.
# Dùng chung một số thì đổi EMBED_PROVIDER là hoặc không chặn được câu nào, hoặc từ chối mọi câu.
EMBEDDERS = {"local": LocalEmbedder, "openai": OpenAIClient}


def similarity_threshold_param() -> str:
    from ..models.res_config_settings import PREFIX

    return f"{PREFIX}similarity_threshold_{_embed_provider()}"


def recommended_similarity_threshold() -> float:
    """Ngưỡng đo được cho mô hình embedding đang dùng. Gõ sai ``EMBED_PROVIDER`` thì lấy theo mặc định, để
    trang Settings vẫn mở được; lỗi cấu hình do ``embedding_service`` báo."""
    return EMBEDDERS.get(_embed_provider(), LocalEmbedder).min_score


def similarity_threshold(env) -> float:
    raw = env["ir.config_parameter"].sudo().get_param(similarity_threshold_param())
    value = model_settings.number_in_range(raw, 0.0, 1.0)
    return recommended_similarity_threshold() if value is None else value


# --- kho tri thức (HTA-15) ---------------------------------------------------


# Tên phần kho dành cho từng nhà cung cấp embedding. Đổi nhà cung cấp là sang phần kho khác, còn trống, nên
# phải lập chỉ mục lại tài liệu; đổi về thì phần kho cũ vẫn còn.
EMBED_SPACES = {"local": "e5small", "openai": "policy"}


def _embed_provider() -> str:
    """``local`` (mặc định, DEC-18): mô hình chạy trong Docker, không cần khóa. ``openai``: cần khóa OpenAI."""
    return (os.environ.get("EMBED_PROVIDER") or "local").strip().lower()


def knowledge_index(env) -> KnowledgeIndex:
    """Mỗi cơ sở dữ liệu Odoo một collection riêng (REQ-RAG-02). Chưa nối mạng cho tới lời gọi đầu tiên."""
    # Gõ sai EMBED_PROVIDER thì embedding_service báo lỗi; ở đây không ném, để vẫn xóa được tài liệu.
    space = EMBED_SPACES.get(_embed_provider(), "policy")
    return ChromaKnowledgeIndex(env.cr.dbname, host=os.environ.get("CHROMA_HOST") or "chroma",
                                port=int(os.environ.get("CHROMA_PORT") or 8000), space=space)


def embedding_service(env) -> EmbeddingService:
    """Nhà cung cấp embedding không phụ thuộc phần chat (DEC-18). Chưa nối mạng cho tới lời gọi đầu tiên.

    Chọn ``openai`` mà chưa có khóa thì ném ``LlmNotConfigured``. Biến môi trường được ưu tiên, sau đó tới khóa
    OpenAI lưu ở trang Settings (HTA-07)."""
    provider = _embed_provider()
    if provider not in EMBED_SPACES:
        raise LlmNotConfigured("EMBED_PROVIDER chỉ nhận local hoặc openai (DEC-18).")
    if provider == "local":
        return EmbeddingService(LocalEmbedder(os.environ.get("EMBED_URL") or DEFAULT_URL))
    # Import ở đây vì models/assistant_document.py import tệp này.
    from ..models.res_config_settings import KEY_PARAMS

    # sudo() chỉ để đọc cấu hình chung, không phải dữ liệu cá nhân (SDS 7.1).
    key = os.environ.get("OPENAI_API_KEY") or env["ir.config_parameter"].sudo().get_param(KEY_PARAMS["openai"])
    return EmbeddingService(create_llm_client("openai", api_key=key or None))


def indexing_service(env) -> IndexingService:
    try:
        return IndexingService(embedding_service(env), knowledge_index(env))
    except LlmNotConfigured as exc:
        raise IndexingError(explain(exc), store_untouched=True) from exc


# --- tóm tắt ngữ cảnh duyệt đơn (HTA-27, dùng lại cho HTA-76) ----------------


def compute_approval_summary(leave, *, as_of=None) -> ApprovalSummary:
    """Tính 4 chỉ số ngữ cảnh của đơn nghỉ qua ``ApprovalPort`` (không ``sudo()``)."""
    leave.ensure_one()
    return OdooApprovals(leave.env).summary(leave.id, as_of=as_of)


def post_approval_summary(leave, *, as_of=None) -> bool:
    """Đăng ghi chú tóm tắt 4 chỉ số lên chatter khi đơn đang ở ``confirm`` (idempotent)."""
    leave.ensure_one()
    if leave.state != "confirm":
        return False
    approvals = OdooApprovals(leave.env)
    summary = approvals.summary(leave.id, as_of=as_of)
    return approvals.post_summary(leave.id, format_approval_summary_html(summary))


def approval_summary_dict(leave, *, as_of=None) -> dict:
    """Dict 4 chỉ số dùng cho công cụ ``summarize_leave_request`` (HTA-76)."""
    return summary_as_dict(compute_approval_summary(leave, as_of=as_of))


# --- kiểm tra kết nối từ trang cài đặt (HTA-79) -----------------------------


def test_connection(
    provider: str | None,
    *,
    api_key: str | None = None,
    model_name: str = "",
    llm_factory: Callable[[], LlmClient] | None = None,
) -> ConnectionTestResult:
    """Chạy kiểm tra kết nối qua ``LlmClient``. Test có thể truyền ``llm_factory`` trả ``FakeLlmClient``."""
    if llm_factory is not None:
        return test_llm_connection(llm_factory, model_name=model_name)

    def _build_client() -> LlmClient:
        name = (provider or "").strip().lower()
        return create_llm_client(name, api_key=api_key or None, **_model_option(name, model_name))

    return test_llm_connection(_build_client, model_name=model_name)


# --- cảnh báo nhiều người cùng phòng nghỉ (HTA-74, SDS 3.3.8) -----------------


def _team_absence_percent(env) -> int:
    """Ngưỡng ở trang Settings. Tham số bị sửa tay thành giá trị lạ thì dùng mặc định."""
    from ..models.res_config_settings import PARAM_TEAM_ABSENCE

    # sudo() chỉ để đọc cấu hình chung, không phải dữ liệu cá nhân (SDS 7.1).
    raw = env["ir.config_parameter"].sudo().get_param(PARAM_TEAM_ABSENCE)
    try:
        percent = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_PERCENT
    return percent if 1 <= percent <= 100 else DEFAULT_PERCENT


def team_absence_warning(leave) -> str:
    """Câu cảnh báo tính theo dữ liệu lúc này; chuỗi rỗng khi chưa vượt ngưỡng."""
    leave.ensure_one()
    return warning_text(OdooApprovals(leave.env).team_load(leave.id), _team_absence_percent(leave.env))


def post_team_absence_warning(leave) -> bool:
    """Báo quản lý qua chatter nếu đơn làm phòng ban vượt ngưỡng.

    Cảnh báo không được chặn việc tạo đơn (REQ-LEAVE-05): hỏng ở đây thì chỉ mất cảnh báo, đơn vẫn lưu."""
    try:
        with leave.env.cr.savepoint():
            text = team_absence_warning(leave)
            return bool(text) and OdooApprovals(leave.env).post_team_warning(leave.id, warning_html(text))
    except Exception as exc:
        _logger.error("Không đăng được cảnh báo nhiều người nghỉ cho đơn %s\n%s", leave.id, describe_error(exc))
        return False
