"""Giá trị hợp lệ của các ô "Tham số trả lời" trên trang cài đặt (HTA-78).

Truy vết: HTA-78 → REQ-CORE-02, REQ-RAG-04 → SDS 5.1, 5.3.3 → T-CORE-02, T-RAG-02.

Trang cài đặt và lúc gọi mô hình dùng chung các hàm này, nên số hiện trên trang luôn là số đang được dùng.
"""

from __future__ import annotations

DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_OUTPUT_TOKENS = 2048
# Dưới mức này câu trả lời hay tham số công cụ dễ bị cắt giữa chừng, mà bị cắt là cả lượt hỏi báo lỗi.
MIN_OUTPUT_TOKENS = 256
# Trần của gpt-6.2-sol; deepseek-flash cho nhiều hơn. Vượt trần thì nhà cung cấp từ chối mọi câu hỏi.
MAX_OUTPUT_TOKENS = 128_000


def number_in_range(raw, low: float, high: float) -> float | None:
    """Đọc một tham số hệ thống. Trống, không phải số hoặc ngoài khoảng (do sửa tay) thì trả None."""
    if isinstance(raw, bool):  # get_param trả False khi chưa lưu; float(False) là 0, một giá trị hợp lệ
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if low <= value <= high else None  # NaN không nằm trong khoảng nào


def temperature(raw) -> float:
    value = number_in_range(raw, 0.0, 1.0)
    return DEFAULT_TEMPERATURE if value is None else value


def max_output_tokens(raw) -> int:
    value = number_in_range(raw, MIN_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS)
    return DEFAULT_MAX_OUTPUT_TOKENS if value is None else int(value)
