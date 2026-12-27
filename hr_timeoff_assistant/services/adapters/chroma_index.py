"""Cài đặt cổng KnowledgeIndex bằng ChromaDB chạy riêng (HTA-15, DEC-03, SDS 4.9, POC-12).

``chromadb`` chỉ được import khi có lời gọi thật, nên test thuần Python và CI không cần cài gói này.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

from ..ports.knowledge import KnowledgeError, KnowledgeHit, KnowledgeIndex, KnowledgeItem, PolicySource

_logger = logging.getLogger(__name__)

UNAVAILABLE = "Kho tri thức (ChromaDB) đang không dùng được. Vui lòng thử lại sau hoặc liên hệ quản trị viên."


def collection_name(database: str, space: str = "policy") -> str:
    """Mỗi cơ sở dữ liệu Odoo, mỗi mô hình embedding một collection: vector của hai mô hình khác số chiều,
    Chroma không cho để chung (DEC-18). Chroma chỉ nhận chữ không dấu, số và ``._-``; tên có ký tự
    khác thì thay bằng ``_`` và thêm mã băm, để hai tên khác nhau không rơi vào cùng một collection."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", database).strip("_-")
    if safe != database or len(safe) > 100:
        safe = f"{safe[:100]}_{hashlib.sha256(database.encode()).hexdigest()[:8]}"
    return f"hr_timeoff_{space}_{safe}"


class ChromaKnowledgeIndex(KnowledgeIndex):
    def __init__(self, database: str, *, host: str = "chroma", port: int = 8000, space: str = "policy",
                 client: Any = None):
        self._name = collection_name(database, space)
        self._host, self._port = host, port
        self._client = client
        self._collection: Any = None

    def upsert(self, items, vectors):
        if not items:
            return
        self._call(lambda collection: collection.upsert(
            ids=[item.vector_id for item in items],
            embeddings=vectors,
            documents=[item.text for item in items],
            metadatas=[_metadata(item) for item in items],
        ))

    def search(self, vector, document_ids, k=5):
        allowed = sorted({int(document_id) for document_id in document_ids})
        if not allowed:
            return []
        found = self._call(lambda collection: collection.query(
            query_embeddings=[vector], n_results=k, where={"document_id": {"$in": allowed}},
            include=["documents", "metadatas", "distances"],
        ))
        # Chroma trả khoảng cách cosine, không trả độ tương đồng (POC-12).
        return [KnowledgeHit(_item(meta, text), 1.0 - distance)
                for meta, text, distance in zip(found["metadatas"][0], found["documents"][0], found["distances"][0],
                                                strict=True)]

    def delete_by_document(self, document_id):
        self._call(lambda collection: collection.delete(where={"document_id": int(document_id)}))

    def drop(self) -> None:
        """Xóa cả collection. Chỉ dùng để dọn sau khi test."""
        self._call(lambda _: self._client.delete_collection(self._name))
        self._collection = None

    # --- gọi Chroma ------------------------------------------------------------

    def _call(self, action):
        """Lỗi mạng, lỗi máy chủ, lỗi thư viện đều thành ``KnowledgeError`` có câu báo cho người dùng."""
        try:
            return action(self._open())
        except KnowledgeError:
            raise
        except Exception as exc:
            _logger.warning("ChromaDB lỗi: %s", type(exc).__name__, exc_info=True)
            raise KnowledgeError(UNAVAILABLE) from exc

    def _open(self):
        if self._collection is None:
            if self._client is None:
                import chromadb

                self._client = chromadb.HttpClient(
                    host=self._host, port=self._port, settings=chromadb.Settings(anonymized_telemetry=False))
            # embedding_function=None: vector do cổng Embedder tạo. Để mặc định thì Chroma tự tải mô hình về máy.
            self._collection = self._client.get_or_create_collection(
                self._name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})
        return self._collection


def _metadata(item: KnowledgeItem) -> dict:
    return {
        "document_id": item.source.document_id,
        "title": item.source.title,
        "category": item.source.category,
        "effective_date": item.source.effective_date,
        "chunk_index": item.chunk_index,
        "section_title": item.section_title,
        "page": item.page,
    }


def _item(meta: dict, text: str) -> KnowledgeItem:
    source = PolicySource(meta["document_id"], meta["title"], meta["category"], meta["effective_date"])
    return KnowledgeItem(source, meta["chunk_index"], meta["section_title"], text, meta["page"])
