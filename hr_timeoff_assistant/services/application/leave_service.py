"""Ca sử dụng: người dùng bấm nút trên thẻ xác nhận đơn nghỉ (HTA-24, UC-03, SDS 2.4, 7.4).

Truy vết: HTA-24 → REQ-FUNC-05, REQ-LEAVE-02, BR-02, BR-09, BR-11 → SDS 2.4, 3.3.7, 7.4 → T-FUNC-04,
T-FUNC-05, T-FUNC-06, T-SEC-07.

HTA-83: ``waiting_card`` dựng lại thẻ của bản nháp còn hạn khi người dùng tải lại trang (REQ-CHAT-03).

HTA-25: ``withdraw`` rút đơn đang chờ duyệt (REQ-FUNC-07, BR-01, DEC-09 → SDS 7.3 → T-FUNC-10, T-FUNC-11, T-FUNC-12).

Không gọi mô hình và không nhận gì từ mô hình: đầu vào duy nhất là mã bản nháp hoặc mã đơn do giao diện gửi lại.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Callable

from ..domain.holiday_periods import no_working_day_message, not_loaded_message
from ..domain.leave_request import (
    CANCELLED,
    CREATED,
    LEAVE_STATE_LABELS,
    SUBMITTED,
    WITHDRAWN,
    LeaveCalculatorError,
    validate_request,
)
from ..ports.call_log import CallLog
from ..ports.conversation import ConversationStore
from ..ports.drafts import DraftStore, StoredDraft
from ..ports.leave import LeavePort, LeaveRecord
from ..ports.leave_writer import LeaveRefused, LeaveWriter
from ..ports.session import Session
from .chat_service import ChatError
from .error_log import describe_error
from .leave_card import create_leave_action, leave_summary, withdraw_refusal

_logger = logging.getLogger(__name__)

# Không phân biệt "không tồn tại" với "không phải của bạn" (SDS 7.4.2).
FORBIDDEN = "Không mở được bản nháp này."
LEAVE_FORBIDDEN = "Tôi không tìm thấy đơn này trong các đơn của anh/chị. Có thể đơn đã được rút trước đó."
WITHDRAW_REFUSED = "Odoo không cho rút đơn này. Anh/chị mở đơn trên Odoo để xem chi tiết giúp nhé."
EXPIRED = "Thông tin đơn đã quá hạn xác nhận. Anh/chị cho tôi lập lại nhé."
ALREADY_SUBMITTED = (
    "Đơn này đã được gửi trước đó nên tôi không tạo thêm đơn mới.")
SEE_TIME_OFF = "Anh/chị xem đơn ở mục Time Off của Odoo."
ALREADY_CANCELLED = (
    "Bản nháp này đã hủy hoặc đã được thay bằng bản mới hơn nên không gửi được. "
    "Anh/chị dùng thẻ mới nhất, hoặc cho tôi lập lại nhé.")
MANDATORY_DAY = (
    "Khoảng nghỉ này có ngày công ty yêu cầu đi làm nên Odoo không nhận đơn. Anh/chị chọn ngày khác giúp nhé.")
REFUSED = (
    "Odoo không nhận đơn này. Anh/chị kiểm tra lại loại phép và ngày nghỉ, hoặc tạo đơn trực tiếp ở mục "
    "Time Off của Odoo để xem chi tiết.")


class LeaveRequestService:
    def __init__(self, session: Session, drafts: DraftStore, leave: LeavePort, writer: LeaveWriter,
                 conversations: ConversationStore, log_for: Callable[[int | None], CallLog],
                 post_summary: Callable[[int], bool]):
        self.session = session
        self.drafts = drafts
        self.leave = leave
        self.writer = writer
        self.conversations = conversations
        self.log_for = log_for  # nhật ký gắn với phiên hội thoại của bản nháp
        self.post_summary = post_summary  # đăng tóm tắt cho người duyệt lên chatter (HTA-27)

    def submit(self, draft_id: int) -> dict:
        """Tạo đơn nghỉ từ bản nháp. Mỗi bản nháp chỉ tạo được một đơn (BR-09)."""
        operation = "submit_leave_request"
        draft = self._pending(draft_id, operation)
        if draft.is_overdue:
            self.drafts.close(draft.id, "expired")
            raise self._error(operation, draft, "DRAFT_EXPIRED", EXPIRED)
        try:
            created = self.writer.create(draft)
        except LeaveCalculatorError as exc:
            raise self._error(operation, draft, "LEAVE_VALIDATION_FAILED", str(exc)) from exc
        except LeaveRefused as exc:
            # Bản nháp vẫn "pending" để người dùng xử lý nguyên nhân rồi bấm lại (SDS 7.4.2).
            raise self._error(operation, draft, "LEAVE_VALIDATION_FAILED", self._explain(draft, exc)) from exc
        self.drafts.close(draft.id, "submitted", created.id)
        self._tell_approver(created.id)
        self._save_notice(draft, SUBMITTED if created.state == "confirm" else CREATED, created.url)
        self._record(operation, draft, leave_id=created.id)
        return {
            "leave_id": created.id,
            "leave_name": f"{draft.leave_type} {_short_range(draft.date_from, draft.date_to)}",
            "url": created.url,
            "state": created.state,
        }

    def cancel(self, draft_id: int) -> dict:
        """Bỏ bản nháp. Chưa có đơn nào nên không chạm tới ``hr.leave``."""
        operation = "cancel_leave_draft"
        draft = self._pending(draft_id, operation)
        self.drafts.close(draft.id, "cancelled")
        # Câu sau của người dùng thường nói tiếp chuyện này: "tạo lại đơn vừa hủy, giảm bớt 1 ngày" (HTA-72).
        if draft.conversation_id and self.conversations.owns(draft.conversation_id):
            self.conversations.add_notice(draft.conversation_id, CANCELLED)
        self._record(operation, draft)
        return {"draft_id": draft.id, "state": "cancelled"}

    def withdraw(self, leave_id: int) -> dict:
        """Rút, tức là xóa, một đơn đang chờ duyệt của người bấm nút. Kiểm lại từ đầu, không dựa vào thẻ: đơn có thể
        vừa được duyệt trong lúc thẻ còn mở."""
        conversation_id = self.conversations.latest_open_today()  # thẻ chỉ có mã đơn, không có mã phiên
        request = self._own_request(leave_id)
        if request is None:
            raise self._withdraw_error(conversation_id, {"leave_id": leave_id}, "FORBIDDEN", LEAVE_FORBIDDEN)
        arguments = {"leave_id": request.id, "date_from": request.date_from.isoformat(),
                     "date_to": request.date_to.isoformat()}
        refusal = withdraw_refusal(request, self.session.today)
        if refusal:
            raise self._withdraw_error(conversation_id, arguments, "LEAVE_NOT_WITHDRAWABLE", refusal)
        try:
            self.writer.withdraw(request.id)
        except LeaveRefused as exc:
            raise self._withdraw_error(conversation_id, arguments, "LEAVE_NOT_WITHDRAWABLE",
                                       f"{WITHDRAW_REFUSED} {_open_link(request.url)}") from exc
        if conversation_id:
            self.conversations.add_notice(conversation_id, WITHDRAWN)
        self.log_for(conversation_id).record("tool", "withdraw_leave_request", arguments=arguments)
        return {"leave_id": request.id, "withdrawn": True}

    def waiting_card(self, conversation_id: int) -> dict | None:
        """Thẻ của bản nháp còn bấm được trong phiên, None nếu không có. Số ngày và số dư hỏi lại Odoo.

        Không dựng được thẻ thì bỏ qua: lịch sử hội thoại vẫn phải mở được."""
        try:
            with self.session.atomic():
                draft = self.drafts.waiting(conversation_id)
                if draft is None:
                    return None
                request = validate_request(draft.date_from, draft.date_to)
                duration = self.leave.duration(draft.leave_type_id, request)
                summary = leave_summary(self.leave, draft.leave_type, draft.requires_allocation,
                                        duration.request_unit, request, duration, draft.reason)
                return create_leave_action(draft.id, summary, draft.warnings)
        except Exception as exc:
            if self.session.must_retry(exc):
                raise
            _logger.warning("Không hiện lại được thẻ của phiên %s: %s", conversation_id, describe_error(exc))
            return None

    # --- từng bước ------------------------------------------------------------

    def _pending(self, draft_id: int, operation: str) -> StoredDraft:
        draft = self.drafts.lock(draft_id)
        if draft is None:
            self.log_for(None).record("tool", operation, arguments={"draft_id": draft_id}, error_code="FORBIDDEN")
            raise ChatError("FORBIDDEN", message=FORBIDDEN)
        if draft.state == "expired":
            raise self._error(operation, draft, "DRAFT_EXPIRED", EXPIRED)
        if draft.state != "pending":
            message = self._already_submitted(draft) if draft.state == "submitted" else ALREADY_CANCELLED
            raise self._error(operation, draft, "DRAFT_ALREADY_PROCESSED", message)
        return draft

    def _own_request(self, leave_id: int) -> LeaveRecord | None:
        try:
            return self.leave.my_request(leave_id)
        except LeaveCalculatorError:  # chưa có hồ sơ nhân viên thì cũng không có đơn nào
            return None

    def _withdraw_error(self, conversation_id: int | None, arguments: dict, code: str, message: str) -> ChatError:
        self.log_for(conversation_id).record("tool", "withdraw_leave_request", arguments=arguments, error_code=code)
        return ChatError(code, message=message)

    def _already_submitted(self, draft: StoredDraft) -> str:
        # Đơn đã bị xóa hoặc rút thì không còn gì để mở.
        where = _open_link(self.writer.url(draft.leave_id)) if draft.leave_id else SEE_TIME_OFF
        return f"{ALREADY_SUBMITTED} {where}"

    def _save_notice(self, draft: StoredDraft, text: str, url: str) -> None:
        """Lưu vào lịch sử để tải lại trang vẫn thấy đơn đã gửi, khỏi nhắn tạo lại (góp ý ở PR #67).

        Kiểm tra chủ phiên vì người dùng sửa được bản nháp của mình qua RPC."""
        if draft.conversation_id and self.conversations.owns(draft.conversation_id):
            self.conversations.add_notice(draft.conversation_id, f"{text} {_open_link(url)}")

    def _explain(self, draft: StoredDraft, refused: LeaveRefused) -> str:
        """Nguyên nhân bằng tiếng Việt, tra lại từ dữ liệu thay vì dịch câu lỗi của Odoo.

        Thứ tự theo độ chắc chắn: đơn trùng và ngày bắt buộc đi làm thì Odoo luôn chặn, còn thiếu số dư thì
        có loại phép vẫn cho âm."""
        overlaps = self.leave.own_leaves(draft.date_from, draft.date_to)
        if overlaps:
            leaves = "; ".join(f"{o.leave_type} {_full_range(o.date_from, o.date_to)} "
                               f"({LEAVE_STATE_LABELS.get(o.state, o.state)})" for o in overlaps)
            return f"Khoảng nghỉ này trùng với đơn anh/chị đã có: {leaves}. Odoo không nhận hai đơn trùng ngày."
        # Lịch ngày lễ đổi sau khi thẻ hiện ra.
        missing = self.leave.missing_holidays(draft.date_from, draft.date_to)
        if missing:
            return not_loaded_message(missing)
        request = validate_request(draft.date_from, draft.date_to)
        if not self.leave.duration(draft.leave_type_id, request).number_of_days:
            return no_working_day_message(self.leave.public_holidays(draft.date_from, draft.date_to))
        if refused.mandatory_day:
            return MANDATORY_DAY
        return self._short_balance(draft) or REFUSED

    def _short_balance(self, draft: StoredDraft) -> str | None:
        if not draft.requires_allocation:
            return None
        balance = next((b for b in self.leave.balances(draft.date_from) if b.leave_type == draft.leave_type), None)
        duration = self.leave.duration(draft.leave_type_id, validate_request(draft.date_from, draft.date_to))
        by_hour = duration.request_unit == "hour"
        needed = duration.number_of_hours if by_hour else duration.number_of_days
        remaining = balance.remaining if balance else 0.0
        if remaining >= needed:
            return None
        unit = "giờ" if by_hour else "ngày"
        return (f"Số dư {draft.leave_type} không đủ: đơn cần {_number(needed)} {unit}, anh/chị còn "
                f"{_number(remaining)} {unit}. Anh/chị rút ngắn khoảng nghỉ hoặc chọn loại phép khác giúp nhé.")

    def _tell_approver(self, leave_id: int) -> None:
        """Đơn đã tạo xong thì ghi chú hỏng cũng không được làm mất đơn."""
        try:
            with self.session.atomic():
                self.post_summary(leave_id)
        except Exception as exc:
            if self.session.must_retry(exc):
                raise
            _logger.warning("Không đăng được tóm tắt cho người duyệt, đơn %s: %s", leave_id, describe_error(exc))

    def _error(self, operation: str, draft: StoredDraft, code: str, message: str) -> ChatError:
        self._record(operation, draft, error_code=code)
        return ChatError(code, message=message)

    def _record(self, operation: str, draft: StoredDraft, *, leave_id: int | None = None,
                error_code: str | None = None) -> None:
        """Chỉ mã bản ghi và ngày, không có lý do nghỉ hay loại phép (BR-11)."""
        arguments = {"draft_id": draft.id, "date_from": draft.date_from.isoformat(),
                     "date_to": draft.date_to.isoformat()}
        if leave_id:
            arguments["leave_id"] = leave_id
        self.log_for(draft.conversation_id).record("tool", operation, arguments=arguments, error_code=error_code)


def _open_link(url: str) -> str:
    return f"[Mở đơn]({url})"


def _short_range(start: date, end: date) -> str:
    return f"{start:%d/%m}" if start == end else f"{start:%d/%m}–{end:%d/%m}"


def _full_range(start: date, end: date) -> str:
    return f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")
