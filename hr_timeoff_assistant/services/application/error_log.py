"""Ghi lỗi vào log máy chủ mà không kèm dữ liệu cá nhân (HTA-29, BR-11, SDS 9.2)."""

from __future__ import annotations

import traceback


def describe_error(exc: BaseException) -> str:
    """Loại lỗi và vị trí trong mã, theo cả chuỗi nguyên nhân. Bỏ câu thông báo của lỗi.

    Odoo ghi họ tên vào câu báo lỗi quyền, PostgreSQL chép cả dòng dữ liệu vào câu báo lỗi ràng buộc, nên
    dùng hàm này thay cho ``_logger.exception`` ở những chỗ đang xử lý câu hỏi của người dùng."""
    parts, seen = [], set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        kind = type(current)
        parts.append(f"{kind.__module__}.{kind.__qualname__}\n{''.join(traceback.format_tb(current.__traceback__))}")
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    return "Do lỗi:\n".join(parts).rstrip()
