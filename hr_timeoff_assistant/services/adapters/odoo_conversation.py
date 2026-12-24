"""Cài đặt cổng ConversationStore bằng model của trợ lý."""

from __future__ import annotations

from datetime import timezone

from ..ports.conversation import ConversationStore
from .odoo_session import local_now


class OdooConversationStore(ConversationStore):
    def __init__(self, env):
        self.env = env
        self.conversations = env["hr.timeoff.assistant.conversation"]
        self.message_model = env["hr.timeoff.assistant.message"]

    def create(self):
        return self.conversations.create({}).id  # user_id mặc định là người đang đăng nhập

    def owns(self, conversation_id):
        # Lọc thêm user_id dù đã có record rule: quản trị đọc được mọi phiên nhưng không được dùng (HTA-05).
        return bool(self.conversations.search_count(
            [("id", "=", conversation_id), ("user_id", "=", self.env.uid)], limit=1))

    def latest_open_today(self):
        midnight = local_now(self.env.user).replace(hour=0, minute=0, second=0, microsecond=0)
        return self.conversations.search([
            ("user_id", "=", self.env.uid),
            ("state", "=", "open"),
            ("last_activity", ">=", midnight.astimezone(timezone.utc).replace(tzinfo=None)),
        ], order="last_activity desc, id desc", limit=1).id or None

    def add_user_message(self, conversation_id, text):
        return self.message_model.create({"conversation_id": conversation_id, "role": "user", "content": text}).id

    def add_reply(self, conversation_id, result):
        vals = {
            "conversation_id": conversation_id,
            "role": "assistant",
            "content": result["answer"],
            "intent": result["intent"],
            "confidence": result["confidence"],
            "latency_ms": result["classify_ms"],
            "tool_calls": result["tool_calls"] or False,
            "token_in": result["token_in"],
            "token_out": result["token_out"],
        }
        vector_ids = [c["vector_id"] for c in result.get("citations", []) if c.get("vector_id")]
        chunk_model = self.env["hr.timeoff.assistant.chunk"]
        if vector_ids and chunk_model.has_access("read"):
            chunks = chunk_model.search([("vector_id", "in", vector_ids)])
            if chunks:
                vals["citation_ids"] = [(6, 0, chunks.ids)]
        return self.message_model.create(vals).id

    def messages(self, conversation_id, limit):
        rows = self.message_model.search(
            [("conversation_id", "=", conversation_id)], order="create_date desc, id desc", limit=limit)
        can_read_chunks = self.env["hr.timeoff.assistant.chunk"].has_access("read")
        return [{
            "id": m.id,
            "role": m.role,
            "body": m.content,
            "citations": [{
                "document_id": c.document_id.id,
                "vector_id": c.vector_id or "",
                "title": c.document_id.name,
                "section_title": c.section_title or "",
                "page": c.page_number or 0,
                "url": f"/odoo/hr.timeoff.assistant.document/{c.document_id.id}",
            } for c in m.citation_ids] if can_read_chunks else [],
            "intent": m.intent or None,
            "created_at": m.create_date.strftime("%Y-%m-%d %H:%M:%S"),
        } for m in reversed(rows)]
