"""Sinh vector qua cổng ``Embedder`` (HTA-15, REQ-RAG-02, DEC-18, SDS 5.3.1)."""

from __future__ import annotations

import time
from typing import Any, Callable

from ..ports.embedding import Embedder
from ..ports.llm import LlmAuthError, LlmError, LlmNotConfigured, LlmTimeout

BATCH_SIZE = 20
MAX_RETRY = 2
# Khóa sai thì thử lại vô ích. Quá thời gian chờ thì thử thêm nữa là một lô chờ quá 60 giây, dễ chạm giới hạn
# thời gian của tiến trình Odoo (``LlmClient`` còn tự thử lại một lần rồi).
NO_RETRY = (LlmAuthError, LlmNotConfigured, LlmTimeout)


class EmbeddingService:
    def __init__(self, embedder: Embedder, *, batch_size: int = BATCH_SIZE,
                 sleep: Callable[[float], None] = time.sleep):
        self._embedder = embedder
        self._batch_size = batch_size
        self._sleep = sleep

    @property
    def min_score(self) -> float:
        """Ngưỡng tương đồng hợp với mô hình đang dùng (REQ-RAG-04)."""
        return self._embedder.min_score

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Một vector cho mỗi đoạn quy chế, đúng thứ tự. Lô lỗi được thử lại tối đa 2 lần rồi ném lỗi."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start:start + self._batch_size]
            vectors += self._retry(lambda batch=batch: self._embedder.embed(batch))
        return vectors

    def embed_query(self, question: str) -> list[float]:
        """Vector của câu hỏi, để tìm trong các đoạn đã nạp bằng ``embed``."""
        return self._retry(lambda: self._embedder.embed_query(question))

    def _retry(self, call: Callable[[], Any]) -> Any:
        for attempt in range(MAX_RETRY + 1):
            try:
                return call()
            except NO_RETRY:
                raise
            except LlmError:
                if attempt == MAX_RETRY:
                    raise
                self._sleep(attempt + 1)
        raise AssertionError("không tới được đây")
