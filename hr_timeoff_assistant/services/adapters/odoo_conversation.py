"""Cài đặt cổng ConversationStore bằng model của trợ lý."""

from __future__ import annotations

from datetime import timezone

from ..ports.conversation import ConversationStore, PastMessage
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
        pending = result.get("pending_action") or {}
        # DEC-17: lưu bản chụp JSON trực tiếp trên tin nhắn để nhân viên đọc lại không cần quyền bảng chunk
        # và không mất nguồn khi lập chỉ mục lại tài liệu.
        return self.message_model.create({
            "conversation_id": conversation_id,
            "role": "assistant",
            "content": result["answer"],
            "intent": result["intent"],
            "confidence": result["confidence"],
            "latency_ms": result["classify_ms"],
            "tool_calls": result["tool_calls"] or False,
            "citations": list(result.get("citations") or []),
            "token_in": result["token_in"],
            "token_out": result["token_out"],
            "draft_id": pending.get("draft_id") or False,  # chỉ thẻ lập đơn mới có (HTA-23)
        }).id

    def add_notice(self, conversation_id, text):
        return self.message_model.create(
            {"conversation_id": conversation_id, "role": "assistant", "content": text}).id

    def _latest(self, conversation_id, limit):
        rows = self.message_model.search(
            [("conversation_id", "=", conversation_id)], order="create_date desc, id desc", limit=limit)
        return reversed(rows)

    def recent(self, conversation_id, limit):
        import pytz  # có sẵn trong Odoo

        tz = pytz.timezone(self.env.user.tz or "UTC")
        read_at = {d.id: d.indexed_at for d in self.env["hr.timeoff.assistant.document"].get_retrievable_documents()}

        def old_policy(message):
            cited = [citation.get("document_id") for citation in message.citations or []]
            return any(doc not in read_at or (read_at[doc] and read_at[doc] > message.create_date) for doc in cited)

        return [PastMessage(
            role=m.role,
            text=m.content,
            on=pytz.utc.localize(m.create_date).astimezone(tz).date(),
            tool_names=tuple(call["name"] for call in m.tool_calls or []),
            old_policy=old_policy(m),
        ) for m in self._latest(conversation_id, limit)]

    def messages(self, conversation_id, limit):
        return [{
            "id": m.id,
            "role": m.role,
            "body": m.content,
            "citations": list(m.citations or []),
            "intent": m.intent or None,
            "created_at": m.create_date.strftime("%Y-%m-%d %H:%M:%S"),
        } for m in self._latest(conversation_id, limit)]
