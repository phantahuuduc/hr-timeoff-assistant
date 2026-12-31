"""Cổng: dữ liệu nghỉ phép của **chính người đang hỏi** (DEC-14, SDS 2.1.2).

Không phương thức nào nhận mã nhân viên, nên tầng ứng dụng không thể hỏi hộ người khác.
Không có phương thức duyệt hay từ chối đơn (BR-01).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

from ..domain.leave_request import LeaveDuration, LeaveRequest


@dataclass(frozen=True)
class LeaveBalance:
    leave_type: str
    allocated: float
    taken: float
    pending: float  # đã nộp, đang chờ duyệt
    remaining: float  # đã trừ cả phần chờ duyệt
    request_unit: str = "day"  # "day", "half_day" hoặc "hour" từ hr.leave.type.request_unit


@dataclass(frozen=True)
class LeaveTypeInfo:
    """Loại phép người hỏi được dùng để lập đơn (HTA-63)."""

    name: str
    request_unit: str  # "day", "half_day" hoặc "hour" như hr.leave.type của Odoo 19
    requires_allocation: bool
    id: int = 0  # để hỏi duration() và lưu bản nháp; không gửi cho mô hình (HTA-23)
    min_notice_days: int = 0  # số ngày báo trước tối thiểu để cảnh báo nộp muộn (HTA-73)


@dataclass(frozen=True)
class PublicHoliday:
    """Ngày lễ theo lịch làm việc của người hỏi, ngày đã quy về múi giờ của họ (HTA-63)."""

    name: str
    date_from: date
    date_to: date


@dataclass(frozen=True)
class OwnLeave:
    """Một đơn nghỉ của chính người hỏi (HTA-20)."""

    leave_type: str
    date_from: date
    date_to: date
    state: str  # mã của hr.leave; nhãn tiếng Việt ở domain.leave_request.LEAVE_STATE_LABELS


@dataclass(frozen=True)
class LeaveRecord:
    """Một dòng trong danh sách đơn của chính người hỏi, đủ mọi trạng thái (HTA-21).

    ``waiting_for`` là họ tên người khác nên chỉ hiện cho người hỏi, không gửi ra dịch vụ AI (DEC-16)."""

    id: int
    leave_type: str
    date_from: date
    date_to: date
    number_of_days: float
    state: str  # mã của hr.leave; nhãn tiếng Việt ở domain.leave_request.LEAVE_STATE_LABELS
    url: str
    waiting_for: tuple[str, ...] = ()  # rỗng khi đơn không còn chờ ai, hoặc Odoo chưa đặt người duyệt


@dataclass(frozen=True)
class TeamAbsence:
    """Một khoảng nghỉ của đồng nghiệp cùng phòng (HTA-64). Không có loại phép hay lý do (BR-08).

    Có họ tên nên chỉ hiện cho người hỏi, không gửi ra dịch vụ AI (DEC-16)."""

    employee_name: str
    date_from: date
    date_to: date


class LeavePort(ABC):
    @abstractmethod
    def balances(self, on: date) -> list[LeaveBalance]:
        """Số dư từng loại phép tại một ngày."""

    @abstractmethod
    def granted_types(self, date_from: date, date_to: date) -> list[str]:
        """Tên loại phép có phân bổ đã duyệt bắt đầu trong khoảng này, để biết phép năm mới đã được cấp chưa."""

    @abstractmethod
    def duration(self, leave_type_id: int, request: LeaveRequest) -> LeaveDuration:
        """Số ngày hệ thống nghỉ phép sẽ ghi vào đơn. Không tạo đơn.

        Loại phép người này không dùng được: ``LeaveCalculatorError("INVALID_LEAVE_TYPE")``.
        Khoảng chỉ có ngày nghỉ hoặc ngày lễ: 0 ngày, không phải lỗi."""

    @abstractmethod
    def leave_types(self, date_from: date | None = None, date_to: date | None = None) -> list[LeaveTypeInfo]:
        """Loại phép dùng được để lập đơn, lọc như ô chọn loại phép trên form đơn nghỉ của Odoo.

        Loại cần cấp phép thì phải có phân bổ chạm vào khoảng ngày xin nghỉ. Không nêu ngày: xét từ đầu năm nay tới
        hết năm sau, để cuối tháng 12 vẫn thấy phép của năm sau."""

    @abstractmethod
    def ungranted_types(self, date_from: date | None = None, date_to: date | None = None) -> list[LeaveTypeInfo]:
        """Các loại cần cấp phép mà người hỏi không có phân bổ nào trong khoảng đó."""

    @abstractmethod
    def public_holidays(self, date_from: date, date_to: date) -> list[PublicHoliday]:
        """Ngày lễ chạm vào khoảng [date_from, date_to] (tính theo ngày ở múi giờ người hỏi),
        sắp theo ngày bắt đầu."""

    @abstractmethod
    def missing_holidays(self, date_from: date, date_to: date) -> list[PublicHoliday]:
        """Ngày lễ theo luật rơi vào ngày làm việc trong khoảng mà lịch công ty chưa có (HTA-65, DEC-20). Khác rỗng thì
        ``duration`` và ``working_days`` đang tính thừa: không lập đơn, không trả lời bằng con số đó."""

    @abstractmethod
    def uses_builtin_holidays(self) -> bool:
        """Công ty còn dùng bảng ngày lễ Việt Nam có sẵn trong module không. Tắt thì chỉ theo lịch nhân sự nhập, để luật
        đổi mà module chưa cập nhật thì trợ lý vẫn theo đúng lịch mới (DEC-22)."""

    @abstractmethod
    def mandatory_days(self, date_from: date, date_to: date) -> list[PublicHoliday]:
        """Ngày công ty bắt buộc đi làm (Ngày nghỉ → Cấu hình → Ngày bắt buộc) áp dụng cho người hỏi và chạm vào khoảng,
        sắp theo ngày bắt đầu. Odoo không nhận đơn nghỉ rơi vào các ngày này, trừ đơn do nhân sự tự gửi."""

    @abstractmethod
    def working_days(self, date_from: date, date_to: date) -> float:
        """Số ngày làm việc trong khoảng theo lịch của người hỏi, đã trừ ngày nghỉ hằng tuần và ngày lễ.

        Không trừ đơn nghỉ người hỏi đã có: đơn trùng được báo riêng qua ``own_leaves``."""

    @abstractmethod
    def own_leaves(self, date_from: date, date_to: date) -> list[OwnLeave]:
        """Đơn chờ duyệt hoặc đã duyệt của người hỏi chạm vào khoảng, sắp theo ngày bắt đầu."""

    @abstractmethod
    def my_requests(self, states: Collection[str], date_from: date | None, date_to: date | None,
                    limit: int) -> list[LeaveRecord]:
        """Đơn của người hỏi, ngày nghỉ gần nhất lên trước. ``states`` rỗng: mọi trạng thái. Ngày để None: không
        chặn đầu đó; có ngày thì lấy mọi đơn chạm vào khoảng."""

    @abstractmethod
    def my_request(self, leave_id: int) -> LeaveRecord | None:
        """Một đơn của người hỏi. None khi không có đơn đó hoặc đơn của người khác, kể cả khi người hỏi là quản lý
        hay nhân sự đọc được đơn ấy (HTA-25)."""

    @abstractmethod
    def colleagues_off(self, date_from: date, date_to: date) -> int:
        """Số đồng nghiệp cùng phòng có đơn chờ duyệt hoặc đã duyệt chạm vào khoảng. Mỗi người tính một
        lần. Người hỏi chưa thuộc phòng ban nào: 0. Chỉ trả con số để không lộ ai nghỉ (BR-08)."""

    @abstractmethod
    def team_absences(self, date_from: date, date_to: date) -> list[TeamAbsence]:
        """Khoảng nghỉ chờ duyệt hoặc đã duyệt của đồng nghiệp cùng phòng chạm vào khoảng, sắp theo ngày
        bắt đầu rồi tới tên. Người hỏi chưa có phòng ban: ``LeaveCalculatorError("NO_DEPARTMENT")``."""
