"""Cài đặt cổng Session bằng ``env`` của Odoo. Không ``import odoo``: ``env`` được truyền vào."""

from __future__ import annotations

from datetime import date, datetime

from ..domain.people_mention import People
from ..ports.session import Session

# Lỗi tuần tự hóa, khóa chết, không lấy được khóa: Odoo tự chạy lại cả yêu cầu.
RETRYABLE_PGCODES = ("40001", "40P01", "55P03")


def must_retry(exc: Exception) -> bool:
    return getattr(exc, "pgcode", None) in RETRYABLE_PGCODES


def local_now(user) -> datetime:
    import pytz  # có sẵn trong Odoo, không có trong môi trường test Python thuần

    return datetime.now(pytz.timezone(user.tz or "UTC"))


class OdooSession(Session):
    def __init__(self, env, today: date | None = None):
        self.env = env
        self.user_id = env.uid
        self._people: People | None = None
        # 6 giờ sáng ở Việt Nam vẫn là hôm qua theo UTC, nên phải tính theo múi giờ người dùng.
        self.today = today or local_now(env.user).date()

    def has_group(self, group):
        return self.env.user.has_group(group)

    def people(self):
        """Đọc ``hr.employee.public`` bằng quyền người hỏi: danh bạ mà nhân viên nào cũng xem được trong Odoo."""
        if self._people is not None:
            return self._people
        me = self.env.user
        rows = self.env["hr.employee.public"].search_read([], ["name", "user_id"])
        own = [me.name, *(row["name"] for row in rows if row["user_id"] and row["user_id"][0] == me.id)]
        others = [row["name"] for row in rows if not row["user_id"] or row["user_id"][0] != me.id]
        self._people = People(tuple(own), tuple(others))
        return self._people

    def atomic(self):
        return self.env.cr.savepoint()

    def must_retry(self, exc):
        return must_retry(exc)
