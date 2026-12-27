"""Cài đặt cổng UsageMeter bằng tin nhắn đã lưu của chính người đang hỏi (HTA-07, REQ-CORE-05)."""

from __future__ import annotations

from datetime import timezone

from ..ports.usage import UsageMeter
from .odoo_session import local_now


class OdooUsageMeter(UsageMeter):
    def __init__(self, env):
        self.env = env

    def now(self):
        return local_now(self.env.user)

    def question_times(self, since, limit):
        # Đếm trên mọi phiên: mở phiên mới không làm hạn mức tính lại từ đầu.
        rows = self.env["hr.timeoff.assistant.message"].search([
            ("conversation_id.user_id", "=", self.env.uid),
            ("role", "=", "user"),
            ("create_date", ">", since.astimezone(timezone.utc).replace(tzinfo=None)),
        ], order="create_date desc, id desc", limit=limit)
        return [m.create_date.replace(tzinfo=timezone.utc) for m in rows]
