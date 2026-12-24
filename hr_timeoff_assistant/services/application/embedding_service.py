"""Sinh vector theo lô qua cổng ``LlmClient`` (HTA-15, REQ-RAG-02, SDS 5.3.1)."""

from __future__ import annotations

import time
from typing import Callable

from ..ports.llm import LlmAuthError, LlmClient, LlmError, LlmNotConfigured, LlmTimeout

BATCH_SIZE = 20
MAX_RETRY = 2
# Khóa sai thì thử lại vô ích. Quá thời gian chờ thì ``LlmClient`` đã tự thử lại một lần; thử thêm nữa
# là một lô chờ quá 60 giây, dễ chạm giới hạn thời gian của tiến trình Odoo.
NO_RETRY = (LlmAuthError, LlmNotConfigured, LlmTimeout)


class EmbeddingService:
    def __init__(self, llm: LlmClient, *, batch_size: int = BATCH_SIZE, sleep: Callable[[float], None] = time.sleep):
        self._llm = llm
        self._batch_size = batch_size
        self._sleep = sleep

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Một vector cho mỗi đoạn, đúng thứ tự. Lô lỗi được thử lại tối đa 2 lần rồi ném lỗi."""
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            vectors += self._embed_batch(texts[start:start + self._batch_size])
        return vectors

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        for attempt in range(MAX_RETRY + 1):
            try:
                return self._llm.embed(batch)
            except NO_RETRY:
                raise
            except LlmError:
                if attempt == MAX_RETRY:
                    raise
                self._sleep(attempt + 1)
        raise AssertionError("không tới được đây")
