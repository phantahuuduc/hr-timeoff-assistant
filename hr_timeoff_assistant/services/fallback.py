"""HTA-13: Câu trả lời dự phòng tiếng Việt khi AI gặp lỗi (SDS mục 9.1).

Mỗi loại lỗi LLM (LlmNotConfigured, LlmAuthError, LlmRateLimited, LlmTimeout,
LlmBadResponse, và lỗi chung) trả về một câu tiếng Việt rõ ràng, thân thiện,
xưng hô "anh/chị", không nhắc thông tin kỹ thuật hay traceback cho người dùng.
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
        "Trợ lý AI hiện chưa sẵn sàng. "
        "Anh/chị vui lòng liên hệ quản trị viên hệ thống để được hỗ trợ."
    ),
    LlmAuthError: (
        "Trợ lý AI đang gặp sự cố kết nối dịch vụ. "
        "Anh/chị vui lòng liên hệ quản trị viên hệ thống để được hỗ trợ."
    ),
    LlmRateLimited: (
        "Hệ thống đang nhận quá nhiều yêu cầu cùng lúc. "
        "Anh/chị vui lòng chờ một lát rồi thử lại nhé."
    ),
    LlmTimeout: (
        "Trợ lý đang phản hồi chậm hơn bình thường do quá thời gian chờ. "
        "Anh/chị vui lòng thử gửi lại câu hỏi sau ít phút nhé."
    ),
    LlmBadResponse: (
        "Trợ lý chưa thể xử lý phản hồi lúc này. "
        "Anh/chị vui lòng thử diễn đạt lại câu hỏi hoặc thử lại sau nhé."
    ),
}

DEFAULT_FALLBACK_MESSAGE = (
    "Trợ lý AI tạm thời không thể phản hồi lúc này. "
    "Anh/chị vui lòng thử lại sau hoặc liên hệ phòng Nhân sự để được hỗ trợ."
)


def get_fallback_message(exc: Exception) -> str:
    """Trả về câu tiếng Việt dự phòng tương ứng với lỗi, không kèm traceback."""
    for exc_type, msg in FALLBACK_MESSAGES.items():
        if isinstance(exc, exc_type):
            return msg
    if isinstance(exc, LlmError):
        return DEFAULT_FALLBACK_MESSAGE
    return DEFAULT_FALLBACK_MESSAGE
