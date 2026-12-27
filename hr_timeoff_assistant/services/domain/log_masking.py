"""Giá trị nào được ghi vào nhật ký (HTA-29, BR-11, SDS 8.2.2). Python thuần."""

from __future__ import annotations

from typing import Any

from .tool_schema import is_iso_date

MASK = "***"
# Mã bản ghi, số ngày, giới hạn dòng đều nhỏ hơn mức này. Số điện thoại, căn cước, ngày sinh viết liền,
# tiền lương thì dài hơn.
MAX_NUMBER = 999_999


def is_loggable(value: Any) -> bool:
    """Đúng khi giá trị không thể là định danh: đúng/sai, số ngắn, ngày có thật dạng YYYY-MM-DD."""
    if isinstance(value, (bool, int, float)):
        return abs(value) <= MAX_NUMBER
    return isinstance(value, str) and is_iso_date(value)
