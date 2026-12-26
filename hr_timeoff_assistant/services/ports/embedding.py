"""Cổng tạo vector cho nhánh tra quy chế (DEC-18, SDS 5.3.1).

Tách khỏi phần chat: nhà cung cấp chat và nhà cung cấp embedding đổi độc lập với nhau. ``LlmClient`` có đủ
các thành viên dưới đây nên OpenAI và ``FakeLlmClient`` dùng được ngay ở cổng này.
"""

from __future__ import annotations

from typing import Protocol

from .llm import LlmError


class EmbeddingUnavailable(LlmError):
    """Dịch vụ embedding chạy trong Docker chưa sẵn sàng: đang tải mô hình, đang khởi động hoặc đã tắt."""


class Embedder(Protocol):
    # Điểm tương đồng thấp nhất để coi một đoạn là có liên quan. Mỗi mô hình có thang điểm riêng, nên ngưỡng
    # đi theo mô hình chứ không phải một hằng số chung.
    min_score: float

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Vector của các đoạn quy chế, đúng thứ tự đầu vào."""

    def embed_query(self, text: str) -> list[float]:
        """Vector của một câu hỏi. Có mô hình mã hóa câu hỏi khác với đoạn văn."""
