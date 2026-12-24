"""Chọn lớp cài đặt cổng LlmClient theo cấu hình."""

from __future__ import annotations

from typing import Any

from ..ports.llm import LlmClient, LlmNotConfigured
from .deepseek_llm import DeepSeekClient
from .fake_llm import FakeLlmClient
from .openai_llm import OpenAIClient

# Khai thẳng ở đây (một chiều: llm_factory → openai_llm, deepseek_llm) để không vòng import, và để lớp chắc
# chắn được nạp: chỉ tạo tệp mà không ai import thì trợ lý luôn báo "chưa được cấu hình" (HTA-62).
_PROVIDERS: dict[str, type[LlmClient]] = {"openai": OpenAIClient, "deepseek": DeepSeekClient}
# Nhà cung cấp không có API embedding: nhận thêm một OpenAIClient để lo phần này (DEC-15).
_NEEDS_EMBEDDER = {"deepseek"}


def register_provider(name: str, cls: type[LlmClient]) -> None:
    """Lớp cài đặt nhà cung cấp tự đăng ký, ví dụ ``register_provider('openai', OpenAIClient)``."""
    _PROVIDERS[name.strip().lower()] = cls


def create_llm_client(provider: str | None, *, api_key: str | None = None,
                      embed_api_key: str | None = None, **options: Any) -> LlmClient:
    """Tạo client theo cấu hình (biến ``AI_PROVIDER`` hoặc Settings).

    ``embed_api_key`` là khóa OpenAI cho embedding, chỉ dùng khi nhà cung cấp chính không có embedding.
    Thiếu khóa này thì chat vẫn chạy, chỉ ``embed()`` báo chưa cấu hình.

    Không gọi mạng. Thiếu khóa hoặc nhà cung cấp chưa có cài đặt thì ném
    ``LlmNotConfigured`` để trả câu "Trợ lý chưa được cấu hình" (SDS 9.1)."""
    name = (provider or "").strip().lower()
    if name == "fake":
        return FakeLlmClient(**options)
    if not name:
        raise LlmNotConfigured("Chưa chọn nhà cung cấp AI.")
    if not api_key:
        raise LlmNotConfigured("Chưa cấu hình khóa API.")
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise LlmNotConfigured(f"Chưa có cài đặt cho nhà cung cấp '{name}' (DEC-02, DEC-15).")
    if name in _NEEDS_EMBEDDER and embed_api_key:
        options.setdefault("embedder", OpenAIClient(api_key=embed_api_key))
    return cls(api_key=api_key, **options)
