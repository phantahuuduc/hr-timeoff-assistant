"""Luật kiểm tra một khoảng ngày xin nghỉ. Python thuần, không biết gì về Odoo.

Truy vết: HTA-54 → REQ-LEAVE-03 (F-08) → SDS 2.1, 4.6 → T-LEAVE-02.

Tách từ ``services/leave_calculator.py`` theo DEC-14. Chặn đầu vào sai trước khi hỏi Odoo, vì
ngày tháng ở đây thường đến từ mô hình ngôn ngữ, là dữ liệu không tin cậy. Phần hỏi Odoo nằm
ở ``adapters/odoo_leave.py``, đứng sau cổng ``ports/leave.py``.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, TypeVar

from .leave_type_mention import same_kind

PERIODS = ("am", "pm")
# Một đơn hơn một năm gần như chắc chắn là mô hình đọc nhầm năm. Chặn sớm thay vì
# bắt Odoo tính lịch làm việc cho cả năm rồi mới phát hiện.
MAX_SPAN_DAYS = 366

ERROR_MESSAGES = {
    "INVALID_DATE": "Ngày nghỉ không hợp lệ. Anh/chị vui lòng nêu rõ ngày, tháng, năm.",
    "DATE_RANGE_INVERTED": "Ngày kết thúc đang trước ngày bắt đầu. Anh/chị kiểm tra lại giúp.",
    "RANGE_TOO_LONG": "Khoảng nghỉ dài hơn một năm. Anh/chị kiểm tra lại năm của ngày kết thúc.",
    "INVALID_PERIOD": "Buổi nghỉ chỉ nhận buổi sáng hoặc buổi chiều.",
    "PERIOD_INVERTED": "Trong cùng một ngày, không thể bắt đầu từ buổi chiều và kết thúc vào buổi sáng.",
    "NO_EMPLOYEE": "Tài khoản của anh/chị chưa gắn với hồ sơ nhân viên. Anh/chị liên hệ phòng Nhân sự.",
    "NO_DEPARTMENT": (
        "Hồ sơ của anh/chị chưa có phòng ban nên tôi chưa tra được lịch nghỉ của đồng nghiệp. "
        "Anh/chị liên hệ phòng Nhân sự."),
    "INVALID_LEAVE_TYPE": "Loại nghỉ phép này không dùng được cho anh/chị. Anh/chị chọn lại loại nghỉ phép giúp.",
}


# Câu báo lưu vào hội thoại khi người dùng bấm gửi đơn (HTA-24), và bản gửi lại cho mô hình ở các câu sau. Bản sau
# không nói trạng thái: đơn có thể vừa được duyệt mà mô hình thì chép luôn "đang chờ duyệt" (HTA-72).
# ``SUBMITTED`` trùng chữ với thông báo mà khung chat hiện ngay lúc bấm (chat_panel.js, successMessage).
SUBMITTED = "Đã gửi đơn nghỉ, đơn đang chờ duyệt."
SUBMITTED_BEFORE = "Đã gửi đơn nghỉ."
CREATED = "Đã tạo đơn nghỉ."  # loại phép không cần duyệt
WITHDRAWN = "Đã rút đơn nghỉ."
CANCELLED = "Đã hủy, chưa có đơn nào được gửi."  # bấm Hủy trên thẻ; trùng chữ với chat_panel.js
# Câu trả lời đi kèm thẻ xác nhận.
CARD_READY = "Tôi đã lập sẵn đơn nghỉ, anh/chị xem lại giúp rồi bấm xác nhận nếu đúng."
# Sau các câu này thì việc cũ đã xong: đơn kế tiếp là đơn mới, không lấy lại loại phép của đơn trước (HTA-72).
REQUEST_DONE = (SUBMITTED_BEFORE, SUBMITTED, CREATED, WITHDRAWN)

# Đơn còn hiệu lực: chờ duyệt hoặc đã duyệt. Đơn bị từ chối hay đã hủy không chiếm ngày nào.
ACTIVE_LEAVE_STATES = ("confirm", "validate1", "validate")
# Chưa duyệt xong nên còn rút được (DEC-09).
WAITING_LEAVE_STATES = ("confirm", "validate1")
# Trạng thái ``hr.leave`` của Odoo 19 theo cách nói với người dùng.
LEAVE_STATE_LABELS = {
    "confirm": "chờ duyệt",
    "validate1": "chờ duyệt lần hai",
    "validate": "đã duyệt",
    "refuse": "bị từ chối",
    "cancel": "đã hủy",
    "withdrawn": "đã rút",  # Odoo xóa đơn khi rút; dấu vết ở hr.timeoff.assistant.withdrawal (DEC-22)
}


class LeaveCalculatorError(ValueError):
    """Đầu vào không hợp lệ. ``code`` là mã ổn định để controller và test so khớp."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(ERROR_MESSAGES[code])


@dataclass(frozen=True)
class LeaveRequest:
    """Đầu vào đã kiểm tra và chuẩn hóa."""

    date_from: date
    date_to: date
    date_from_period: str
    date_to_period: str


@dataclass(frozen=True)
class LeaveDuration:
    """Kết quả Odoo tính trên bản ghi ảo."""

    number_of_days: float
    number_of_hours: float
    request_unit: str        # đơn vị của loại phép: 'day', 'half_day' hoặc 'hour'
    half_day_applied: bool   # True khi Odoo thật sự tính theo buổi sáng / chiều
    starts_at: datetime | None = None  # giờ vào ca đầu và tan ca cuối, UTC không kèm múi giờ (HTA-23)
    ends_at: datetime | None = None


def _as_date(value) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise LeaveCalculatorError("INVALID_DATE")


def validate_request(date_from, date_to, date_from_period: str = "am",
                     date_to_period: str = "pm") -> LeaveRequest:
    """Kiểm tra đầu vào, không chạm Odoo. Nhận ``date`` hoặc chuỗi ISO ``YYYY-MM-DD``."""
    start = _as_date(date_from)
    end = _as_date(date_to)
    if end < start:
        raise LeaveCalculatorError("DATE_RANGE_INVERTED")
    if (end - start).days + 1 > MAX_SPAN_DAYS:
        raise LeaveCalculatorError("RANGE_TOO_LONG")
    if date_from_period not in PERIODS or date_to_period not in PERIODS:
        raise LeaveCalculatorError("INVALID_PERIOD")
    if start == end and date_from_period == "pm" and date_to_period == "am":
        raise LeaveCalculatorError("PERIOD_INVERTED")
    return LeaveRequest(start, end, date_from_period, date_to_period)


def validate_leave_type_id(leave_type_id) -> int:
    """Chỉ nhận số nguyên dương. ``bool`` bị loại vì ``True`` cũng là ``int`` trong Python."""
    if isinstance(leave_type_id, bool) or not isinstance(leave_type_id, int) or leave_type_id <= 0:
        raise LeaveCalculatorError("INVALID_LEAVE_TYPE")
    return leave_type_id


def describe_range(start: date, end: date) -> str:
    return f"ngày {start:%d/%m/%Y}" if start == end else f"từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}"


class _Named(Protocol):
    name: str


NamedT = TypeVar("NamedT", bound=_Named)


def _plain(text: str) -> str:
    """Bỏ dấu, hoa thường và khoảng trắng thừa: "phep nam" vẫn khớp "Phép năm"."""
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def match_leave_type(wanted: str, leave_types: Iterable[NamedT]) -> NamedT | None:
    """Loại phép người dùng muốn nói tới, hoặc None khi không có hay có nhiều hơn một (HTA-23).

    Thử khớp cả tên trước, rồi một phần tên, cuối cùng là cách gọi khác của cùng một loại: người dùng nói
    "phép năm" còn Odoo mặc định đặt tên "Paid Time Off" (HTA-85). Không chọn bừa loại gần giống nhất: sai
    loại phép là trừ nhầm số dư."""
    leave_types = list(leave_types)
    target = _plain(wanted)
    if not target:
        return None
    # Mô hình hay chép cả động từ: "nghỉ phép năm" là loại "Phép năm".
    bare = target.removeprefix("nghi ")
    for matches in (lambda name: name == target, lambda name: name == bare,
                    lambda name: f" {target} " in f" {name} ",
                    lambda name: same_kind(target, name)):
        found = [t for t in leave_types if matches(_plain(t.name))]
        if found:
            return found[0] if len(found) == 1 else None
    return None
