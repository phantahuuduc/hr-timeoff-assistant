"""Cổng: bản nháp đơn nghỉ của chính người đang hỏi (HTA-23, HTA-24, SDS 2.1.2, 2.4).

Bản nháp chưa phải đơn nghỉ: lưu ở đây không tạo ``hr.leave`` (BR-02). Tạo đơn là việc của cổng
``LeaveWriter``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class NewDraft:
    leave_type_id: int
    starts_at: datetime  # giờ UTC, không kèm múi giờ, như Odoo lưu
    ends_at: datetime
    number_of_days: float
    reason: str = ""
    warnings: list[dict] = field(default_factory=list)  # [{"code": ..., "text": ...}], SDS 7.4


@dataclass(frozen=True)
class StoredDraft:
    """Bản nháp đã lưu, đọc lại lúc người dùng bấm nút trên thẻ (HTA-24)."""

    id: int
    state: str  # "pending", "submitted", "cancelled" hoặc "expired"
    is_overdue: bool  # đã quá hạn xác nhận, kể cả khi ``state`` còn là "pending"
    leave_type_id: int
    leave_type: str
    requires_allocation: bool
    date_from: date  # ngày nghỉ theo múi giờ của nhân viên
    date_to: date
    reason: str = ""
    conversation_id: int | None = None
    leave_id: int | None = None  # đơn đã tạo từ bản nháp này, nếu đơn còn
    warnings: list[dict] = field(default_factory=list)  # cảnh báo đã hiện trên thẻ lúc lập


class DraftStore(ABC):
    @abstractmethod
    def create(self, draft: NewDraft) -> int:
        """Lưu bản nháp chờ xác nhận, trả mã bản nháp. Hạn xác nhận do nơi lưu đặt (15 phút).

        Bản nháp còn chờ trước đó trong cùng phiên chuyển sang "cancelled": người dùng đổi ngày rồi bấm
        nhầm thẻ cũ thì không được ra hai đơn (HTA-24)."""

    @abstractmethod
    def waiting(self, conversation_id: int) -> StoredDraft | None:
        """Bản nháp của người hỏi trong phiên này còn chờ và còn hạn, để hiện lại thẻ (HTA-83). Chỉ đọc, không
        khóa."""

    @abstractmethod
    def last(self, here_only: bool = False) -> StoredDraft | None:
        """Bản nháp gần nhất của người hỏi trong phiên này, dù đã gửi, đã hủy hay hết hạn. Phiên này chưa có thì lấy
        bản nháp gần nhất trong 24 giờ, để "tạo lại đơn vừa hủy" dùng được cả sau khi mở phiên mới (HTA-72).
        ``here_only``: chỉ lấy trong phiên này."""

    @abstractmethod
    def lock(self, draft_id: int) -> StoredDraft | None:
        """Giữ bản nháp tới hết giao dịch rồi đọc. None khi không tồn tại hoặc không phải của người hỏi.

        Phải khóa trước khi đọc trạng thái: hai yêu cầu xác nhận cùng lúc thì yêu cầu sau phải thấy kết
        quả của yêu cầu trước (BR-09)."""

    @abstractmethod
    def close(self, draft_id: int, state: str, leave_id: int | None = None) -> None:
        """Chuyển bản nháp đang chờ sang "submitted" (kèm mã đơn), "cancelled" hoặc "expired"."""
