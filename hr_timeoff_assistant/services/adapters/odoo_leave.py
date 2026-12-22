"""Cài đặt cổng ``LeavePort`` bằng ``hr_holidays`` (DEC-14, SDS 2.1).

Truy vết: HTA-54 → REQ-LEAVE-03, REQ-FUNC-02 → SDS 2.1, 4.6 → T-LEAVE-02. Căn cứ POC-01, POC-16.

Mọi câu lệnh ORM trên dữ liệu nghỉ phép nằm ở đây, chạy bằng quyền người hỏi, không ``sudo()``.
Không tự cộng trừ ngày, không tự bỏ cuối tuần hay ngày lễ: mọi quy tắc đó đã nằm trong
``hr_holidays``, viết lại là tạo ra nguồn sự thật thứ hai (Nguyên tắc 1).

Ghi chú Odoo 19 (đã đọc mã nguồn nhánh 19.0, ``addons/hr_holidays/models/hr_leave.py``):

- ``request_unit_half`` **không còn là ô người dùng bật tắt**. Nó là trường tính ra, đúng khi
  loại phép có ``request_unit == 'half_day'``. Nửa ngày thể hiện qua cặp
  ``request_date_from_period`` / ``request_date_to_period`` nhận ``'am'`` hoặc ``'pm'``.
- Với loại phép tính theo ngày (``'day'``), Odoo bỏ qua hai trường buổi và làm tròn lên số ngày.
  Vì vậy kết quả trả kèm ``half_day_applied`` để thẻ xác nhận biết yêu cầu nửa ngày có được
  áp dụng thật không, thay vì lặng lẽ tính thành cả ngày.
"""

from __future__ import annotations

from ..domain.leave_request import LeaveCalculatorError, LeaveDuration
from ..ports.leave import LeaveBalance, LeavePort


class OdooLeave(LeavePort):
    def __init__(self, env):
        self.env = env

    def _employee(self):
        """Nhân viên của chính người hỏi, **không** nhận từ tham số.

        Lý do: ``number_of_days`` là trường tính có lưu, mà Odoo 19 chạy trường tính có lưu bằng
        quyền hệ thống (``compute_sudo`` mặc định bằng ``store``, ``odoo/orm/fields.py``). Nếu nhận
        ``employee_id`` từ ngoài, truyền nhân viên của người khác vẫn tính ra số, không báo lỗi quyền.

        Nhân viên thường không có quyền trên ``hr.employee``, nhưng Odoo 19 tự chuyển sang đọc
        ``hr.employee.public`` khi thiếu quyền, nên ``env.user.employee_id`` vẫn đọc được."""
        employee = self.env.user.employee_id
        if not employee:
            raise LeaveCalculatorError("NO_EMPLOYEE")
        return employee

    def balances(self, on):
        employee = self._employee()
        types = self.env["hr.leave.type"].search([("requires_allocation", "=", True)])
        # Hàm chính thức của hr_holidays: đã tính phép cộng dồn, hết hạn và đơn chờ duyệt (DEC-07).
        data = types.get_allocation_data(employee, on).get(employee, [])
        return [
            LeaveBalance(
                leave_type=name,
                allocated=info["max_leaves"],
                taken=info["leaves_taken"],
                pending=info["leaves_requested"],
                remaining=info["virtual_remaining_leaves"],
            )
            for name, info, *_ in data if info["max_leaves"]
        ]

    def duration(self, leave_type_id, request):
        # Bản ghi ảo chạy đủ các hàm tính của hr_holidays (lịch làm việc, ngày lễ, nửa ngày) nhưng
        # không ghi gì xuống cơ sở dữ liệu, nên số ngày chắc chắn trùng với đơn thật (POC-16).
        leave = self.env["hr.leave"].new({
            "employee_id": self._employee().id,
            "holiday_status_id": leave_type_id,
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
