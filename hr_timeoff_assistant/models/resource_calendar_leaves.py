"""Nút nạp ngày lễ Việt Nam vào ngày nghỉ chung của công ty (HTA-65, DEC-12, BR-14).

Truy vết: HTA-65 → REQ-LEAVE-03, REQ-FUNC-08, BR-14 → SRS 1.2.1 (F-08), SDS 5.4.2 → T-FUNC-08.

Odoo tự trừ ngày lễ khi tính số ngày nghỉ, với điều kiện ngày lễ có trong ``resource.calendar.leaves``. Chạy
bằng quyền người bấm, không ``sudo()``: chỉ nhân sự phụ trách nghỉ phép ghi được bảng này.
"""
from datetime import date, datetime, time, timedelta

import pytz
from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services.domain.holiday_periods import announced_years, holiday_periods

VN_TZ = "Asia/Ho_Chi_Minh"


class ResourceCalendarLeaves(models.Model):
    _inherit = "resource.calendar.leaves"

    def action_load_vietnam_holidays(self):
        """Nạp mọi năm đã có thông báo lịch nghỉ. Ngày đã có thì bỏ qua, nên bấm lại không tạo trùng.

        Không gắn ``@api.model``: nút trên danh sách luôn gửi kèm mã các dòng đang chọn, kể cả khi không chọn gì."""
        company = self.env.company
        calendar = company.resource_calendar_id
        # Ngày lễ lưu theo giờ UTC. Lịch công ty lệch giờ Việt Nam thì ngày lễ nhảy sang hôm trước, số ngày nghỉ
        # sai. So độ lệch chứ không so tên, vì "Asia/Saigon" cũng là giờ Việt Nam.
        if pytz.timezone(calendar.tz or "UTC").utcoffset(datetime(2027, 1, 1)) != timedelta(hours=7):
            raise UserError(
                f"Lịch làm việc \"{calendar.name or company.name}\" đang đặt múi giờ {calendar.tz or 'trống'}. "
                f"Anh/chị đổi múi giờ của lịch này thành {VN_TZ} rồi nạp lại, nếu không ngày lễ sẽ bị lệch.")
        years = announced_years(fields.Date.context_today(self))
        created = self.env[self._name]
        for year in years:
            created |= self._load_vietnam_holidays(company, year)
        when = ", ".join(map(str, years))
        if created:
            message = f"Đã nạp {len(created)} dòng ngày nghỉ của năm {when}. Đổi bộ lọc sang năm đó để xem."
        elif years:
            message = f"Ngày lễ năm {when} đã có đủ, không nạp thêm."
        else:
            message = "Chưa có thông báo lịch nghỉ lễ cho năm nay và các năm sau, nên chưa nạp gì."
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success" if created else "info",
                "message": message,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def _load_vietnam_holidays(self, company, year):
        tz = pytz.timezone(VN_TZ)

        def utc(day, at):
            return tz.localize(datetime.combine(day, at)).astimezone(pytz.utc).replace(tzinfo=None)

        existing = self.search([
            ("resource_id", "=", False),
            ("company_id", "=", company.id),
            ("date_from", "<=", utc(date(year, 12, 31), time(23, 59, 59))),
            ("date_to", ">=", utc(date(year, 1, 1), time.min)),
        ])
        loaded = set()
        for leave in existing:
            first, last = (pytz.utc.localize(moment).astimezone(tz).date()
                           for moment in (leave.date_from, leave.date_to))
            loaded.update(first + timedelta(days=n) for n in range((last - first).days + 1))
        return self.create([{
            "name": period.name,
            "company_id": company.id,
            "date_from": utc(period.date_from, time.min),
            "date_to": utc(period.date_to, time(23, 59, 59)),
        } for period in holiday_periods(year, self._weekly_rest_days(company), loaded)])

    @api.model
    def _weekly_rest_days(self, company):
        """Ngày trong tuần không có ca làm (0 là thứ Hai). Lịch linh hoạt không khai ca: coi như nghỉ T7, CN."""
        worked = {int(line.dayofweek) for line in company.resource_calendar_id.attendance_ids
                  if line._is_work_period()}
        return set(range(7)) - worked if worked else {5, 6}
