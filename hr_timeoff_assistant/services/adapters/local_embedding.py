"""Tạo embedding bằng mô hình mở chạy ngay trong Docker, không cần khóa API (HTA-15; DEC-18; SDS 5.3.1).

Truy vết: HTA-15 → REQ-RAG-01, REQ-RAG-02 → SDS 5.3.1 → T-RAG-04.

Dịch vụ ``embedding`` trong docker-compose là Text Embeddings Inference của Hugging Face, nhận đúng khuôn
Embeddings API của OpenAI, nên dùng lại SDK ``openai`` đã ghim trong ``Dockerfile`` và chỉ đổi ``base_url``.
Nội dung quy chế và câu hỏi không rời khỏi máy ở bước này.
"""

from __future__ import annotations

from typing import Any

from ..ports.embedding import EmbeddingUnavailable
from ..ports.llm import LlmBadResponse, LlmNotConfigured, LlmTimeout
from .openai_llm import translate_openai_error

DEFAULT_URL = "http://embedding:80"
MODEL = "intfloat/multilingual-e5-small"  # 384 chiều; docker-compose.yml ghim đúng mô hình này
# Mô hình E5 được huấn luyện với hai tiền tố này. Bỏ đi thì số câu tìm đúng ngay ở đoạn đầu giảm từ
# 47/50 xuống 41/50 (docs/testing/evidence/HTA-15_embedding_e5_ket_qua_test.txt).
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "
# Lô 20 đoạn mất khoảng 1–2 giây trên CPU i7; để rộng cho máy yếu.
TIMEOUT = 30


class LocalEmbedder:
    """Cài đặt cổng ``Embedder``. Việc thử lại do ``EmbeddingService`` lo."""

    # Điểm của E5 dồn ở mức cao, câu không liên quan vẫn khoảng 0,76, nên ngưỡng 0,62 không chặn được câu nào.
    min_score = 0.85

    def __init__(self, url: str = DEFAULT_URL, *, sdk_client: Any = None):
        self._url = url.rstrip("/")
        self._sdk_client = sdk_client  # test truyền bản giả; chạy thật thì tạo lúc cần

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._create([PASSAGE_PREFIX + text for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._create([QUERY_PREFIX + text])[0]

    def _create(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        sdk = self._sdk()
        try:
            # SDK mặc định xin base64; xin float để không phụ thuộc cách dịch vụ mã hóa.
            reply = sdk.embeddings.create(model=MODEL, input=texts, encoding_format="float")
        except Exception as exc:
            error = translate_openai_error(exc, "Dịch vụ embedding")
            if error is None:
                raise
            status = getattr(exc, "status_code", None)
            if not isinstance(error, LlmTimeout) and (status is None or status >= 500):
                error = EmbeddingUnavailable(str(error))
            raise error from None
        vectors = [item.embedding for item in sorted(reply.data, key=lambda item: item.index)]
        if len(vectors) != len(texts):
            raise LlmBadResponse(f"Nhận {len(vectors)} vector cho {len(texts)} đoạn văn.")
        return vectors

    def _sdk(self) -> Any:
        if self._sdk_client is None:
            try:
                import openai
            except ImportError as exc:
                raise LlmNotConfigured("Chưa cài thư viện openai (Dockerfile ghim openai 3.66.0).") from exc
            # Dịch vụ không kiểm khóa, nhưng SDK bắt buộc có một chuỗi.
            self._sdk_client = openai.OpenAI(
                api_key="khong-dung", base_url=f"{self._url}/v1", timeout=TIMEOUT, max_retries=0)
        return self._sdk_client
