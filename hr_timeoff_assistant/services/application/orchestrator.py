"""Điều phối một lượt hội thoại (HTA-10, HTA-18; SDS 2.3, 5.4.3, 7.4.1).

Nhận câu hỏi đã làm sạch, phân loại ý định (HTA-12) rồi chọn nhánh trả lời. Tệp này là
lõi Python thuần: không import odoo, không đọc hay ghi cơ sở dữ liệu. Việc lưu tin nhắn
và kiểm tra quyền là của controller (AGENTS.md mục 3).

Trạng thái từng nhánh:

- ``refuse``    (out_of_scope)  → câu từ chối của REQ-INT-03. Đã chạy thật.
- ``knowledge`` (policy_query)  → câu tạm, chờ HTA-16 (RAG, Khiêm) nối vào ``_knowledge``.
- ``tools``     (data_action)   → vòng gọi công cụ ``ToolLoop`` (HTA-18). Khi chưa có công cụ nào
  được đăng ký (chờ HTA-19 trở đi) thì trả câu tạm.

Câu tạm nói thật rằng tính năng đang được xây dựng, KHÔNG gọi
``LlmClient.generate`` để tự bịa câu trả lời không có căn cứ (nguyên tắc 4, BR-04).

Lỗi nhà cung cấp (``LlmError``) được ném tiếp, kèm ``exc.branch`` là nhánh đang chạy, để
``ChatService`` chọn câu dự phòng theo nhánh (HTA-13, ``fallback.py``). Lỗi ở bước phân loại
không có ``branch``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Callable

from ..domain.small_talk import small_talk_reply
from ..ports.conversation import PastMessage
from ..ports.knowledge import KnowledgeError
from ..ports.llm import LlmClient, LlmError
from .context_builder import ChatContext, build_context
from .intent_router import (
    BRANCH_KNOWLEDGE,
    BRANCH_REFUSE,
    BRANCH_TOOLS,
    OUT_OF_SCOPE_REPLY,
    IntentResult,
    IntentRouter,
)
from .rag_service import RagService
from .tool_loop import ToolLoop

KNOWLEDGE_PENDING_REPLY = (
    "Tôi đã hiểu anh/chị đang hỏi về quy chế nghỉ phép. "
    "Phần tra cứu quy chế có trích dẫn đang được hoàn thiện, "
    "anh/chị vui lòng xem tài liệu quy chế hoặc hỏi phòng Nhân sự trong lúc chờ."
)
TOOLS_PENDING_REPLY = (
    "Tôi đã hiểu anh/chị muốn tra cứu hoặc thao tác trên dữ liệu nghỉ phép của mình. "
    "Phần này đang được hoàn thiện; trong lúc chờ, anh/chị dùng mục Time Off của Odoo."
)

# Một nhánh nhận câu hỏi, kết quả phân loại và bối cảnh các lượt trước; trả dict có ít nhất khóa "answer".
Branch = Callable[[str, IntentResult, ChatContext], dict]


class Orchestrator:
    """``handle(text, past)`` trả dict theo hợp đồng ``/chat/send`` (SDS 7.4), trừ các trường
    do controller điền (``message_id``, ``conversation_id``)."""

    def __init__(
        self,
        llm: LlmClient,
        *,
        router: IntentRouter | None = None,
        tools: ToolLoop | None = None,
        rag: RagService | None = None,
    ):
        self.llm = llm
        self.tools = tools
        self.rag = rag
        self.router = router or IntentRouter(llm)
        self._branches: dict[str, Branch] = {
            BRANCH_REFUSE: self._refuse,
            BRANCH_KNOWLEDGE: self._knowledge,
            BRANCH_TOOLS: self._tools,
        }

    def handle(self, text: str, past: Iterable[PastMessage] = ()) -> dict:
        """``past``: các tin nhắn trước câu này trong cùng phiên (HTA-72)."""
        greeting = small_talk_reply(text)
        if greeting:
            return {"answer": greeting, "citations": [], "pending_action": None, "intent": "out_of_scope",
                    "confidence": 1.0, "classify_ms": 0, "tool_calls": [], "token_in": 0, "token_out": 0}
        # Không có sổ công cụ để hỏi thì coi mọi câu trả lời từ công cụ là riêng tư.
        context = build_context(past, lambda name: self.tools is None or self.tools.is_private(name),
                                lambda name: self.tools is not None and self.tools.is_live(name))
        intent = self.router.classify(text, context)
        parts = []
        for name in intent.branches:
            try:
                parts.append(self._branches[name](text, intent, context))
            except LlmError as exc:
                exc.branch = name  # để chọn câu dự phòng theo nhánh (HTA-13)
                raise
        return {
            # Chế độ hỗn hợp (REQ-INT-02): phần số liệu trước, phần quy chế sau, cách một dòng trống.
            "answer": "\n\n".join(p["answer"] for p in parts if p.get("answer")),
            "citations": [c for p in parts for c in p.get("citations", [])],
            "pending_action": next((p["pending_action"] for p in parts if p.get("pending_action")), None),
            "intent": intent.intent,
            "confidence": intent.confidence,
            "classify_ms": intent.latency_ms,
            "tool_calls": [c for p in parts for c in p.get("tool_calls", [])],
            "token_in": sum(p.get("token_in", 0) for p in parts),
            "token_out": sum(p.get("token_out", 0) for p in parts),
        }

    # --- các nhánh ---------------------------------------------------------

    def _refuse(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        return {"answer": OUT_OF_SCOPE_REPLY}

    def _knowledge(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        if self.rag is None:
            return {"answer": KNOWLEDGE_PENDING_REPLY}
        try:
            return self.rag.answer(text)
        except KnowledgeError as exc:
            return {"answer": str(exc), "citations": []}

    def _tools(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        if self.tools is None or not self.tools.available():
            return {"answer": TOOLS_PENDING_REPLY}
        return self.tools.run(text, context)
