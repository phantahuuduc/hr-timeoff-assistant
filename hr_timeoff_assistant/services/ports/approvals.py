"""Cổng: đơn nghỉ đang chờ **người đang hỏi** duyệt và tóm tắt ngữ cảnh 4 chỉ số
(HTA-26, HTA-27, HTA-74, DEC-14, SDS 2.1.2).

Tách khỏi ``LeavePort`` vì đây là dữ liệu của người khác. Không phương thức nào nhận mã nhân viên hay mã
người duyệt, và không có phương thức duyệt hay từ chối đơn (BR-01, BR-03).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from ..domain.team_absence_warning import TeamLoad

SUMMARY_MARKER = "[Tóm tắt ngữ cảnh duyệt đơn]"


@dataclass(frozen=True)
class PendingApproval:
    """Một đơn đang chờ người hỏi duyệt. Không có lý do nghỉ.

    Có họ tên nên chỉ hiện cho người hỏi, không gửi ra dịch vụ AI (DEC-16)."""

    employee_name: str
    leave_type: str
    date_from: date
    date_to: date
    number_of_days: float
    requested_on: date  # ngày gửi đơn, theo múi giờ người hỏi
    second_approval: bool  # đơn hai cấp, đã qua lần duyệt đầu
    url: str  # đường dẫn nội bộ mở form đơn


@dataclass(frozen=True)
class TeamRequest:
    """Một đơn đã xong việc của nhân viên: đã rút, đã hủy, đã duyệt hay bị từ chối. Không có lý do nghỉ (DEC-22).

    Có họ tên nên chỉ hiện cho người hỏi, không gửi ra dịch vụ AI (DEC-16)."""

    employee_name: str
    leave_type: str
    date_from: date
    date_to: date
    number_of_days: float
    done: str  # "đã rút", "đã hủy", "đã duyệt" hoặc "bị từ chối"
    done_on: date  # theo múi giờ người hỏi
    done_by: str = ""  # người bấm rút hay duyệt; trống khi Odoo không lưu


@dataclass(frozen=True)
class ApprovalSummary:
    """Bốn chỉ số ngữ cảnh của một đơn nghỉ chờ duyệt (toàn bộ do ORM tính, HTA-27)."""

    leave_type: str
    requires_allocation: bool
    remaining_balance: float | None  # None khi loại phép không yêu cầu cấp phép
    recent_approved_count: int  # số đơn đã duyệt trong 90 ngày gần nhất
    overlapping_colleagues_count: int  # số đồng nghiệp cùng phòng nghỉ trùng ngày (không kèm lý do)
    min_notice_days: int  # số ngày báo trước tối thiểu trên loại phép
    actual_notice_days: int  # số ngày báo trước thực tế
    request_unit: str = "day"  # "day", "half_day" hoặc "hour" từ hr.leave.type.request_unit

    @property
    def is_late_notice(self) -> bool:
        return self.min_notice_days > 0 and self.actual_notice_days < self.min_notice_days


class ApprovalPort(ABC):
    @abstractmethod
    def pending(self) -> list[PendingApproval]:
        """Đơn đang chờ và hệ thống cho phép người hỏi duyệt lúc này, sắp theo ngày bắt đầu nghỉ.

        Không gồm đơn của chính người hỏi, trừ khi họ được đặt làm người duyệt của chính mình."""

    @abstractmethod
    def team_requests(self, state: str, date_from: date | None, date_to: date | None,
                      limit: int) -> list[TeamRequest]:
        """Đơn người hỏi được đọc trong Odoo, việc mới nhất trước. ``state``: xem ``domain.team_request_question``.

        Có ngày thì lấy đơn được rút (duyệt, từ chối) trong khoảng đó, hoặc xin nghỉ chạm khoảng đó: "hôm nay có ai rút
        đơn không" và "đơn nghỉ tuần sau có ai rút không" đều hay gặp."""

    @abstractmethod
    def summary(self, leave_id: int, *, as_of: date | None = None) -> ApprovalSummary:
        """Tính 4 chỉ số ngữ cảnh duyệt đơn cho bản ghi ``hr.leave`` có ``id = leave_id``."""

    @abstractmethod
    def post_summary(self, leave_id: int, html_body: str) -> bool:
        """Đăng ghi chú tóm tắt lên chatter khi đơn đang ở trạng thái ``confirm`` (idempotent)."""

    @abstractmethod
    def team_load(self, leave_id: int) -> TeamLoad:
        """Mỗi ngày làm việc của đơn có bao nhiêu người cùng phòng nghỉ, tính cả người xin nghỉ (HTA-74).

        Đơn đã bị từ chối hoặc hủy, hay người xin nghỉ chưa có phòng ban: trả ``TeamLoad()`` rỗng."""

    @abstractmethod
    def post_team_warning(self, leave_id: int, html_body: str) -> bool:
        """Đăng cảnh báo lên chatter của đơn và báo quản lý trực tiếp. Mỗi đơn chỉ đăng một lần."""
