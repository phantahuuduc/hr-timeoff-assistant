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
- ``hr.leave.new()`` **không** kiểm tra loại phép: ``None`` vẫn ra 1 ngày, ID không tồn tại ném
  ``MissingError`` kèm tên model, loại đã lưu trữ hay của công ty khác vẫn tính ra số. Loại phép
  sẽ do mô hình chọn (HTA-23), nên phải tự kiểm tra trước, trả mã ``INVALID_LEAVE_TYPE``.
- Khoảng chỉ có thứ Bảy, Chủ nhật hoặc ngày lễ cho ra **0 ngày**, không báo lỗi. Hàm trả nguyên
  số 0; HTA-23 quyết định nói gì với người dùng.
"""

from __future__ import annotations

from datetime import date, datetime, time

from odoo import fields

from ..domain.leave_request import (
    ACTIVE_LEAVE_STATES,
    WAITING_LEAVE_STATES,
    LeaveCalculatorError,
    LeaveDuration,
    validate_leave_type_id,
)
from ..ports.leave import (
    LeaveBalance,
    LeavePort,
    LeaveRecord,
    LeaveTypeInfo,
    OwnLeave,
    PublicHoliday,
    TeamAbsence,
)

# Màn hình đơn của tôi trong Odoo 19: action ``hr_leave_action_new_request``.
MY_LEAVES_URL = "/odoo/time-off"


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

    def _usable_leave_type(self, employee, leave_type_id):
        """Loại phép mà nhân viên này được dùng, hoặc ném ``INVALID_LEAVE_TYPE``.

        ``search`` thay vì ``browse`` để có cùng bộ lọc với ô chọn loại phép của Odoo: bỏ loại đã
        lưu trữ (``active_test``) và áp record rule ``hr_holidays_status_rule_multi_company``.
        Rule đó lọc theo các công ty *đang chọn* của người dùng, không theo công ty của nhân viên,
        nên kiểm tra thêm công ty ở dưới. Không ``sudo()``: người không đọc được loại phép thì
        cũng không được dùng nó."""
        leave_type = self.env["hr.leave.type"].search([("id", "=", leave_type_id)], limit=1)
        if not leave_type:
            raise LeaveCalculatorError("INVALID_LEAVE_TYPE")
        if leave_type.company_id and leave_type.company_id != employee.company_id:
            raise LeaveCalculatorError("INVALID_LEAVE_TYPE")
        return leave_type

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
                request_unit=info["request_unit"],
            )
            for name, info, *_ in data if info["max_leaves"]
        ]

    def granted_types(self, date_from, date_to):
        allocations = self.env["hr.leave.allocation"].search([
            ("employee_id", "=", self._employee().id), ("state", "=", "validate"),
            ("date_from", ">=", date_from), ("date_from", "<=", date_to)])
        return allocations.holiday_status_id.mapped("name")

    def duration(self, leave_type_id, request):
        validate_leave_type_id(leave_type_id)
        employee = self._employee()
        leave_type = self._usable_leave_type(employee, leave_type_id)
        # Bản ghi ảo chạy đủ các hàm tính của hr_holidays (lịch làm việc, ngày lễ, nửa ngày) nhưng
        # không ghi gì xuống cơ sở dữ liệu, nên số ngày chắc chắn trùng với đơn thật (POC-16).
        leave = self.env["hr.leave"].new({
            "employee_id": employee.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": request.date_from,
            "request_date_to": request.date_to,
            "request_date_from_period": request.date_from_period,
            "request_date_to_period": request.date_to_period,
        })
        days, hours = self._working_time(employee, leave)
        return LeaveDuration(
            number_of_days=float(days),
            number_of_hours=float(hours),
            request_unit=leave.leave_type_request_unit or "day",
            half_day_applied=bool(leave.request_unit_half),
            starts_at=leave.date_from or None,
            ends_at=leave.date_to or None,
        )

    def leave_types(self, date_from=None, date_to=None):
        """HTA-63. Lọc đúng như ô chọn loại phép trên form đơn nghỉ của Odoo 19 (``hr_leave.py``, domain của
        ``holiday_status_id``): loại không cần cấp phép, hoặc loại đang có phân bổ còn hiệu lực."""
        return self._own_types(date_from, date_to)[0]

    def ungranted_types(self, date_from=None, date_to=None):
        return self._own_types(date_from, date_to)[1]

    def _own_types(self, date_from, date_to):
        """Loại phép dùng được và loại chưa được cấp.

        Không nêu ngày thì ``has_valid_allocation`` của Odoo chỉ xét năm hiện tại (``_search_valid``): cuối tháng 12
        xin nghỉ cho năm sau, phép năm sau đã cấp mà vẫn bị coi là chưa có. Vì vậy phải truyền khoảng ngày vào
        context như form của Odoo. Lấy giờ giữa ngày để đổi múi giờ không nhảy sang ngày khác."""
        employee = self._employee()
        year = fields.Date.context_today(self.env.user).year
        first, last = date_from or date(year, 1, 1), date_to or date_from or date(year + 1, 12, 31)
        # Record rule lọc theo các công ty đang chọn, không theo công ty của nhân viên (như duration).
        every = self.env["hr.leave.type"].search([]).filtered(
            lambda lt: not lt.company_id or lt.company_id == employee.company_id)
        granted = self.env["hr.leave.type"].with_context(
            employee_id=employee.id, tz=employee._get_tz() or "UTC",
            default_date_from=f"{first} 05:00:00", default_date_to=f"{last} 05:00:00",
        ).search([("requires_allocation", "=", True), ("has_valid_allocation", "=", True)])
        usable = every.filtered(lambda lt: not lt.requires_allocation or lt.id in granted.ids)
        return tuple([
            LeaveTypeInfo(name=lt.name, request_unit=lt.request_unit or "day",
                          requires_allocation=bool(lt.requires_allocation), id=lt.id,
                          min_notice_days=int(lt.min_notice_days or 0))
            for lt in types
        ] for types in (usable, every - usable))

    def public_holidays(self, date_from, date_to):
        """HTA-63. Dùng chính hàm của Odoo 19, ``hr.employee._get_public_holidays`` (``hr_holidays``):
        ``resource.calendar.leaves`` chung của công ty, theo lịch làm việc của nhân viên. Nhân viên
        thường đọc được ngày lễ chung nhờ record rule ``resource_calendar_leaves_rule_group_user_create``
        của module ``resource``, nên không cần ``sudo()``."""
        import pytz  # có sẵn trong Odoo

        employee = self._employee()
        tz = pytz.timezone(employee._get_tz() or "UTC")

        def local_date(utc_naive):
            return pytz.utc.localize(utc_naive).astimezone(tz).date()

        holidays = employee._get_public_holidays(*self._utc_bounds(employee, date_from, date_to)).sorted("date_from")
        return [PublicHoliday(name=h.name, date_from=local_date(h.date_from), date_to=local_date(h.date_to))
                for h in holidays]

    def missing_holidays(self, date_from, date_to):
        employee = self._employee()
        missing = self.env["resource.calendar.leaves"]._missing_vietnam_holidays(
            employee.company_id or self.env.company, employee.resource_calendar_id, date_from, date_to)
        return [PublicHoliday(name=h.name, date_from=h.day, date_to=h.day) for h in missing]

    def uses_builtin_holidays(self):
        company = self._employee().company_id or self.env.company
        return self.env["resource.calendar.leaves"]._uses_vietnam_table(company)

    def mandatory_days(self, date_from, date_to):
        """Có áp dụng cho người hỏi hay không là do Odoo trả lời, bằng đúng trường nó dùng để từ chối đơn
        (``has_mandatory_day``). Không gọi ``_get_mandatory_days``: hàm đó đọc chức danh, nhân viên thường bị từ chối
        quyền."""
        employee = self._employee()
        days = self.env["hr.leave.mandatory.day"].search([
            ("start_date", "<=", date_to), ("end_date", ">=", date_from),
            ("resource_calendar_id", "in", (False, employee.resource_calendar_id.id)),
            "|", ("department_ids", "=", False), ("department_ids", "parent_of", employee.department_id.ids),
        ], order="start_date, id")

        def applies(day):
            return self.env["hr.leave"].new({
                "employee_id": employee.id,
                "holiday_status_id": self.env["hr.leave.type"].new({"request_unit": "day"}),
                "request_date_from": max(day.start_date, date_from),
                "request_date_to": min(day.end_date, date_to),
            }).has_mandatory_day

        return [PublicHoliday(name=day.name, date_from=day.start_date, date_to=day.end_date)
                for day in days if applies(day)]

    @staticmethod
    def _utc_bounds(employee, date_from, date_to):
        """Đầu và cuối khoảng theo UTC. Odoo lưu giờ UTC, nên phải quy ranh giới ngày theo múi giờ của
        nhân viên: 01/01 ở Việt Nam bắt đầu từ 17:00 ngày 31/12 theo UTC."""
        import pytz  # có sẵn trong Odoo

        tz = pytz.timezone(employee._get_tz() or "UTC")
        return tuple(tz.localize(datetime.combine(day, at)).astimezone(pytz.utc).replace(tzinfo=None)
                     for day, at in ((date_from, time.min), (date_to, time.max)))

    def _working_time(self, employee, virtual):
        """Số ngày và số giờ làm việc của một đơn nghỉ ảo, tính cả những ngày đã có đơn khác.

        Đơn đã duyệt của chính người hỏi cũng nằm trong lịch vắng mặt, nên ``number_of_days`` của bản
        ghi ảo trừ luôn những ngày đó: hỏi ba ngày mà đã có đơn duyệt hai ngày thì ra 1.
        ``_get_durations`` bỏ qua lịch vắng mặt của các đơn nằm trong tập bản ghi đang tính, nên đưa
        các đơn đó vào cùng tập để có đúng số ngày. Trùng lịch là việc của ``own_leaves``."""
        own = self._own_active_leaves(employee, virtual.request_date_from, virtual.request_date_to)
        return (virtual + own)._get_durations()[virtual.id]

    def _own_active_leaves(self, employee, date_from, date_to):
        return self.env["hr.leave"].search([
            ("employee_id", "=", employee.id),
            ("state", "in", ACTIVE_LEAVE_STATES),
            ("request_date_from", "<=", date_to),
            ("request_date_to", ">=", date_from),
        ], order="request_date_from, id")

    def _colleagues_domain(self, employee, date_from, date_to):
        """Đơn của đồng nghiệp cùng phòng trong ``hr.leave.report.calendar``: nhân viên không đọc được
        ``hr.leave`` của người khác (DEC-08). Báo cáo này có cả đơn bị từ chối nên phải tự lọc trạng thái.
        Nơi gọi phải chặn trước trường hợp chưa có phòng ban: so với ``False`` sẽ khớp mọi người như vậy."""
        start, end = self._utc_bounds(employee, date_from, date_to)
        return [
            ("department_id", "=", employee.department_id.id),
            ("employee_id", "!=", employee.id),
            ("employee_id.active", "=", True),
            ("state", "in", ACTIVE_LEAVE_STATES),
            ("start_datetime", "<", end),
            ("stop_datetime", ">", start),
        ]

    def working_days(self, date_from, date_to):
        """HTA-20. Bản ghi ảo như ``duration``, với loại phép ảo tính theo ngày vì lúc này người dùng
        chưa chọn loại phép."""
        employee = self._employee()
        virtual = self.env["hr.leave"].new({
            "employee_id": employee.id,
            "holiday_status_id": self.env["hr.leave.type"].new({"request_unit": "day"}),
            "request_date_from": date_from,
            "request_date_to": date_to,
        })
        days, _hours = self._working_time(employee, virtual)
        return float(days)

    def own_leaves(self, date_from, date_to):
        """HTA-20. Lọc theo nhân viên chứ không dựa riêng vào record rule: quản lý và cán bộ nhân sự
        đọc được đơn của người khác, mà đây chỉ hỏi đơn của chính họ."""
        return [
            OwnLeave(leave_type=leave.holiday_status_id.name, date_from=leave.request_date_from,
                     date_to=leave.request_date_to, state=leave.state)
            for leave in self._own_active_leaves(self._employee(), date_from, date_to)
        ]

    def my_requests(self, states, date_from, date_to, limit):
        """HTA-21. Lọc theo nhân viên như ``own_leaves``. Người đang chờ duyệt hỏi thẳng Odoo: quản lý hay nhân sự
        tùy loại phép và tùy đơn đang ở lần duyệt nào."""
        domain = [("employee_id", "=", self._employee().id)]
        if states:
            domain.append(("state", "in", list(states)))
        if date_from:
            domain.append(("request_date_to", ">=", date_from))
        if date_to:
            domain.append(("request_date_from", "<=", date_to))
        leaves = self.env["hr.leave"].search(domain, order="request_date_from desc, id desc", limit=limit)
        return [self._record(leave) for leave in leaves]

    def my_request(self, leave_id):
        """HTA-25. ``search`` theo nhân viên thay vì ``browse``: đơn của người khác coi như không có."""
        leave = self.env["hr.leave"].search(
            [("id", "=", leave_id), ("employee_id", "=", self._employee().id)], limit=1)
        return self._record(leave) if leave else None

    @staticmethod
    def _record(leave):
        return LeaveRecord(
            id=leave.id,
            leave_type=leave.holiday_status_id.name,
            date_from=leave.request_date_from,
            date_to=leave.request_date_to,
            number_of_days=leave.number_of_days,
            state=leave.state,
            url=f"{MY_LEAVES_URL}/{leave.id}",
            waiting_for=tuple(leave._get_responsible_for_approval().mapped("name"))
            if leave.state in WAITING_LEAVE_STATES else (),
        )

    def colleagues_off(self, date_from, date_to):
        """HTA-20. Để cơ sở dữ liệu đếm, không kéo tên ai lên bộ nhớ."""
        employee = self._employee()
        if not employee.department_id:
            return 0
        [(count,)] = self.env["hr.leave.report.calendar"]._read_group(
            self._colleagues_domain(employee, date_from, date_to), aggregates=["employee_id:count_distinct"])
        return count

    def team_absences(self, date_from, date_to):
        """HTA-64. Chỉ đọc tên và hai mốc giờ của báo cáo; loại phép và lý do đã bị Odoo giới hạn cho
        nhóm nhân sự, ở đây cán bộ nhân sự hỏi cũng không trả (BR-08)."""
        import pytz  # có sẵn trong Odoo

        employee = self._employee()
        if not employee.department_id:
            raise LeaveCalculatorError("NO_DEPARTMENT")
        tz = pytz.timezone(employee._get_tz() or "UTC")

        def day(moment):
            return pytz.utc.localize(moment).astimezone(tz).date()

        rows = self.env["hr.leave.report.calendar"].search(self._colleagues_domain(employee, date_from, date_to))
        absences = [TeamAbsence(row.employee_id.name, day(row.start_datetime), day(row.stop_datetime)) for row in rows]
        return sorted(absences, key=lambda a: (a.date_from, a.employee_name, a.date_to))
