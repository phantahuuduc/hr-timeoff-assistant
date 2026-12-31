"""Nạp ngày lễ Việt Nam vào ngày nghỉ chung của công ty (HTA-65, DEC-12, DEC-20, BR-14).

Truy vết: HTA-65 → REQ-LEAVE-03, REQ-FUNC-08, BR-07, BR-14 → SRS 1.2.1 (F-08), SDS 5.4.2 → T-FUNC-08.

Odoo tự trừ ngày lễ khi tính số ngày nghỉ, với điều kiện ngày lễ có trong ``resource.calendar.leaves``. Quên nạp thì
01/01 bị trừ vào phép năm mà không ai hay. Vì vậy hệ thống tự nạp khi cài, khi nâng cấp và mỗi ngày một lần
(``data/vietnam_holidays.xml``); nút trên danh sách để nhân sự nạp lại ngày đã xóa.

Nút chạy bằng quyền người bấm: chỉ nhân sự phụ trách nghỉ phép ghi được bảng này. ``sudo()`` chỉ dùng để đọc và ghi
một tham số hệ thống cho biết năm nào đã nạp, không đụng dữ liệu cá nhân.
"""
import logging
from datetime import date, datetime, time, timedelta

import pytz
from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services.domain.holiday_periods import holiday_periods, is_announced, missing_holidays, years_to_load

VN_TZ = "Asia/Ho_Chi_Minh"
PARAM_BUILTIN = "hr_timeoff_assistant.vn_holiday_table"  # tắt khi luật đổi mà module chưa cập nhật (DEC-23)
PARAM_LOADED = "hr_timeoff_assistant.vn_holidays_loaded_%s"  # theo mã công ty, ví dụ "2027:day_du,2028:chac_chan"

_logger = logging.getLogger(__name__)


def _utc(day, at):
    return pytz.timezone(VN_TZ).localize(datetime.combine(day, at)).astimezone(pytz.utc).replace(tzinfo=None)


def _marker(year):
    """Có thông báo mới thì nhãn đổi, nên năm đó được nạp thêm một lần cho đủ."""
    return f"{year}:{'day_du' if is_announced(year) else 'chac_chan'}"


class ResourceCalendarLeaves(models.Model):
    _inherit = "resource.calendar.leaves"

    def action_load_vietnam_holidays(self):
        """Nạp năm nay và hai năm tới. Ngày đã có thì bỏ qua, nên bấm lại không tạo trùng.

        Không gắn ``@api.model``: nút trên danh sách luôn gửi kèm mã các dòng đang chọn, kể cả khi không chọn gì."""
        company = self.env.company
        if not self._vietnam_table_enabled():
            raise UserError(
                "Bảng ngày lễ Việt Nam có sẵn đang tắt, nên trợ lý chỉ theo lịch anh/chị tự nhập. Anh/chị bấm Mới để "
                "thêm ngày lễ. Muốn nạp theo bảng có sẵn, quản trị viên bật lại trong Settings → Trợ lý nghỉ phép.")
        if not self._on_vietnam_time(company):
            calendar = company.resource_calendar_id
            raise UserError(
                f"Lịch làm việc \"{calendar.name or company.name}\" đang đặt múi giờ {calendar.tz or 'trống'}. "
                f"Anh/chị đổi múi giờ của lịch này thành {VN_TZ} rồi nạp lại, nếu không ngày lễ sẽ bị lệch.")
        years = years_to_load(fields.Date.context_today(self))
        created = self.env[self._name]
        for year in years:
            created |= self._load_vietnam_holidays(company, year)
        when = ", ".join(map(str, years))
        if created:
            message = f"Đã nạp {len(created)} dòng ngày nghỉ của năm {when}. Đổi bộ lọc sang năm đó để xem."
        else:
            message = f"Ngày lễ năm {when} đã có đủ, không nạp thêm."
        waiting = ", ".join(str(year) for year in years if not is_announced(year))
        if waiting:
            message += f" Năm {waiting} chưa có thông báo lịch nghỉ, nên mới nạp những ngày chắc chắn được nghỉ."
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success" if created else "info",
                "message": message,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    @api.model
    def _auto_load_vietnam_holidays(self):
        """Chạy khi cài, khi nâng cấp module và mỗi ngày một lần. Mỗi năm chỉ tự nạp một lần: nhân sự xóa ngày nghỉ bù
        theo phương án riêng của công ty thì hôm sau không tự thêm lại."""
        if not self._vietnam_table_enabled():
            return
        for company in self.env["res.company"].search([]):
            problem = self._vietnam_holiday_problem(company)
            if problem:
                _logger.warning("Chưa tự nạp ngày lễ Việt Nam cho công ty mã %s. %s", company.id, problem)
                continue
            done = self._vietnam_holidays_loaded(company)
            for year in years_to_load(fields.Date.context_today(self)):
                if _marker(year) not in done:
                    self._load_vietnam_holidays(company, year)

    @api.model
    def _missing_vietnam_holidays(self, company, calendar, date_from, date_to):
        """Ngày lễ trong khoảng mà lịch công ty chưa có (``HolidayDay``). Còn thiếu thì không được nhận đơn."""
        if not self._uses_vietnam_table(company):
            return []
        return missing_holidays(
            date_from, date_to, today=fields.Date.context_today(self),
            weekly_rest_days=self._weekly_rest_days(calendar or company.resource_calendar_id),
            on_calendar=self._days_on_calendar(company, date_from, date_to, calendar),
            loaded_years={int(marker.split(":")[0]) for marker in self._vietnam_holidays_loaded(company)})

    # --- từng bước ------------------------------------------------------------

    @api.model
    def _vietnam_holiday_problem(self, company):
        """Vì sao ngày lễ chưa tự nạp cho công ty này, kèm cách sửa. Rỗng là không vướng gì.

        Dữ liệu mẫu của Odoo khai công ty ở United States: bỏ qua trong im lặng thì đơn nghỉ 01/01 vẫn trừ phép
        mà không ai biết vì sao. Câu này hiện ở trang cài đặt và ghi vào log máy chủ."""
        if not self._vietnam_table_enabled():
            return ""
        problems = []
        if not self._follows_vietnam_law(company):
            problems.append(
                f"Công ty đang khai quốc gia {company.country_id.name} nên hệ thống không tự nạp ngày lễ Việt Nam và "
                "không chặn đơn nghỉ khi lịch thiếu ngày lễ. Công ty ở Việt Nam thì vào Settings → Users & Companies → "
                "Companies, đổi Country thành Vietnam.")
        if not self._on_vietnam_time(company):
            problems.append(
                f"Lịch làm việc của công ty đang đặt múi giờ {company.resource_calendar_id.tz or 'trống'}, "
                f"cần đổi thành {VN_TZ}.")
        if problems:
            problems.append(
                "Đổi xong, vào Time Off → Configuration → Public Holidays, bấm \"Nạp ngày lễ Việt Nam\".")
        return " ".join(problems)

    @api.model
    def _vietnam_table_enabled(self):
        return self.env["ir.config_parameter"].sudo().get_param(PARAM_BUILTIN) != "False"

    @api.model
    def _uses_vietnam_table(self, company):
        return self._vietnam_table_enabled() and self._follows_vietnam_law(company)

    @api.model
    def _follows_vietnam_law(self, company):
        """Chưa khai quốc gia thì coi là Việt Nam, vì module viết cho công ty ở Việt Nam."""
        return not company.country_id or company.country_id.code == "VN"

    @api.model
    def _on_vietnam_time(self, company):
        """Ngày lễ lưu theo giờ UTC. Lịch công ty lệch giờ Việt Nam thì ngày lễ nhảy sang hôm trước, số ngày nghỉ sai.
        So độ lệch chứ không so tên, vì "Asia/Saigon" cũng là giờ Việt Nam."""
        tz = pytz.timezone(company.resource_calendar_id.tz or "UTC")
        return tz.utcoffset(datetime(2027, 1, 1)) == timedelta(hours=7)

    @api.model
    def _vietnam_holidays_loaded(self, company):
        value = self.env["ir.config_parameter"].sudo().get_param(PARAM_LOADED % company.id) or ""
        return {marker for marker in value.split(",") if marker}

    @api.model
    def _days_on_calendar(self, company, date_from, date_to, calendar=None):
        """Các ngày nghỉ chung đã có trong khoảng. ``calendar``: chỉ tính dòng áp dụng cho lịch làm việc này."""
        domain = [
            ("resource_id", "=", False),
            ("company_id", "=", company.id),
            ("date_from", "<=", _utc(date_to, time(23, 59, 59))),
            ("date_to", ">=", _utc(date_from, time.min)),
        ]
        if calendar:
            domain.append(("calendar_id", "in", (False, calendar.id)))
        tz = pytz.timezone(VN_TZ)
        days = set()
        for leave in self.search(domain):
            first, last = (pytz.utc.localize(moment).astimezone(tz).date()
                           for moment in (leave.date_from, leave.date_to))
            days.update(first + timedelta(days=n) for n in range((last - first).days + 1))
        return days

    def _load_vietnam_holidays(self, company, year):
        loaded = self._days_on_calendar(company, date(year, 1, 1), date(year, 12, 31))
        created = self.create([{
            "name": period.name,
            "company_id": company.id,
            "date_from": _utc(period.date_from, time.min),
            "date_to": _utc(period.date_to, time(23, 59, 59)),
        } for period in holiday_periods(year, self._weekly_rest_days(company.resource_calendar_id), loaded)])
        done = self._vietnam_holidays_loaded(company) | {_marker(year)}
        self.env["ir.config_parameter"].sudo().set_param(PARAM_LOADED % company.id, ",".join(sorted(done)))
        return created

    @api.model
    def _weekly_rest_days(self, calendar):
        """Ngày trong tuần không có ca làm (0 là thứ Hai). Lịch linh hoạt không khai ca: coi như nghỉ T7, CN."""
        worked = {int(line.dayofweek) for line in calendar.attendance_ids
                  if line._is_work_period()}
        return set(range(7)) - worked if worked else {5, 6}
