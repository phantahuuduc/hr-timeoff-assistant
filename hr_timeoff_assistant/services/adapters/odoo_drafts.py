"""Cài đặt cổng DraftStore bằng model ``hr.timeoff.assistant.draft`` (HTA-23, HTA-24, HTA-83, SDS 3.3.4, 4.6).

Chạy bằng quyền người hỏi, không ``sudo()``. ``user_id``, ``state`` và ``expires_at`` để model tự đặt,
nên lõi không thể lập bản nháp cho người khác hay kéo dài hạn xác nhận.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..domain.leave_request import LeaveCalculatorError
from ..ports.drafts import DraftStore, StoredDraft

DRAFT_MODEL = "hr.timeoff.assistant.draft"


def _utc_now() -> datetime:
    """Giờ UTC không kèm múi giờ, như Odoo lưu."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class OdooDraftStore(DraftStore):
    def __init__(self, env, conversation_id: int | None = None):
        self.env = env
        self.conversation_id = conversation_id

    def create(self, draft):
        employee = self.env.user.employee_id
        if not employee:
            raise LeaveCalculatorError("NO_EMPLOYEE")
        Draft = self.env[DRAFT_MODEL]
        if self.conversation_id:
            Draft.search([
                ("user_id", "=", self.env.uid),
                ("conversation_id", "=", self.conversation_id),
                ("state", "=", "pending"),
            ]).write({"state": "cancelled"})
        return Draft.create({
            "employee_id": employee.id,
            "conversation_id": self.conversation_id or False,
            "holiday_status_id": draft.leave_type_id,
            "date_from": draft.starts_at,
            "date_to": draft.ends_at,
            "number_of_days": draft.number_of_days,
            "reason": draft.reason or False,
            "warnings": draft.warnings,
        }).id

    def waiting(self, conversation_id):
        # Lọc theo người dùng như ở lock(): quản trị đọc được bản nháp của mọi người.
        draft = self.env[DRAFT_MODEL].search([
            ("user_id", "=", self.env.uid),
            ("conversation_id", "=", conversation_id),
            ("state", "=", "pending"),
            ("expires_at", ">=", _utc_now()),
        ], limit=1)
        return self._stored(draft) if draft else None

    def last(self, here_only=False):
        Draft = self.env[DRAFT_MODEL]
        mine = [("user_id", "=", self.env.uid)]
        draft = self.conversation_id and Draft.search(
            [*mine, ("conversation_id", "=", self.conversation_id)], order="id desc", limit=1)
        draft = draft or not here_only and Draft.search(
            [*mine, ("create_date", ">=", _utc_now() - timedelta(days=1))], order="id desc", limit=1)
        return self._stored(draft) if draft else None

    def lock(self, draft_id):
        # Lọc theo người dùng chứ không dựa riêng vào record rule: quản trị đọc được bản nháp của mọi người.
        draft = self.env[DRAFT_MODEL].search([("id", "=", draft_id), ("user_id", "=", self.env.uid)])
        if not draft:
            return None
        # Chờ khóa thay vì lock_for_update() của Odoo (bỏ qua dòng đang khóa rồi báo lỗi). Yêu cầu trước vừa
        # đổi bản nháp thì PostgreSQL báo lỗi tuần tự hóa, Odoo chạy lại yêu cầu này và thấy trạng thái mới.
        self.env.cr.execute(
            "SELECT id FROM hr_timeoff_assistant_draft WHERE id = %s FOR NO KEY UPDATE", [draft.id])
        return self._stored(draft)

    def _stored(self, draft):
        leave_type = draft.holiday_status_id
        return StoredDraft(
            id=draft.id,
            state=draft.state,
            is_overdue=draft.expires_at < _utc_now(),
            leave_type_id=leave_type.id,
            leave_type=leave_type.name,
            requires_allocation=bool(leave_type.requires_allocation),
            date_from=self._leave_date(draft.date_from),
            date_to=self._leave_date(draft.date_to),
            reason=draft.reason or "",
            conversation_id=draft.conversation_id.id or None,
            leave_id=draft.leave_id.id or None,
            warnings=list(draft.warnings or []),
        )

    def close(self, draft_id, state, leave_id=None):
        self.env[DRAFT_MODEL].browse(draft_id).write({"state": state, "leave_id": leave_id or False})

    def _leave_date(self, moment):
        """Ngày nghỉ ứng với giờ UTC đã lưu. Phải dùng đúng múi giờ mà ``hr.leave._to_utc`` của Odoo 19 đã
        dùng khi tính giờ đó (múi giờ của nhân viên, rồi của người dùng), không phải của lịch làm việc."""
        import pytz  # có sẵn trong Odoo

        user = self.env.user
        tz = pytz.timezone(user.employee_id.tz or user.tz or "UTC")
        return pytz.utc.localize(moment).astimezone(tz).date()
