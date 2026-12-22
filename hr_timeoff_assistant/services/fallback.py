"""HTA-13: Câu trả lời dự phòng tiếng Việt khi AI gặp lỗi.

Mỗi loại lỗi LLM (LlmNotConfigured, LlmAuthError, LlmRateLimited, LlmTimeout,
LlmBadResponse, và lỗi chung) trả về một câu tiếng Việt rõ ràng, thân thiện,
không để lộ traceback hay thông tin kỹ thuật cho người dùng cuối.
"""

from __future__ import annotations

from .llm_client import (
    LlmAuthError,
    LlmBadResponse,
    LlmError,
    LlmNotConfigured,
    LlmRateLimited,
    LlmTimeout,
)

FALLBACK_MESSAGES: dict[type[Exception], str] = {
    LlmNotConfigured: (
        "Trợ lý AI hiện chưa được cấu hình khóa kết nối. "
        "Vui lòng liên hệ quản trị viên hệ thống để thiết lập."
    ),
    LlmAuthError: (
        "Trợ lý AI đang gặp sự cố xác thực kết nối. "
        "Vui lòng liên hệ quản trị viên để kiểm tra lại khóa API."
    ),
    LlmRateLimited: (
        "Hệ thống đang nhận quá nhiều yêu cầu cùng lúc. "
        "Bạn vui lòng chờ một lát rồi thử lại nhé."
    ),
    LlmTimeout: (
        "Trợ lý đang phản hồi chậm hơn bình thường do quá thời gian chờ. "
        "Bạn vui lòng thử gửi lại câu hỏi sau ít phút nhé."
    ),
    LlmBadResponse: (
        "Trợ lý chưa thể xử lý phản hồi lúc này. "
        "Bạn vui lòng thử diễn đạt lại câu hỏi hoặc thử lại sau nhé."
    ),
}

DEFAULT_FALLBACK_MESSAGE = (
    "Trợ lý AI tạm thời không thể phản hồi lúc này. "
    "Bạn vui lòng thử lại sau hoặc liên hệ phòng Nhân sự để được hỗ trợ."
)


def get_fallback_message(exc: Exception) -> str:
    """Trả về câu tiếng Việt dự phòng tương ứng với lỗi, không kèm traceback."""
    for exc_type, msg in FALLBACK_MESSAGES.items():
        if isinstance(exc, exc_type):
            return msg
    if isinstance(exc, LlmError):
        return DEFAULT_FALLBACK_MESSAGE
    return DEFAULT_FALLBACK_MESSAGE
