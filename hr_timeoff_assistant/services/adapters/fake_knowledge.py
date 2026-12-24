"""Bản giả của cổng KnowledgeIndex: giữ trong bộ nhớ, tính cosine thật (NFR-16)."""

from __future__ import annotations

import math

from ..ports.knowledge import KnowledgeError, KnowledgeHit, KnowledgeIndex


class FakeKnowledgeIndex(KnowledgeIndex):
    """``fail_with``: ngoại lệ ném ra ở mọi lần nạp và tìm. ``batches``: cỡ từng lô đã nạp."""

    def __init__(self, *, fail_with: KnowledgeError | None = None):
        self.fail_with = fail_with
        self.rows: dict[str, tuple] = {}
        self.batches: list[int] = []

    def upsert(self, items, vectors):
        if self.fail_with:
            raise self.fail_with
        self.batches.append(len(items))
        for item, vector in zip(items, vectors, strict=True):
            self.rows[item.vector_id] = (item, vector)

    def search(self, vector, document_ids, k=5):
        if self.fail_with:
            raise self.fail_with
        allowed = set(document_ids)
        hits = [KnowledgeHit(item, _cosine(vector, stored)) for item, stored in self.rows.values()
                if item.source.document_id in allowed]
        return sorted(hits, key=lambda hit: -hit.score)[:k]

    def delete_by_document(self, document_id):
        self.rows = {key: row for key, row in self.rows.items() if row[0].source.document_id != document_id}


def _cosine(a, b):
    norm = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0
