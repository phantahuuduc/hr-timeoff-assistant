"""Cài đặt cổng DraftStore bằng model ``hr.timeoff.assistant.draft`` (HTA-23, SDS 3.3.4, 4.6).

Chạy bằng quyền người hỏi, không ``sudo()``. ``user_id``, ``state`` và ``expires_at`` để model tự đặt,
nên lõi không thể lập bản nháp cho người khác hay kéo dài hạn xác nhận.
"""

from __future__ import annotations

from ..domain.leave_request import LeaveCalculatorError
from ..ports.drafts import DraftStore


class OdooDraftStore(DraftStore):
    def __init__(self, env, conversation_id: int | None = None):
        self.env = env
        self.conversation_id = conversation_id

    def create(self, draft):
        employee = self.env.user.employee_id
        if not employee:
            raise LeaveCalculatorError("NO_EMPLOYEE")
        return self.env["hr.timeoff.assistant.draft"].create({
            "employee_id": employee.id,
            "conversation_id": self.conversation_id or False,
            "holiday_status_id": draft.leave_type_id,
            "date_from": draft.starts_at,
            "date_to": draft.ends_at,
            "number_of_days": draft.number_of_days,
            "reason": draft.reason or False,
            "warnings": draft.warnings,
        }).id
