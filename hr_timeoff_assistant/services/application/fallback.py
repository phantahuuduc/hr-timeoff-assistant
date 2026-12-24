"""Câu trả lời dự phòng khi trợ lý gặp sự cố (HTA-13; REQ-CHAT-07, NFR-14; SDS 7.4.2, 9.1, Phụ lục A; T-CHAT-02).

Mỗi sự cố ở AI Chatbot Research mục 7.2 có một câu tiếng Việt riêng, gồm hai phần: nói rõ tình
trạng, rồi chỉ cách làm tay (mục Time Off của Odoo, hoặc bộ phận nhân sự) như REQ-CHAT-07 yêu cầu.
Mã lỗi kỹ thuật chỉ ghi log phía server; người dùng không bao giờ thấy tên lớp, traceback hay
nội dung lỗi gốc của nhà cung cấp.

| Sự cố (Research 7.2)                         | Ở đâu                                   | Mã trả về                 |
|----------------------------------------------|-----------------------------------------|---------------------------|
| Quá 20 giây (đã thử lại 1 lần)               | ``provider_reply``                      | ``PROVIDER_TIMEOUT``      |
| Khóa sai, hết tiền                           | ``provider_reply`` (không thử lại)      | ``PROVIDER_ERROR``        |
| Nhà cung cấp trả 429                         | ``provider_reply``                      | ``PROVIDER_RATE_LIMITED`` |
| Chưa cấu hình khóa                           | ``provider_reply``                      | ``PROVIDER_NOT_CONFIGURED``|
| Lỗi khác của nhà cung cấp                    | ``provider_reply``                      | ``PROVIDER_ERROR``        |
| Công cụ sai tên hoặc sai tham số hai lần     | ``tool_loop.CLARIFY_REPLY`` (HTA-18)    | trả lời bình thường       |
| Trả lời quy chế không kèm trích dẫn          | ``KNOWLEDGE_NO_GROUND_REPLY`` (HTA-16)  | trả lời bình thường       |
| Kho vector không truy cập được               | ``KNOWLEDGE_UNAVAILABLE_REPLY`` (HTA-16)| trả lời bình thường       |
| Lỗi lập trình bất ngờ ở endpoint trợ lý      | ``internal_reply`` (controller)         | ``INTERNAL_ERROR``        |

Hai câu của nhánh quy chế để sẵn ở đây cho ``RagService`` (HTA-16) dùng: dưới ngưỡng hay thiếu
trích dẫn không phải lỗi, ``status`` vẫn là ``ok`` (SDS 7.4.2).

Câu dự phòng đổi theo nhánh đang chạy (phụ lục mã lỗi của SDS): hỏi số liệu thì chỉ sang mục
Time Off, hỏi quy chế thì chỉ sang bộ phận nhân sự, chưa phân loại xong thì nêu cả hai.

Tầng application (DEC-14): chỉ import ``ports`` và ``application``, không import odoo.
"""

from __future__ import annotations

from ..ports.llm import LlmAuthError, LlmError, LlmNotConfigured, LlmRateLimited, LlmTimeout
from .intent_router import BRANCH_KNOWLEDGE, BRANCH_TOOLS

# --- phần "tình trạng" -------------------------------------------------------

STATUS_TIMEOUT = "Trợ lý đang phản hồi chậm. Anh/chị vui lòng thử lại sau ít phút."
STATUS_RATE_LIMITED = "Trợ lý đang quá tải. Anh/chị vui lòng thử lại sau ít phút."
STATUS_PROVIDER_ERROR = "Trợ lý tạm thời gặp sự cố. Anh/chị vui lòng thử lại sau."
# Khóa sai hay hết tiền thì thử lại cũng vô ích, nên câu này không mời thử lại (Research 7.2).
STATUS_AUTH = "Trợ lý tạm thời không dùng được."
STATUS_NOT_CONFIGURED = "Trợ lý chưa được cấu hình. Anh/chị vui lòng liên hệ quản trị viên."

# --- phần "làm tay thế nào", theo nhánh ---------------------------------------

GUIDE_TOOLS = "Anh/chị có thể xem số dư và tạo đơn trực tiếp ở mục Time Off của Odoo."
GUIDE_KNOWLEDGE = "Câu hỏi về quy chế, anh/chị có thể hỏi trực tiếp bộ phận nhân sự."
GUIDE_ANY = ("Anh/chị có thể xem số dư và tạo đơn trực tiếp ở mục Time Off của Odoo; "
             "câu hỏi về quy chế xin hỏi bộ phận nhân sự.")

GUIDES = {BRANCH_TOOLS: GUIDE_TOOLS, BRANCH_KNOWLEDGE: GUIDE_KNOWLEDGE}

# --- nhánh quy chế (HTA-16 dùng) ---------------------------------------------

KNOWLEDGE_NO_GROUND_REPLY = (
    "Tôi chưa tìm thấy căn cứ trong tài liệu quy chế để trả lời câu này. "
    "Anh/chị vui lòng hỏi bộ phận nhân sự để có câu trả lời chính xác.")
KNOWLEDGE_UNAVAILABLE_REPLY = (
    "Tôi tạm thời chưa tra được tài liệu quy chế. Anh/chị vui lòng thử lại sau hoặc hỏi bộ phận "
    "nhân sự. Các câu hỏi về số dư và đơn nghỉ vẫn dùng bình thường.")


def provider_reply(exc: LlmError, branch: str | None = None) -> tuple[str, str]:
    """Trả ``(mã lỗi, câu tiếng Việt)`` cho một lỗi nhà cung cấp.

    ``branch`` là nhánh đang chạy khi lỗi xảy ra (``Orchestrator`` gắn vào ``exc.branch``);
    ``None`` nghĩa là lỗi ngay ở bước phân loại, chưa biết người dùng hỏi gì.
    Không dùng ``str(exc)``: nội dung lỗi gốc có thể chứa chi tiết kỹ thuật.
    """
    guide = GUIDES.get(branch, GUIDE_ANY)
    # Thứ tự quan trọng: các lớp con trước LlmError chung.
    if isinstance(exc, LlmNotConfigured):
        status = STATUS_NOT_CONFIGURED
    elif isinstance(exc, LlmAuthError):
        status = STATUS_AUTH
    elif isinstance(exc, LlmTimeout):
        status = STATUS_TIMEOUT
    elif isinstance(exc, LlmRateLimited):
        status = STATUS_RATE_LIMITED
    else:
        status = STATUS_PROVIDER_ERROR
    return exc.code, f"{status} {guide}"


def internal_reply() -> tuple[str, str]:
    """Câu cho lỗi lập trình bất ngờ. Mã riêng ``INTERNAL_ERROR`` (SDS 7.3, Phụ lục A) để quản trị
    không nhầm với lỗi của nhà cung cấp AI; người dùng vẫn nhận cùng một câu dự phòng."""
    return "INTERNAL_ERROR", f"{STATUS_PROVIDER_ERROR} {GUIDE_ANY}"
