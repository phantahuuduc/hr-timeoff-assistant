"""Nơi duy nhất lắp cổng với bộ chuyển đổi. Controller, cron và nút trên form đều gọi qua đây
(DEC-14, SDS 2.1.3)."""

from __future__ import annotations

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
from .adapters.odoo_approval_summary import compute_approval_metrics, post_chatter_summary
from .adapters.odoo_call_log import OdooCallLog
from .adapters.odoo_conversation import OdooConversationStore
from .adapters.odoo_drafts import OdooDraftStore
from .adapters.odoo_leave import OdooLeave
from .adapters.odoo_session import OdooSession
from .adapters.odoo_usage import OdooUsageMeter
from .application.approval_summary import (
    ApprovalSummary,
    format_approval_summary_html,
    summary_as_dict,
)
from .application.chat_service import ChatService
from .application.embedding_service import EmbeddingService
from .application.indexing_service import IndexingError, IndexingService, explain
from .application.orchestrator import Orchestrator
from .application.prompt_builder import forbidden_keys
from .application.rate_limiter import ChatLimits
from .application.tool_loop import ToolLoop
from .application.tool_registry import ToolContext, ToolRegistry
from .application.tools import registry as default_registry
from .ports.knowledge import KnowledgeError, KnowledgeIndex, PolicySource
from .ports.llm import LlmClient, LlmNotConfigured

__all__ = [
    "DocumentExtractionError",
    "DocumentValidationError",
    "IndexingError",
    "KnowledgeError",
    "PolicySource",
    "chat_service",
    "compute_approval_summary",
    "embedding_service",
    "extract_docx_blocks",
    "extract_docx_text",
    "indexing_service",
    "knowledge_index",
    "post_approval_summary",
    "tool_context",
    "validate_policy_file",
]


def tool_context(env, conversation_id: int | None = None) -> ToolContext:
    return ToolContext(session=OdooSession(env), leave=OdooLeave(env), drafts=OdooDraftStore(env, conversation_id))


def chat_service(env, llm_factory: Callable[[], LlmClient], registry: ToolRegistry = default_registry,
                 limits: ChatLimits = ChatLimits(), extra_forbidden_keys: str | None = None) -> ChatService:
    """``extra_forbidden_keys``: khóa cấm quản trị khai thêm, xem ``prompt_builder.forbidden_keys``."""
    forbidden = forbidden_keys(extra_forbidden_keys)

    def assistant_for(conversation_id: int) -> Orchestrator:
        llm = llm_factory()
        return Orchestrator(llm, tools=ToolLoop(
            llm, registry, tool_context(env, conversation_id), OdooCallLog(env, conversation_id), forbidden))

    def call_log_for(conversation_id: int | None) -> OdooCallLog:
        return OdooCallLog(env, conversation_id)

    return ChatService(OdooConversationStore(env), assistant_for, call_log_for,
                       OdooUsageMeter(env), limits)


# --- kho tri thức (HTA-15) ---------------------------------------------------


def knowledge_index(env) -> KnowledgeIndex:
    """Mỗi cơ sở dữ liệu Odoo một collection riêng (REQ-RAG-02). Chưa nối mạng cho tới lời gọi đầu tiên."""
    return ChromaKnowledgeIndex(env.cr.dbname, host=os.environ.get("CHROMA_HOST") or "chroma",
                                port=int(os.environ.get("CHROMA_PORT") or 8000))


def embedding_service(env) -> EmbeddingService:
    """Embedding luôn dùng OpenAI, dù phần chat dùng nhà cung cấp nào (DEC-15). Chưa có khóa thì ném
    ``LlmNotConfigured``. Biến môi trường được ưu tiên, sau đó tới khóa OpenAI lưu ở trang Settings (HTA-07)."""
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
    """Tính 4 chỉ số ngữ cảnh của đơn nghỉ bằng ORM (không ``sudo()``)."""
    return ApprovalSummary(**compute_approval_metrics(leave, as_of=as_of))


def post_approval_summary(leave, *, as_of=None) -> bool:
    """Đăng ghi chú tóm tắt 4 chỉ số lên chatter khi đơn đang ở ``confirm`` (idempotent)."""
    if leave.state != "confirm":
        return False
    summary = compute_approval_summary(leave, as_of=as_of)
    return post_chatter_summary(leave, format_approval_summary_html(summary))


def approval_summary_dict(leave, *, as_of=None) -> dict:
    """Dict 4 chỉ số dùng cho công cụ ``summarize_leave_request`` (HTA-76)."""
    return summary_as_dict(compute_approval_summary(leave, as_of=as_of))
