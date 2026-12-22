"""HTA-18: ghi nhật ký gọi công cụ và gọi mô hình vào ``hr.timeoff.assistant.log`` (SDS 2.2, 4.7).

Truy vết: HTA-18 → REQ-FUNC-01, BR-11 → SDS 4.7, 9.2 → T-FUNC-13.

Bản này che theo hướng an toàn: chuỗi tự do mô hình điền (lý do nghỉ, tên loại phép) không được
lưu. HTA-29 (Hiếu) hoàn thiện quy tắc che và bộ test riêng.
"""

from __future__ import annotations

import logging

from ..domain.tool_schema import NAME_PATTERN
from ..ports.call_log import CallLog
from .odoo_session import must_retry

_logger = logging.getLogger(__name__)

LOG_MODEL = "hr.timeoff.assistant.log"


class OdooCallLog(CallLog):
    """Ghi hỏng thì chỉ cảnh báo, không làm hỏng câu trả lời của người dùng (SDS 9.2)."""

    def __init__(self, env, conversation_id: int | None = None):
        self.env = env
        self.conversation_id = conversation_id

    def record(self, kind: str, operation: str, *, arguments: dict | None = None, error_code: str | None = None,
               duration_ms: int = 0, token_in: int = 0, token_out: int = 0) -> None:
        try:
            with self.env.cr.savepoint():
                # sudo() để GHI: không nhóm nào có quyền create trên nhật ký (SDS 8.1).
                self.env[LOG_MODEL].sudo().create({
                    "user_id": self.env.uid,
                    "conversation_id": self.conversation_id,
                    "kind": kind,
                    # Tên công cụ do mô hình trả về có thể là một câu bất kỳ, không lưu nguyên văn.
                    "operation": operation if NAME_PATTERN.fullmatch(operation) else "unknown_tool",
                    "arguments": arguments or {},
                    "success": error_code is None,
                    "error_code": error_code,
                    "duration_ms": duration_ms,
                    "token_in": token_in,
                    "token_out": token_out,
                })
        except Exception as exc:
            if must_retry(exc):
                raise
            _logger.warning("Không ghi được nhật ký %s", kind, exc_info=True)
