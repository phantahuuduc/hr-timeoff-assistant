"""Cài đặt cổng Session bằng ``env`` của Odoo. Không ``import odoo``: ``env`` được truyền vào."""

from __future__ import annotations

from datetime import date, datetime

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
        # 6 giờ sáng ở Việt Nam vẫn là hôm qua theo UTC, nên phải tính theo múi giờ người dùng.
        self.today = today or local_now(env.user).date()

    def has_group(self, group):
        return self.env.user.has_group(group)

    def atomic(self):
        return self.env.cr.savepoint()

    def must_retry(self, exc):
        return must_retry(exc)
