"""Ca sử dụng: đưa một tài liệu quy chế vào kho tri thức (HTA-15, UC-06, SDS 2.5).

Truy vết: HTA-15 → REQ-RAG-01, REQ-RAG-02, REQ-DOC-03 → SDS 2.5, 5.3.1 → T-RAG-03, T-RAG-04.
"""

from __future__ import annotations

import logging
from typing import Iterable

from ..domain.chunker import Block, Chunk, split
from ..ports.embedding import EmbeddingUnavailable
from ..ports.knowledge import KnowledgeError, KnowledgeIndex, KnowledgeItem, PolicySource
from ..ports.llm import LlmAuthError, LlmError, LlmNotConfigured, LlmRateLimited
from .embedding_service import BATCH_SIZE, EmbeddingService

_logger = logging.getLogger(__name__)


class IndexingError(Exception):
    """Lập chỉ mục không thành. Câu lỗi hiện thẳng cho cán bộ nhân sự trên form tài liệu.

    ``store_untouched``: lỗi xảy ra khi chưa đụng tới kho, đoạn nạp lần trước còn nguyên."""

    def __init__(self, message: str, *, store_untouched: bool = False):
        super().__init__(message)
        self.store_untouched = store_untouched


class IndexingService:
    def __init__(self, embedding: EmbeddingService, index: KnowledgeIndex):
        self._embedding = embedding
        self._index = index

    def split(self, blocks: Iterable[Block]) -> list[Chunk]:
        chunks = split(blocks)
        if not chunks:
            raise IndexingError("Tài liệu không có nội dung để tách thành đoạn.", store_untouched=True)
        return chunks

    def index(self, source: PolicySource, chunks: list[Chunk]) -> list[str]:
        """Tạo embedding rồi nạp vào kho. Trả ``vector_id`` của từng đoạn.

        Có đủ vector rồi mới đụng tới kho: bước embedding lỗi thì đoạn nạp lần trước vẫn dùng được. Sau đó xóa sạch
        rồi nạp lại, không cập nhật từng đoạn, để không sót đoạn mồ côi của lần trước (SDS 2.5). Kho lỗi giữa
        chừng thì dọn hết đoạn của tài liệu này.
        """
        items = [KnowledgeItem(source, c.index, c.section_title, c.index_text, c.page) for c in chunks]
        try:
            vectors = self._embedding.embed([item.text for item in items])
        except LlmError as exc:
            raise IndexingError(explain(exc), store_untouched=True) from exc
        try:
            self._index.delete_by_document(source.document_id)
            for start in range(0, len(items), BATCH_SIZE):
                self._index.upsert(items[start:start + BATCH_SIZE], vectors[start:start + BATCH_SIZE])
        except KnowledgeError as exc:
            self.forget(source.document_id)
            raise IndexingError(explain(exc)) from exc
        return [item.vector_id for item in items]

    def forget(self, document_id: int) -> None:
        """Gỡ tài liệu khỏi kho. Kho đang hỏng thì chỉ cảnh báo: đoạn sót lại không tới được câu trả lời,
        vì ``KnowledgeIndex.search`` chỉ tìm trong những tài liệu Odoo cho phép."""
        try:
            self._index.delete_by_document(document_id)
        except KnowledgeError:
            _logger.warning("Chưa gỡ được tài liệu #%s khỏi kho vector", document_id)


def explain(exc: Exception) -> str:
    if isinstance(exc, KnowledgeError):
        return str(exc)
    if isinstance(exc, LlmNotConfigured):
        return ("Chưa cấu hình xong phần tạo embedding. Quản trị viên kiểm tra biến EMBED_PROVIDER; "
                "nếu dùng OpenAI thì cần khóa ở trang cài đặt hoặc biến OPENAI_API_KEY.")
    if isinstance(exc, EmbeddingUnavailable):
        return ("Dịch vụ embedding chưa sẵn sàng. Lần chạy đầu tiên cần vài phút để tải mô hình; "
                "anh/chị đợi rồi bấm Lập chỉ mục lại. Vẫn lỗi thì liên hệ quản trị viên.")
    if isinstance(exc, LlmAuthError):
        return "OpenAI từ chối khóa đang dùng, có thể khóa sai hoặc hết số dư. Vui lòng liên hệ quản trị viên."
    if isinstance(exc, LlmRateLimited):
        return "Dịch vụ tạo embedding đang quá tải. Vui lòng thử lại sau ít phút."
    return "Không tạo được embedding cho tài liệu. Vui lòng thử lại sau ít phút."
