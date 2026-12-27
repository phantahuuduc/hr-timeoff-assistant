"""Kiểm tra kết nối tới nhà cung cấp AI từ trang cài đặt (HTA-79; REQ-CORE-03, UC-07).

Tầng application (DEC-14): chỉ import ``ports`` và thư viện chuẩn Python, không import ``odoo``
hay SDK nhà cung cấp. Gửi một câu ngắn cố định qua ``LlmClient.generate`` và đo thời gian phản hồi.
Mọi lỗi đều được diễn giải sang tiếng Việt rõ nguyên nhân, không bao giờ chèn ``str(exc)`` hay khóa API
vào thông báo trả ra cho người dùng (REQ-SEC-04, NFR-14).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from ..ports.llm import (
    LlmAuthError,
    LlmBadResponse,
    LlmClient,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)

TEST_SYSTEM_PROMPT = "Bạn là trợ lý kiểm tra kết nối. Chỉ trả lời ngắn gọn 'OK'."
TEST_USER_MESSAGE = "ping"


@dataclass(frozen=True)
class ConnectionTestResult:
    ok: bool
    model: str
    elapsed_ms: int
    message: str
    error_code: str | None = None


def explain_connection_error(exc: Exception) -> tuple[str, str]:
    """Đổi ngoại lệ thành ``(mã lỗi, nguyên nhân tiếng Việt)``, không dùng ``str(exc)`` để tránh lộ khóa."""
    if isinstance(exc, LlmNotConfigured):
        return (
            "PROVIDER_NOT_CONFIGURED",
            "Chưa cấu hình khóa API hoặc nhà cung cấp AI chưa được hỗ trợ.",
        )
    if isinstance(exc, LlmAuthError):
        return (
            "PROVIDER_AUTH_ERROR",
            "Khóa API không hợp lệ hoặc đã hết hạn mức sử dụng.",
        )
    if isinstance(exc, LlmRateLimited):
        return (
            "PROVIDER_RATE_LIMITED",
            "Nhà cung cấp AI đang giới hạn lượt gọi (429). Vui lòng thử lại sau ít phút.",
        )
    if isinstance(exc, LlmTimeout):
        return (
            "PROVIDER_TIMEOUT",
            "Quá thời gian chờ phản hồi từ nhà cung cấp AI. Vui lòng kiểm tra kết nối mạng.",
        )
    if isinstance(exc, LlmBadResponse):
        return (
            "PROVIDER_BAD_RESPONSE",
            "Nhà cung cấp AI trả về dữ liệu không hợp lệ.",
        )
    if isinstance(exc, LlmError):
        return (
            "PROVIDER_ERROR",
            "Không thể kết nối tới nhà cung cấp AI. Vui lòng kiểm tra mạng hoặc trạng thái dịch vụ.",
        )
    return (
        "INTERNAL_ERROR",
        "Có lỗi bất ngờ khi kiểm tra kết nối. Vui lòng kiểm tra nhật ký máy chủ.",
    )


def _detect_model_name(llm: LlmClient) -> str:
    model = getattr(llm, "model", None)
    if isinstance(model, str) and model.strip():
        return model.strip()
    models = getattr(llm, "models", None)
    if isinstance(models, dict):
        gen_model = models.get("generate")
        if isinstance(gen_model, str) and gen_model.strip():
            return gen_model.strip()
    return ""


def test_llm_connection(
    llm_factory: Callable[[], LlmClient],
    *,
    model_name: str = "",
    clock: Callable[[], float] = time.monotonic,
) -> ConnectionTestResult:
    """Gửi một câu ngắn cố định tới mô hình đang chọn và trả kết quả tiếng Việt."""
    start = clock()
    try:
        llm = llm_factory()
        llm.generate(TEST_SYSTEM_PROMPT, [{"role": "user", "content": TEST_USER_MESSAGE}])
        elapsed_ms = max(0, int(round((clock() - start) * 1000)))
        resolved_model = (model_name or "").strip() or _detect_model_name(llm) or "không rõ"
        return ConnectionTestResult(
            ok=True,
            model=resolved_model,
            elapsed_ms=elapsed_ms,
            message=f"Kết nối thành công tới mô hình {resolved_model} ({elapsed_ms} ms).",
        )
    except Exception as exc:
        elapsed_ms = max(0, int(round((clock() - start) * 1000)))
        code, reason = explain_connection_error(exc)
        return ConnectionTestResult(
            ok=False,
            model=(model_name or "").strip(),
            elapsed_ms=elapsed_ms,
            message=f"Kết nối thất bại: {reason}",
            error_code=code,
        )
