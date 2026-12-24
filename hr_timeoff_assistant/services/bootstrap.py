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
from .adapters.odoo_call_log import OdooCallLog
from .adapters.odoo_conversation import OdooConversationStore
from .adapters.odoo_leave import OdooLeave
from .adapters.odoo_session import OdooSession
from .application.chat_service import ChatService
from .application.embedding_service import EmbeddingService
from .application.indexing_service import IndexingError, IndexingService, explain
from .application.orchestrator import Orchestrator
from .application.prompt_builder import forbidden_keys
from .application.rag_service import RagService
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
    "embedding_service",
    "extract_docx_blocks",
    "extract_docx_text",
    "indexing_service",
    "knowledge_index",
    "tool_context",
    "validate_policy_file",
]


def tool_context(env) -> ToolContext:
    return ToolContext(session=OdooSession(env), leave=OdooLeave(env))


def chat_service(env, llm_factory: Callable[[], LlmClient], registry: ToolRegistry = default_registry,
                 extra_forbidden_keys: str | None = None) -> ChatService:
    """``extra_forbidden_keys``: khóa cấm quản trị khai thêm, xem ``prompt_builder.forbidden_keys``."""
    forbidden = forbidden_keys(extra_forbidden_keys)

    def assistant_for(conversation_id: int) -> Orchestrator:
        llm = llm_factory()
        rag = RagService(
            llm,
            lambda: embedding_service(env),
            knowledge_index(env),
            lambda: env["hr.timeoff.assistant.document"].get_retrievable_documents().ids,
        )
        return Orchestrator(
            llm,
            tools=ToolLoop(llm, registry, tool_context(env), OdooCallLog(env, conversation_id), forbidden),
            rag=rag,
        )

    def call_log_for(conversation_id: int) -> OdooCallLog:
        return OdooCallLog(env, conversation_id)

    return ChatService(OdooConversationStore(env), assistant_for, call_log_for)


# --- kho tri thức (HTA-15) ---------------------------------------------------


def knowledge_index(env) -> KnowledgeIndex:
    """Mỗi cơ sở dữ liệu Odoo một collection riêng (REQ-RAG-02). Chưa nối mạng cho tới lời gọi đầu tiên."""
    return ChromaKnowledgeIndex(env.cr.dbname, host=os.environ.get("CHROMA_HOST") or "chroma",
                                port=int(os.environ.get("CHROMA_PORT") or 8000))


def embedding_service(env) -> EmbeddingService:
    """Embedding luôn dùng OpenAI, dù phần chat dùng nhà cung cấp nào (DEC-15). Chưa có khóa thì ném
    ``LlmNotConfigured``. Khóa trong Settings chỉ dùng khi nhà cung cấp chọn ở đó là OpenAI."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        params = env["ir.config_parameter"].sudo()  # chỉ đọc cấu hình chung, không phải dữ liệu cá nhân (SDS 7.1)
        if params.get_param("hr_timeoff_assistant.ai_provider") == "openai":
            key = params.get_param("hr_timeoff_assistant.api_key")
    return EmbeddingService(create_llm_client("openai", api_key=key or None))


def indexing_service(env) -> IndexingService:
    try:
        return IndexingService(embedding_service(env), knowledge_index(env))
    except LlmNotConfigured as exc:
        raise IndexingError(explain(exc)) from exc
