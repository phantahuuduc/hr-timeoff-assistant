"""Môi trường Odoo giả cho test Python thuần của HTA-18: chỉ có những gì lớp công cụ chạm tới."""

from contextlib import contextmanager


class FakeCursor:
    def __init__(self):
        self.rolled_back = 0

    @contextmanager
    def savepoint(self):
        try:
            yield
        except Exception:
            self.rolled_back += 1
            raise


class FakeUser:
    id = 7

    def __init__(self, groups=()):
        self.groups = set(groups)

    def has_group(self, group):
        return group in self.groups


class FakeLogModel:
    def __init__(self, fail_with=None):
        self.rows = []
        self.fail_with = fail_with

    def sudo(self):
        return self

    def create(self, values):
        if self.fail_with:
            raise self.fail_with
        self.rows.append(values)


class FakeEnv:
    def __init__(self, groups=(), log_error=None):
        self.user = FakeUser(groups)
        self.uid = self.user.id
        self.cr = FakeCursor()
        self.log = FakeLogModel(log_error)

    def __getitem__(self, model):
        if model != "hr.timeoff.assistant.log":
            raise KeyError(model)
        return self.log
