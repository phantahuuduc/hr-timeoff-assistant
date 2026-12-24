"""Nơi duy nhất lắp cổng với bộ chuyển đổi. Controller, cron và nút trên form đều gọi qua đây
(DEC-14, SDS 2.1.3)."""

from __future__ import annotations

from typing import Callable

from .adapters.odoo_call_log import OdooCallLog
from .adapters.odoo_conversation import OdooConversationStore
from .adapters.odoo_leave import OdooLeave
from .adapters.odoo_session import OdooSession
from .adapters.odoo_usage import OdooUsageMeter
from .application.chat_service import ChatService
from .application.orchestrator import Orchestrator
from .application.rate_limiter import ChatLimits
from .application.tool_loop import ToolLoop
from .application.tool_registry import ToolContext, ToolRegistry
from .application.tools import registry as default_registry
from .ports.llm import LlmClient


def tool_context(env) -> ToolContext:
    return ToolContext(session=OdooSession(env), leave=OdooLeave(env))


def chat_service(env, llm_factory: Callable[[], LlmClient], registry: ToolRegistry = default_registry,
                 limits: ChatLimits = ChatLimits()) -> ChatService:
    def assistant_for(conversation_id: int) -> Orchestrator:
        llm = llm_factory()
        return Orchestrator(llm, tools=ToolLoop(llm, registry, tool_context(env), OdooCallLog(env, conversation_id)))

    def call_log_for(conversation_id: int | None) -> OdooCallLog:
        return OdooCallLog(env, conversation_id)

    return ChatService(OdooConversationStore(env), assistant_for, call_log_for,
                       OdooUsageMeter(env), limits)
