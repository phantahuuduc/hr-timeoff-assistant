"""Nói lại từng dòng nhật ký bằng lời của người làm nhân sự (REQ-OBS-01, SDS 6.5). Python thuần.

Nhật ký ghi tên hàm và mã lỗi để người lập trình tra. Ở buổi demo ngày 31/12/2026, mentor nhận xét là nhân sự đọc
``prepare_leave_request`` hay ``DATES_UNCLEAR`` thì không hiểu. Tên hàm và mã vẫn lưu, màn hình thì hiện câu ở đây.

Thêm công cụ hay mã lỗi mới mà quên viết câu thì ``services/tests/test_log_labels.py`` báo đỏ.
"""

from __future__ import annotations

from datetime import date
from typing import Any

OTHER = "other"
ACTIVITIES = {
    "get_leave_balance": "Xem số ngày phép còn lại",
    "get_leave_types": "Xem các loại nghỉ phép",
    "get_public_holidays": "Xem ngày nghỉ lễ",
    "get_my_leave_requests": "Xem đơn nghỉ của chính mình",
    "get_team_absences": "Xem ai trong nhóm đang nghỉ",
    "get_pending_approvals": "Xem đơn đang chờ duyệt",
    "get_team_leave_requests": "Xem đơn đã rút, đã duyệt, bị từ chối của nhân viên",
    "check_leave_conflict": "Kiểm tra ngày định nghỉ có vướng gì không",
    "prepare_leave_request": "Soạn đơn nghỉ để nhân viên xem lại",
    "submit_leave_request": "Gửi đơn nghỉ",
    "cancel_leave_draft": "Bỏ đơn vừa soạn, không gửi",
    "cancel_leave_request": "Tìm đơn để rút",
    "withdraw_leave_request": "Rút đơn nghỉ",
    "identity_check": "Hỏi thông tin của người khác",
    "chat_send": "Nhắn cho trợ lý",
    "classify": "Đọc hiểu câu hỏi",
    "generate": "Soạn câu trả lời",
    "knowledge": "Trả lời theo quy chế",
    "tools": "Trả lời theo dữ liệu nghỉ phép",
    "hr.timeoff.assistant.conversation": "Quản trị xem danh sách hội thoại của người khác",
    "hr.timeoff.assistant.message": "Quản trị đọc tin nhắn của người khác",
    "hr.timeoff.assistant.draft": "Quản trị xem đơn nháp của người khác",
    "unknown_tool": "Trợ lý chọn nhầm việc không có",
    OTHER: "Việc khác",
}

DONE, ASKED, NOT_DONE, REFUSED, TROUBLE = "done", "asked", "not_done", "refused", "trouble"
OUTCOMES = {
    DONE: "Đã xong",
    ASKED: "Đã hỏi lại",
    NOT_DONE: "Chưa làm được",
    REFUSED: "Không được phép",
    TROUBLE: "Sự cố hệ thống",
}
SELF_CORRECTED = "Trợ lý hiểu chưa đúng ý và tự làm lại. Không cần xử lý."
CALL_ADMIN = "Báo người quản trị hệ thống nếu lặp lại nhiều lần."
REASONS = {
    # Trợ lý thiếu thông tin nên hỏi lại người dùng: chuyện bình thường, không phải lỗi.
    "DATES_UNCLEAR": (ASKED, "Người dùng chưa nói rõ nghỉ ngày nào."),
    "LEAVE_TYPE_UNCLEAR": (ASKED, "Người dùng chưa nói rõ loại nghỉ."),
    "LEAVE_UNCLEAR": (ASKED, "Có nhiều đơn giống nhau, cần người dùng chọn một đơn."),
    # Không hợp lệ theo dữ liệu hay quy định. Người dùng đã được báo lý do.
    "INVALID_LEAVE_TYPE": (NOT_DONE, "Loại nghỉ được hỏi không có trong Odoo."),
    "PARTIAL_DAY_NOT_SUPPORTED": (NOT_DONE, "Trợ lý chưa lập đơn nghỉ nửa ngày. Người dùng tự tạo ở mục Ngày nghỉ."),
    "INVALID_DATE": (NOT_DONE, "Ngày không có thật trên lịch."),
    "INVALID_YEAR": (NOT_DONE, "Năm được hỏi nằm ngoài khoảng tra được."),
    "DATE_RANGE_INVERTED": (NOT_DONE, "Ngày kết thúc đứng trước ngày bắt đầu."),
    "RANGE_TOO_LONG": (NOT_DONE, "Khoảng ngày quá dài."),
    "PAST_DATE": (NOT_DONE, "Ngày xin nghỉ đã qua."),
    "INVALID_PERIOD": (NOT_DONE, "Buổi nghỉ không hợp lệ."),
    "PERIOD_INVERTED": (NOT_DONE, "Buổi kết thúc đứng trước buổi bắt đầu."),
    "NO_WORKING_DAY": (NOT_DONE, "Khoảng ngày xin nghỉ không có ngày làm việc nào."),
    "NO_ALLOCATION": (NOT_DONE, "Nhân viên chưa được cấp phép cho loại nghỉ này."),
    "OVER_BALANCE": (NOT_DONE, "Không đủ ngày phép."),
    "LEAVE_OVERLAP": (NOT_DONE, "Trùng với một đơn nghỉ khác."),
    "HOLIDAYS_NOT_LOADED": (NOT_DONE, "Lịch của công ty chưa có đủ ngày lễ nên chưa lập đơn được. "
                                      "Nhân sự cần nhập ngày lễ của năm đó."),
    "MANDATORY_DAY": (NOT_DONE, "Ngày xin nghỉ rơi vào ngày công ty bắt buộc đi làm."),
    "LEAVE_VALIDATION_FAILED": (NOT_DONE, "Odoo không nhận đơn, thường vì hết phép, trùng đơn hoặc rơi vào ngày bắt "
                                          "buộc đi làm. Người dùng đã được báo lý do."),
    "LEAVE_NOT_FOUND": (NOT_DONE, "Không còn đơn này, có thể đã rút trước đó."),
    "LEAVE_NOT_WITHDRAWABLE": (NOT_DONE, "Đơn không còn chờ duyệt nên không rút được."),
    "DRAFT_EXPIRED": (NOT_DONE, "Người dùng để quá lâu mới bấm nút, đơn vừa soạn đã hết hạn."),
    "DRAFT_ALREADY_PROCESSED": (NOT_DONE, "Đơn vừa soạn đã được gửi hoặc đã bỏ trước đó."),
    "NO_EMPLOYEE": (NOT_DONE, "Tài khoản chưa gắn với hồ sơ nhân viên. Nhân sự cần gắn trong mục Nhân viên."),
    "NO_DEPARTMENT": (NOT_DONE, "Nhân viên chưa được xếp phòng ban. Nhân sự cần xếp trong mục Nhân viên."),
    "RATE_LIMITED": (NOT_DONE, "Người dùng hỏi quá nhiều trong một giờ, cần đợi rồi hỏi tiếp."),
    "INVALID_ARGUMENTS": (NOT_DONE, SELF_CORRECTED),
    "UNEXPECTED_ARGUMENT": (NOT_DONE, SELF_CORRECTED),
    "UNKNOWN_TOOL": (NOT_DONE, SELF_CORRECTED),
    "NOT_SUPPORTED": (NOT_DONE, "Trợ lý chưa làm được việc này."),
    # Chặn đúng quy tắc bảo mật.
    "NOT_FOR_SELF": (REFUSED, "Câu hỏi về dữ liệu riêng của người khác. Trợ lý đã từ chối, không lộ thông tin nào."),
    "TOOL_NOT_ALLOWED": (REFUSED, "Tài khoản này không có quyền xem hoặc làm việc đó."),
    "FORBIDDEN": (REFUSED, "Người dùng mở đơn hoặc hội thoại không phải của mình."),
    # Hỏng thật, cần người quản trị xem.
    "TOOL_FAILED": (TROUBLE, f"Trợ lý gặp lỗi khi đọc dữ liệu Odoo. {CALL_ADMIN}"),
    "INTERNAL_ERROR": (TROUBLE, f"Trợ lý gặp lỗi. {CALL_ADMIN}"),
    "UNKNOWN_ERROR": (TROUBLE, f"Lỗi chưa rõ nguyên nhân. {CALL_ADMIN}"),
    "PROVIDER_ERROR": (TROUBLE, f"Dịch vụ AI gặp sự cố. {CALL_ADMIN}"),
    "PROVIDER_TIMEOUT": (TROUBLE, f"Dịch vụ AI trả lời quá chậm. {CALL_ADMIN}"),
    "PROVIDER_RATE_LIMITED": (TROUBLE, f"Dịch vụ AI đang quá tải. {CALL_ADMIN}"),
    "PROVIDER_BAD_RESPONSE": (TROUBLE, f"Dịch vụ AI trả lời sai dạng. {CALL_ADMIN}"),
    "PROVIDER_AUTH_ERROR": (TROUBLE, "Dịch vụ AI không nhận khóa truy cập hoặc tài khoản hết tiền. Báo ngay người quản "
                                     "trị hệ thống."),
    "PROVIDER_NOT_CONFIGURED": (TROUBLE, "Chưa cài đặt dịch vụ AI. Báo ngay người quản trị hệ thống."),
}
REQUEST_STATES = {
    "pending": "đơn chờ duyệt", "approved": "đơn đã duyệt", "refused": "đơn bị từ chối", "cancelled": "đơn đã hủy",
    "withdrawn": "đơn đã rút", "all": "mọi đơn",
}


def activity(operation: str | None) -> str:
    return operation if operation in ACTIVITIES else OTHER


def outcome(success: bool, error_code: str | None) -> str:
    if success:
        return DONE
    return REASONS.get(error_code or "", (TROUBLE,))[0]


def reason(success: bool, error_code: str | None) -> str:
    if success:
        return ""
    return REASONS.get(error_code or "", REASONS["UNKNOWN_ERROR"])[1]


def details(arguments: Any) -> str:
    """Tham số đã lọc, viết thành lời. Phần bị che thì bỏ qua: nhật ký không giữ nội dung người dùng viết (BR-11)."""
    if not isinstance(arguments, dict):
        return ""
    parts = [
        REQUEST_STATES.get(str(arguments.get("state")), ""),
        _period(arguments.get("date_from"), arguments.get("date_to")),
        f"đơn số {arguments['leave_id']}" if isinstance(arguments.get("leave_id"), int) else "",
    ]
    text = ", ".join(part for part in parts if part)
    return text[:1].upper() + text[1:]


def _period(first: Any, last: Any) -> str:
    start, end = _day(first), _day(last)
    if start and end and start != end:
        return f"từ {start} đến {end}"
    return f"ngày {start or end}" if start or end else ""


def _day(value: Any) -> str:
    try:
        return f"{date.fromisoformat(value):%d/%m/%Y}"
    except (TypeError, ValueError):
        return ""
