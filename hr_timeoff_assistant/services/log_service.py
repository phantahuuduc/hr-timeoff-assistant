"""HTA-18: ghi nhật ký gọi công cụ và gọi mô hình vào ``hr.timeoff.assistant.log`` (SDS 2.2, 4.7).

Truy vết: HTA-18 → REQ-FUNC-01, BR-11 → SDS 4.7, 9.2 → T-FUNC-13.

Bản này che theo hướng an toàn: chuỗi tự do mô hình điền (lý do nghỉ, tên loại phép) không được
lưu. HTA-29 (Hiếu) hoàn thiện quy tắc che và bộ test riêng.
"""

from __future__ import annotations

import logging

from .tool_registry import NAME_PATTERN, RETRYABLE_PGCODES, ToolSpec

_logger = logging.getLogger(__name__)

LOG_MODEL = "hr.timeoff.assistant.log"
MASK = "***"


def mask_arguments(spec: ToolSpec | None, arguments: dict | None) -> dict:
    """Giữ tham số có dạng cố định (ngày, số, lựa chọn), thay chuỗi tự do bằng ``***``.

    Tham số ngoài lược đồ bị bỏ hẳn: đó là thứ mô hình tự nghĩ ra, có thể chứa bất kỳ điều gì."""
    if spec is None:
        return {}
    masked = {}
    for key, value in (arguments or {}).items():
        prop = spec.properties.get(key)
        if prop is None or value is None:
            continue
        safe = (isinstance(value, (bool, int, float))
                or (isinstance(value, str) and (value in prop.get("enum", ()) or _is_date(prop, value))))
        masked[key] = value if safe else MASK
    return masked


def _is_date(prop: dict, value: str) -> bool:
    return prop.get("format") == "date" and len(value) == 10 and value.replace("-", "").isdigit()


class LogService:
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
            if getattr(exc, "pgcode", None) in RETRYABLE_PGCODES:
                raise
            _logger.warning("Không ghi được nhật ký %s", kind, exc_info=True)
