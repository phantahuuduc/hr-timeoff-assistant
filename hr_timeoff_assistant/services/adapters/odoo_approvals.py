"""Cài đặt cổng ``ApprovalPort`` bằng ``hr_holidays`` (HTA-26, HTA-27, HTA-74, SDS 2.1.2).

Truy vết:
- HTA-26 → REQ-APPR-02, DEC-10 → SDS 5.4.2 → T-APPR-01. Căn cứ POC-00b, POC-07.
- HTA-27 → REQ-APPR-01, DEC-07, DEC-08, BR-08 → SDS 3.2, 5.4.2 → T-APPR-02.
- HTA-74 → REQ-LEAVE-05, DEC-08, DEC-19, BR-08 → SDS 3.3.8 → T-LEAVE-03.

Chạy bằng quyền người hỏi, không ``sudo()``, không ghi đè phương thức của ``hr.leave``.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from markupsafe import Markup

from ..domain.team_absence_warning import WARNING_MARKER, TeamLoad
from ..domain.team_request_question import APPROVED, REFUSED, WITHDRAWN
from ..ports.approvals import SUMMARY_MARKER, ApprovalPort, ApprovalSummary, PendingApproval, TeamRequest

# Màn hình duyệt đơn của Odoo 19: action ``hr_leave_action_action_approve_department``.
APPROVAL_URL = "/odoo/time-off-approval"
RECENT_WINDOW_DAYS = 90
ACTIVE_STATES = ("confirm", "validate1", "validate")


class OdooApprovals(ApprovalPort):
    def __init__(self, env):
        self.env = env

    def pending(self):
        """Record rule của ``hr_holidays`` chỉ cho quản lý đọc đơn của người mà họ là ``leave_manager_id``,
        còn cán bộ nhân sự đọc được mọi đơn (DEC-10). Đọc được chưa chắc duyệt được: loại phép do nhân sự
        duyệt, hoặc đơn đã qua lần duyệt đầu, không còn chờ quản lý. Vì vậy hỏi thẳng ``can_approve``
        (duyệt lần đầu của đơn hai cấp) và ``can_validate`` của Odoo.

        Odoo cho cán bộ nhân sự duyệt cả đơn của chính mình; đơn đó không tính là đơn chờ họ duyệt."""
        import pytz  # có sẵn trong Odoo

        user = self.env.user
        tz = pytz.timezone(user.tz or "UTC")
        leaves = self.env["hr.leave"].search(
            [("state", "in", ("confirm", "validate1"))], order="request_date_from, id")
        return [
            PendingApproval(
                employee_name=leave.employee_id.name,
                leave_type=leave.holiday_status_id.name,
                date_from=leave.request_date_from,
                date_to=leave.request_date_to,
                number_of_days=leave.number_of_days,
                requested_on=pytz.utc.localize(leave.create_date).astimezone(tz).date(),
                second_approval=leave.state == "validate1",
                url=f"{APPROVAL_URL}/{leave.id}",
            )
            for leave in leaves
            if (leave.can_approve or leave.can_validate)
            and (leave.employee_id.user_id != user or leave.employee_id.leave_manager_id == user)
        ]

    def team_requests(self, state, date_from, date_to, limit):
        """Quyền xem do record rule của ``hr.leave`` và của đơn đã rút quyết định (DEC-22), ở đây không lọc thêm."""
        import pytz  # có sẵn trong Odoo

        tz = pytz.timezone(self.env.user.tz or "UTC")

        def local(moment):
            return pytz.utc.localize(moment).astimezone(tz).date()

        found = []
        if state == WITHDRAWN:
            for trace in self.env["hr.timeoff.assistant.withdrawal"].search([], order="id desc", limit=limit):
                found.append((trace.create_date, trace, "đã rút", trace.user_id.name))
        leave_state = {WITHDRAWN: "cancel", REFUSED: "refuse", APPROVED: "validate"}[state]
        done = {WITHDRAWN: "đã hủy", REFUSED: "bị từ chối", APPROVED: "đã duyệt"}[state]
        leaves = self.env["hr.leave"].search(
            [("state", "=", leave_state)], order="write_date desc, id desc", limit=limit)
        for leave in leaves:
            approver = (leave.second_approver_id or leave.first_approver_id).name if state != WITHDRAWN else ""
            found.append((leave.write_date, leave, done, approver or ""))
        found.sort(key=lambda row: row[0], reverse=True)
        rows = [TeamRequest(
            employee_name=record.employee_id.name, leave_type=record.holiday_status_id.name,
            date_from=record.request_date_from, date_to=record.request_date_to,
            number_of_days=record.number_of_days, done=label, done_on=local(moment), done_by=by,
        ) for moment, record, label, by in found]
        first, last = date_from or date.min, date_to or date.max
        return [row for row in rows
                if first <= row.done_on <= last or (row.date_from <= last and row.date_to >= first)][:limit]

    def summary(self, leave_id: int, *, as_of: date | None = None) -> ApprovalSummary:
        """Tính 4 chỉ số ngữ cảnh của một bản ghi ``hr.leave`` (HTA-27, không ``sudo()``).

        Dùng ``leave.department_id`` thay vì ``employee.department_id`` để nhân viên thường và quản lý
        trực tiếp (không có quyền đọc hồ sơ ``hr.employee``) vẫn chạy được không gặp ``AccessError``.
        """
        import pytz  # có sẵn trong Odoo

        leave = self.env["hr.leave"].browse(leave_id)
        leave.ensure_one()
        employee = leave.employee_id
        leave_type = leave.holiday_status_id
        tz = pytz.timezone(self.env.user.tz or "UTC")
        today = as_of or date.today()
        date_from = leave.request_date_from or (leave.date_from.date() if leave.date_from else today)

        # 1. Số dư phép còn lại qua API chính thức của Odoo 19 (DEC-07).
        remaining_balance = None
        if leave_type.requires_allocation:
            data = leave_type.get_allocation_data(employee, date_from).get(employee, [])
            remaining_balance = float(data[0][1]["virtual_remaining_leaves"]) if data else 0.0

        # 2. Số lần nghỉ đã duyệt trong 90 ngày gần nhất (không tính chính đơn này).
        window_start = date_from - timedelta(days=RECENT_WINDOW_DAYS)
        recent_approved_count = self.env["hr.leave"].search_count([
            ("employee_id", "=", employee.id),
            ("id", "!=", leave.id),
            ("state", "=", "validate"),
            ("request_date_to", ">=", window_start),
            ("request_date_from", "<=", date_from),
        ])

        # 3. Số đồng nghiệp đang làm việc cùng phòng nghỉ trùng ngày qua hr.leave.report.calendar (DEC-08, BR-08).
        # Flush trước khi đọc SQL view (_auto = False) để thấy các đơn vừa tạo trong cùng giao dịch.
        overlapping_colleagues_count = 0
        if leave.department_id and leave.date_from and leave.date_to:
            self.env["hr.employee"].flush_model()
            self.env["hr.leave"].flush_model()
            cal_domain = [
                ("employee_id", "!=", employee.id),
                ("employee_id.active", "=", True),
                ("department_id", "=", leave.department_id.id),
                ("state", "in", ("confirm", "validate1", "validate")),
                ("start_datetime", "<=", leave.date_to),
                ("stop_datetime", ">=", leave.date_from),
            ]
            overlaps = self.env["hr.leave.report.calendar"].search(cal_domain)
            overlapping_colleagues_count = len(set(overlaps.mapped("employee_id").ids))

        # 4. Cảnh báo nộp muộn theo min_notice_days trên hr.leave.type (HTA-06), tính theo múi giờ người dùng.
        min_notice_days = int(leave_type.min_notice_days or 0)
        submitted_date = (
            pytz.utc.localize(leave.create_date).astimezone(tz).date()
            if leave.create_date else today
        )
        actual_notice_days = (date_from - submitted_date).days

        return ApprovalSummary(
            leave_type=leave_type.name,
            requires_allocation=bool(leave_type.requires_allocation),
            remaining_balance=remaining_balance,
            recent_approved_count=recent_approved_count,
            overlapping_colleagues_count=overlapping_colleagues_count,
            min_notice_days=min_notice_days,
            actual_notice_days=actual_notice_days,
            request_unit=leave_type.request_unit or "day",
        )

    def post_summary(self, leave_id: int, html_body: str) -> bool:
        """Đăng ghi chú tóm tắt lên chatter khi đơn đang ở trạng thái ``confirm`` (idempotent)."""
        leave = self.env["hr.leave"].browse(leave_id)
        leave.ensure_one()
        if leave.state != "confirm":
            return False
        if any(SUMMARY_MARKER in (msg.body or "") for msg in leave.message_ids):
            return False
        leave.message_post(
            body=Markup(html_body),
            subtype_xmlid="mail.mt_note",
        )
        return True

    # --- nhiều người cùng phòng nghỉ một ngày (HTA-74) ------------------------

    def team_load(self, leave_id: int) -> TeamLoad:
        """Đọc ``hr.employee.public`` và ``hr.leave.report.calendar``: người tạo đơn thường là nhân viên,
        không đọc được hồ sơ hay đơn của người khác (DEC-08)."""
        import pytz  # có sẵn trong Odoo

        leave = self.env["hr.leave"].browse(leave_id)
        if leave.state not in ACTIVE_STATES or not (leave.request_date_from and leave.request_date_to):
            return TeamLoad()
        # Hai model dưới đây là SQL view: ORM không tự ghi những thay đổi còn nằm trong bộ nhớ xuống trước.
        self.env.flush_all()
        Public = self.env["hr.employee.public"]
        employee = Public.browse(leave.employee_id.id)
        if not employee.department_id:
            return TeamLoad()
        team = set(Public.search([("department_id", "=", employee.department_id.id)]).ids)

        tz = pytz.timezone(leave.tz or "UTC")
        days = self._working_days(leave)
        if not days:
            return TeamLoad()
        start, end = (tz.localize(datetime.combine(day, at)).astimezone(pytz.utc).replace(tzinfo=None)
                      for day, at in ((days[0], time.min), (days[-1], time.max)))
        off = {day: {employee.id} for day in days}
        rows = self.env["hr.leave.report.calendar"].search([
            ("employee_id", "in", list(team - {employee.id})),
            ("state", "in", ACTIVE_STATES),
            ("start_datetime", "<", end),
            ("stop_datetime", ">", start),
        ])
        for row in rows:
            first, last = (pytz.utc.localize(moment).astimezone(tz).date()
                           for moment in (row.start_datetime, row.stop_datetime))
            for day in days:
                if first <= day <= last:
                    off[day].add(row.employee_id.id)
        return TeamLoad(headcount=len(team | {employee.id}),
                        off_by_day={day: len(people) for day, people in off.items()})

    def _working_days(self, leave):
        """Bỏ cuối tuần và ngày lễ theo lịch làm việc của người xin nghỉ: những ngày đó ai cũng nghỉ.

        Không dùng ``hr.leave.get_unusual_days``: nhân viên chưa có hợp đồng thì hàm đó coi mọi ngày là ngày
        làm việc. Đơn không có lịch làm việc thì giữ đủ các ngày."""
        first, last = leave.request_date_from, leave.request_date_to
        closed = leave.resource_calendar_id._get_unusual_days(
            datetime.combine(first, time.min), datetime.combine(last, time.max), leave.company_id)
        span = (first + timedelta(days=n) for n in range((last - first).days + 1))
        return [day for day in span if not closed.get(str(day))]

    def post_team_warning(self, leave_id: int, html_body: str) -> bool:
        leave = self.env["hr.leave"].browse(leave_id)
        if any(WARNING_MARKER in (msg.body or "") for msg in leave.message_ids):
            return False
        # Cùng thứ tự Odoo chọn người duyệt trong hr.leave._get_responsible_for_approval.
        employee = self.env["hr.employee.public"].browse(leave.employee_id.id)
        manager = employee.leave_manager_id or employee.parent_id.user_id
        leave.message_post(
            body=Markup(html_body),
            partner_ids=manager.partner_id.ids,
            subtype_xmlid="mail.mt_note",
        )
        return True
