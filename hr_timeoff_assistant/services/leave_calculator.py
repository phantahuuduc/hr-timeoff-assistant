"""Quy đổi khoảng ngày nghỉ ra số ngày theo đúng cách Odoo tính.

Truy vết: HTA-54 → REQ-LEAVE-03 (F-08) → SDS 3.2, 4.6 (cột ``number_of_days`` của bản nháp)
→ T-LEAVE-02. Căn cứ POC-16.

Thẻ xác nhận (HTA-23) phải hiện số ngày *trước khi* đơn tồn tại, và con số đó phải trùng
với con số Odoo ghi vào đơn khi người dùng bấm xác nhận (HTA-24). Cách duy nhất chắc trùng
là hỏi chính Odoo: dựng một bản ghi ảo ``hr.leave.new({...})`` rồi đọc ``number_of_days``.
Bản ghi ảo chạy đủ các hàm tính của ``hr_holidays`` (lịch làm việc theo ``hr.version``,
ngày lễ trong ``resource.calendar.leaves``, nửa ngày, nhân viên giờ linh hoạt) nhưng không
ghi gì xuống cơ sở dữ liệu.

Không tự cộng trừ ngày, không tự bỏ cuối tuần hay ngày lễ: mọi quy tắc đó đã nằm trong
``hr.leave._get_durations`` của Odoo 19, viết lại là tạo ra nguồn sự thật thứ hai (Nguyên tắc 1).

Tệp chia hai phần, theo khung hexagon (SDS 2.1.1):

- ``validate_request`` — Python thuần, không cần Odoo. Chặn đầu vào sai trước khi chạm ORM,
  vì ngày tháng ở đây thường đến từ mô hình ngôn ngữ, là dữ liệu không tin cậy.
- ``compute_leave_duration`` — hỏi Odoo qua ``env`` được truyền vào. Tệp không ``import odoo``
  ở mức mô-đun, nên phần kiểm tra đầu vào test được không cần Docker.

Ghi chú Odoo 19 (đã đọc mã nguồn nhánh 19.0, ``addons/hr_holidays/models/hr_leave.py``):

- ``request_unit_half`` **không còn là ô người dùng bật tắt**. Nó là trường tính ra, đúng khi
  loại phép có ``request_unit == 'half_day'``. Nửa ngày thể hiện qua cặp
  ``request_date_from_period`` / ``request_date_to_period`` nhận ``'am'`` hoặc ``'pm'``.
- Với loại phép tính theo ngày (``'day'``), Odoo bỏ qua hai trường buổi và làm tròn lên số ngày.
  Vì vậy kết quả trả kèm ``half_day_applied`` để thẻ xác nhận biết yêu cầu nửa ngày có được
  áp dụng thật không, thay vì lặng lẽ tính thành cả ngày.
- ``hr.leave.new()`` **không** kiểm tra loại phép: ``None`` vẫn ra 1 ngày, ID không tồn tại ném
  ``MissingError`` kèm tên model, loại đã lưu trữ hay của công ty khác vẫn tính ra số. Loại phép
  sẽ do mô hình chọn (HTA-23), nên phải tự kiểm tra trước, trả mã ``INVALID_LEAVE_TYPE``.
- Khoảng chỉ có thứ Bảy, Chủ nhật hoặc ngày lễ cho ra **0 ngày**, không báo lỗi. Hàm trả nguyên
  số 0; HTA-23 quyết định nói gì với người dùng.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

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
    "INVALID_LEAVE_TYPE": "Loại nghỉ phép này không dùng được cho anh/chị. Anh/chị chọn lại loại nghỉ phép giúp.",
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


def _usable_leave_type(env, employee, leave_type_id: int):
    """Loại phép mà nhân viên này được dùng, hoặc ném ``INVALID_LEAVE_TYPE``.

    ``search`` thay vì ``browse`` để có cùng bộ lọc với ô chọn loại phép của Odoo: bỏ loại đã
    lưu trữ (``active_test``) và áp record rule ``hr_holidays_status_rule_multi_company``.
    Rule đó lọc theo các công ty *đang chọn* của người dùng, không theo công ty của nhân viên,
    nên kiểm tra thêm công ty ở dưới. Không ``sudo()``: người không đọc được loại phép thì
    cũng không được dùng nó.
    """
    leave_type = env["hr.leave.type"].search([("id", "=", leave_type_id)], limit=1)
    if not leave_type:
        raise LeaveCalculatorError("INVALID_LEAVE_TYPE")
    if leave_type.company_id and leave_type.company_id != employee.company_id:
        raise LeaveCalculatorError("INVALID_LEAVE_TYPE")
    return leave_type


def compute_leave_duration(env, leave_type_id: int, date_from, date_to,
                           date_from_period: str = "am", date_to_period: str = "pm") -> LeaveDuration:
    """Số ngày và số giờ Odoo sẽ ghi vào đơn của **chính người gọi**, tính trên bản ghi ảo,
    không tạo ``hr.leave``.

    ``env`` là env của người dùng đang hỏi, không ``sudo()``. Nhân viên lấy từ
    ``env.user.employee_id``, **không** nhận từ tham số. Lý do: ``number_of_days`` là trường
    tính có lưu, mà Odoo 19 chạy trường tính có lưu bằng quyền hệ thống
    (``compute_sudo`` mặc định bằng ``store``, ``odoo/orm/fields.py``). Nếu nhận
    ``employee_id`` từ ngoài, truyền nhân viên của người khác vẫn tính ra số, không báo lỗi
    quyền. Lấy từ ``env.user`` thì hàm không thể bị dùng để tính cho người khác.

    Nhân viên thường không có quyền trên ``hr.employee``, nhưng ``hr.employee`` của Odoo 19
    tự chuyển sang đọc ``hr.employee.public`` khi thiếu quyền (``_search``, ``fetch``), nên
    ``env.user.employee_id`` vẫn đọc được. ``tests/test_leave_calculator.py`` chạy bằng quyền
    nhân viên thường để giữ đúng điều này.
    """
    request = validate_request(date_from, date_to, date_from_period, date_to_period)
    validate_leave_type_id(leave_type_id)
    employee = env.user.employee_id
    if not employee:
        raise LeaveCalculatorError("NO_EMPLOYEE")
    leave_type = _usable_leave_type(env, employee, leave_type_id)
    leave = env["hr.leave"].new({
        "employee_id": employee.id,
        "holiday_status_id": leave_type.id,
        "request_date_from": request.date_from,
        "request_date_to": request.date_to,
        "request_date_from_period": request.date_from_period,
        "request_date_to_period": request.date_to_period,
    })
    return LeaveDuration(
        number_of_days=float(leave.number_of_days),
        number_of_hours=float(leave.number_of_hours),
        request_unit=leave.leave_type_request_unit or "day",
        half_day_applied=bool(leave.request_unit_half),
    )
