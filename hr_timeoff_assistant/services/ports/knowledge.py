"""Cổng: kho đoạn văn bản quy chế, tìm theo ngữ nghĩa (SDS 2.1.2, 4.9; HTA-15).

Lõi không biết ChromaDB. Cài đặt thật ở ``adapters/chroma_index.py``, bản giả ở ``adapters/fake_knowledge.py``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable


class KnowledgeError(Exception):
    """Kho vector không dùng được. Câu lỗi viết cho người dùng, không chứa chi tiết kỹ thuật."""


@dataclass(frozen=True)
class PolicySource:
    """Tài liệu quy chế, phần thông tin cần cho trích dẫn."""

    document_id: int
    title: str
    category: str
    effective_date: str  # YYYY-MM-DD
    version: str = ""


@dataclass(frozen=True)
class PolicyShelf:
    """Các bản quy chế trợ lý được dùng lúc này, tên và ngày lấy thẳng từ Odoo (DEC-21).

    Kho vector giữ tên và ngày của lúc lập chỉ mục, nhân sự sửa sau đó thì kho không biết."""

    in_force: tuple[PolicySource, ...] = ()
    upcoming: tuple[PolicySource, ...] = ()  # đã đọc xong, chờ tới ngày hiệu lực; sớm trước


@dataclass(frozen=True)
class KnowledgeItem:
    source: PolicySource
    chunk_index: int
    section_title: str
    text: str  # đã gắn tiêu đề mục ở đầu
    page: int = 0  # 0 nghĩa là tài liệu không có số trang (DOCX)

    @property
    def vector_id(self) -> str:
        """Trùng với ``vector_id`` lưu ở model đoạn, để từ kết quả tìm được bản ghi trong Odoo."""
        return f"doc{self.source.document_id}_c{self.chunk_index}"


@dataclass(frozen=True)
class KnowledgeHit:
    item: KnowledgeItem
    score: float  # độ tương đồng cosine, càng lớn càng giống; bằng 1 - khoảng cách của Chroma


class KnowledgeIndex(ABC):
    @abstractmethod
    def upsert(self, items: list[KnowledgeItem], vectors: list[list[float]]) -> None:
        """Nạp một lô đoạn, mỗi đoạn một vector. Đoạn đã có cùng ``vector_id`` thì bị thay."""

    @abstractmethod
    def search(self, vector: list[float], document_ids: Iterable[int], k: int = 5) -> list[KnowledgeHit]:
        """Trả tối đa ``k`` đoạn giống nhất, điểm cao đứng trước, **chỉ trong** ``document_ids``.

        ``document_ids`` bắt buộc và phải lấy từ Odoo (tài liệu đang hiệu lực, đã lập chỉ mục). Kho vector
        nằm ngoài giao dịch của Odoo nên có thể còn sót đoạn của tài liệu đã xóa hoặc đã bị thay; lọc theo
        danh sách của Odoo thì đoạn sót đó không bao giờ tới được câu trả lời (REQ-DOC-03).
        """

    @abstractmethod
    def delete_by_document(self, document_id: int) -> None:
        """Xóa mọi đoạn của một tài liệu. Không có đoạn nào thì không làm gì."""
