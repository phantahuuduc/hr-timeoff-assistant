"""Bản giả của các cổng, dùng cho test Python thuần (NFR-16, DEC-14)."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime

from ..adapters.odoo_session import OdooSession
from ..application.tool_registry import ToolContext
from ..domain.leave_request import LeaveDuration
from ..ports.approvals import ApprovalPort, ApprovalSummary
from ..ports.conversation import ConversationStore, PastMessage
from ..ports.drafts import DraftStore, StoredDraft
from ..ports.leave import LeaveBalance, LeavePort
from ..ports.leave_writer import CreatedLeave, LeaveWriter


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
    name = "Nguyễn Thị Lan"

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


class FakeDirectory:
    """``hr.employee.public``: người đang hỏi (mã 7) và đồng nghiệp."""

    def __init__(self, colleagues):
        self.rows = [{"name": FakeUser.name, "user_id": (FakeUser.id, FakeUser.name)},
                     *({"name": name, "user_id": False} for name in colleagues)]

    def search_read(self, domain, fields):
        return self.rows


class FakeEnv:
    def __init__(self, groups=(), log_error=None, colleagues=("Trần Minh An", "Vũ Tiến Dũng", "Đỗ Thu Hà")):
        self.user = FakeUser(groups)
        self.uid = self.user.id
        self.cr = FakeCursor()
        self.log = FakeLogModel(log_error)
        self.directory = FakeDirectory(colleagues)

    def __getitem__(self, model):
        return {"hr.timeoff.assistant.log": self.log, "hr.employee.public": self.directory}[model]


class FakeLeave(LeavePort):
    """Cổng nghỉ phép giả: công cụ test được không cần Odoo."""

    def __init__(self, balances=(), days=1.0, error=None, leave_types=(), holidays=(),
                 own_leaves=(), colleagues=0, absences=(), requests=(), missing=(), ungranted=(), granted=(),
                 mandatory=(), builtin=True):
        self._balances, self._days, self._error = list(balances), days, error
        self._leave_types, self._holidays = list(leave_types), list(holidays)
        self._own_leaves, self._colleagues = list(own_leaves), colleagues
        self._absences = list(absences)
        self._requests = list(requests)
        self._missing = list(missing)
        self._ungranted = list(ungranted)
        self._granted = list(granted)
        self.mandatory, self.builtin = list(mandatory), builtin

    def _fail(self):
        if self._error:
            raise self._error

    def balances(self, on):
        self._fail()
        return self._balances

    def granted_types(self, date_from, date_to):
        self._fail()
        return self._granted

    def duration(self, leave_type_id, request):
        self._fail()
        self.asked = (leave_type_id, request)
        return LeaveDuration(self._days, self._days * 8, "day", False,
                             starts_at=datetime(2026, 12, 28, 1), ends_at=datetime(2026, 12, 28, 10))

    def leave_types(self, date_from=None, date_to=None):
        self._fail()
        self.type_range = (date_from, date_to)
        return self._leave_types

    def ungranted_types(self, date_from=None, date_to=None):
        self._fail()
        return self._ungranted

    def public_holidays(self, date_from, date_to):
        self._fail()
        self.holiday_range = (date_from, date_to)
        return [h for h in self._holidays if h.date_to >= date_from and h.date_from <= date_to]

    def missing_holidays(self, date_from, date_to):
        self._fail()
        return [h for h in self._missing if date_from <= h.date_from <= date_to]

    def uses_builtin_holidays(self):
        return self.builtin

    def mandatory_days(self, date_from, date_to):
        self._fail()
        return [d for d in self.mandatory if d.date_to >= date_from and d.date_from <= date_to]

    def working_days(self, date_from, date_to):
        self._fail()
        self.conflict_range = (date_from, date_to)
        return self._days

    def own_leaves(self, date_from, date_to):
        self._fail()
        return [lv for lv in self._own_leaves if lv.date_to >= date_from and lv.date_from <= date_to]

    def my_requests(self, states, date_from, date_to, limit):
        self._fail()
        self.requested = (tuple(states), date_from, date_to, limit)
        return self._requests[:limit]

    def my_request(self, leave_id):
        self._fail()
        return next((r for r in self._requests if r.id == leave_id), None)

    def colleagues_off(self, date_from, date_to):
        self._fail()
        return self._colleagues

    def team_absences(self, date_from, date_to):
        self._fail()
        self.team_range = (date_from, date_to)
        return self._absences


class FakeApprovals(ApprovalPort):
    def __init__(self, approvals=(), summaries=None):
        self._approvals = list(approvals)
        self._summaries = dict(summaries or {})
        self.posted = {}

    def pending(self):
        return self._approvals

    def summary(self, leave_id, *, as_of=None):
        if leave_id in self._summaries:
            return self._summaries[leave_id]
        return ApprovalSummary(
            leave_type="Phép năm",
            requires_allocation=True,
            remaining_balance=5.0,
            recent_approved_count=0,
            overlapping_colleagues_count=0,
            min_notice_days=0,
            actual_notice_days=3,
        )

    def post_summary(self, leave_id, html_body):
        if leave_id in self.posted:
            return False
        self.posted[leave_id] = html_body
        return True

    def team_load(self, leave_id):
        raise NotImplementedError

    def post_team_warning(self, leave_id, html_body):
        raise NotImplementedError


class MemoryDrafts(DraftStore):
    def __init__(self, *stored: StoredDraft):
        self.rows = []
        self.stored = {draft.id: draft for draft in stored}
        self.closed = []

    def create(self, draft):
        self.rows.append(draft)
        return len(self.rows)

    def waiting(self, conversation_id):
        return next((d for d in self.stored.values() if d.conversation_id == conversation_id
                     and d.state == "pending" and not d.is_overdue), None)

    def lock(self, draft_id):
        return self.stored.get(draft_id)

    def close(self, draft_id, state, leave_id=None):
        self.stored[draft_id] = replace(self.stored[draft_id], state=state, leave_id=leave_id)
        self.closed.append((draft_id, state, leave_id))


class FakeLeaveWriter(LeaveWriter):
    def __init__(self, error=None, state="confirm"):
        self.error, self.state = error, state
        self.created, self.withdrawn = [], []

    def withdraw(self, leave_id):
        if self.error:
            raise self.error
        self.withdrawn.append(leave_id)

    def create(self, draft):
        if self.error:
            raise self.error
        self.created.append(draft)
        return CreatedLeave(id=88, state=self.state, url=self.url(88))

    def url(self, leave_id):
        return f"/odoo/time-off/{leave_id}"


class MemoryConversations(ConversationStore):
    def __init__(self, owned=()):
        self.data = {cid: [] for cid in owned}

    def create(self):
        cid = max(self.data, default=0) + 1
        self.data[cid] = []
        return cid

    def owns(self, conversation_id):
        return conversation_id in self.data

    def latest_open_today(self):
        return max(self.data, default=None)

    def add_user_message(self, conversation_id, text):
        self.data[conversation_id].append({"role": "user", "body": text})
        return len(self.data[conversation_id])

    def add_reply(self, conversation_id, result):
        self.data[conversation_id].append({"role": "assistant", "body": result["answer"],
                                           "tools": tuple(c["name"] for c in result["tool_calls"])})
        return len(self.data[conversation_id])

    def add_notice(self, conversation_id, text):
        self.data[conversation_id].append({"role": "assistant", "body": text})
        return len(self.data[conversation_id])

    def messages(self, conversation_id, limit):
        return self.data[conversation_id][-limit:]

    def recent(self, conversation_id, limit):
        return [PastMessage(m["role"], m["body"], date(2026, 12, 22), m.get("tools", ()))
                for m in self.data[conversation_id][-limit:]]


def fake_context(env=None, today=date(2026, 12, 22), leave=None, approvals=(), drafts=None):
    leave = leave or FakeLeave([LeaveBalance("Phép năm", allocated=12, taken=6, pending=1, remaining=5)])
    return ToolContext(session=OdooSession(env or FakeEnv(), today=today), leave=leave,
                       approvals=FakeApprovals(approvals), drafts=drafts or MemoryDrafts())
