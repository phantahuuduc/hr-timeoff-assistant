"""HTA-18: ghi nhật ký gọi công cụ và gọi mô hình vào ``hr.timeoff.assistant.log`` (SDS 2.2, 4.7).

Truy vết: HTA-18, HTA-29 → REQ-FUNC-01, REQ-SEC-04, BR-11 → SDS 4.7, 8.2.2, 9.2 → T-FUNC-13, T-SEC-05.

``ToolLoop`` che tham số theo khai báo của từng công cụ. Tệp này là chốt cuối cho mọi nơi gọi: chữ tự do,
số dài, giá trị lồng nhau không được lưu dù nơi gọi quên che.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from ..domain.log_masking import MASK, is_loggable
from ..domain.tool_schema import NAME_PATTERN
from ..ports.call_log import CallLog
from .odoo_session import must_retry

_logger = logging.getLogger(__name__)

LOG_MODEL = "hr.timeoff.assistant.log"
ERROR_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")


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
                    "arguments": {key: _safe(value) for key, value in (arguments or {}).items()},
                    "success": error_code is None,
                    "error_code": _safe_code(error_code),
                    "duration_ms": duration_ms,
                    "token_in": token_in,
                    "token_out": token_out,
                })
        except Exception as exc:
            if must_retry(exc):
                raise
            _logger.warning("Không ghi được nhật ký %s", kind, exc_info=True)


def _safe(value: Any) -> Any:
    # Mã viết thường không dấu ("confirm", "validate1") là giá trị của lựa chọn có sẵn.
    is_code = isinstance(value, str) and NAME_PATTERN.fullmatch(value)
    return value if value is None or is_code or is_loggable(value) else MASK


def _safe_code(code: str | None) -> str | None:
    return code if code is None or ERROR_CODE.fullmatch(code) else "UNKNOWN_ERROR"
