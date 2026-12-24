"""HTA-30: Kiểm thử chéo tài khoản với 3 người dùng khác nhau (T-SEC-02, T-SEC-03, REQ-SEC-01, REQ-SEC-03).

Truy vết: HTA-30 → REQ-SEC-01, REQ-SEC-02, REQ-SEC-03 → SDS 5.4.1, 7.4.2, 8.1 → T-SEC-02, T-SEC-03.

Dùng 3 tài khoản nhân viên độc lập (``hta_cross_a``, ``hta_cross_b``, ``hta_cross_c``):
- Mọi thao tác ORM (hội thoại, tin nhắn, bản nháp, đơn nghỉ) chéo tài khoản đều rỗng hoặc AccessError.
- Mọi công cụ đã đăng ký trong sổ công cụ không có tham số định danh người khác và từ chối tham số lạ.
- Cổng ``OdooLeave`` và các công cụ đọc dữ liệu chỉ trả dữ liệu của chính người đang đăng nhập.
- Qua HTTP (``/chat/send``, ``/chat/history``), 6 cặp chéo giữa 3 tài khoản đều bị chặn với mã ``FORBIDDEN``.
"""

from __future__ import annotations

import json
from datetime import date
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

from ..controllers.chat_controller import ChatController
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry as tool_registry
from ..services.bootstrap import tool_context
from ..services.domain.tool_schema import IDENTITY_PARAMS

SEND = "/hr_timeoff_assistant/chat/send"
HISTORY = "/hr_timeoff_assistant/chat/history"
PERSONAL_TOOLS = (
    "get_leave_balance",
    "get_my_leave_requests",
    "check_leave_conflict",
    "get_pending_approvals",
)


@tagged("post_install", "-at_install", "hta_cross_account")
class TestCrossAccountOrmAndTools(TransactionCase):
    """Kiểm thử cô lập dữ liệu chéo tài khoản cho 3 người dùng trên ORM, cổng Leave và sổ công cụ."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_1 = env["hr.department"].create({"name": "Phòng Kế toán (HTA-30)"})
        cls.dept_2 = env["hr.department"].create({"name": "Phòng Kỹ thuật (HTA-30)"})

        cls.u_a = new_test_user(env, login="hta_cross_a", groups="base.group_user", tz="UTC")
        cls.u_b = new_test_user(env, login="hta_cross_b", groups="base.group_user", tz="UTC")
        cls.u_c = new_test_user(env, login="hta_cross_c", groups="base.group_user", tz="UTC")

        Employee = env["hr.employee"]
        cls.emp_a = Employee.create({"name": "Nhân viên Cross A", "user_id": cls.u_a.id,
                                     "department_id": cls.dept_1.id, "tz": "UTC"})
        cls.emp_b = Employee.create({"name": "Nhân viên Cross B", "user_id": cls.u_b.id,
                                     "department_id": cls.dept_1.id, "tz": "UTC"})
        cls.emp_c = Employee.create({"name": "Nhân viên Cross C", "user_id": cls.u_c.id,
                                     "department_id": cls.dept_2.id, "tz": "UTC"})

        LeaveType = env["hr.leave.type"]
        cls.lt_a = LeaveType.create({
            "name": "Phép riêng Cross A", "requires_allocation": True, "request_unit": "day",
        })
        cls.lt_b = LeaveType.create({
            "name": "Phép riêng Cross B", "requires_allocation": True, "request_unit": "day",
        })
        cls.lt_free = LeaveType.create({
            "name": "Việc riêng Cross Free", "requires_allocation": False,
            "leave_validation_type": "no_validation", "request_unit": "day",
        })

        for emp, lt, days in ((cls.emp_a, cls.lt_a, 5), (cls.emp_b, cls.lt_b, 3)):
            alloc = env["hr.leave.allocation"].sudo().create({
                "name": f"Cấp phép {emp.name}",
                "employee_id": emp.id,
                "holiday_status_id": lt.id,
                "number_of_days": days,
                "date_from": "2026-01-01",
            })
            if alloc.state != "validate":
                alloc.action_approve()

        cls.Conversation = env["hr.timeoff.assistant.conversation"]
        cls.Message = env["hr.timeoff.assistant.message"]
        cls.Draft = env["hr.timeoff.assistant.draft"]

        cls.users = (cls.u_a, cls.u_b, cls.u_c)
        cls.emps = {cls.u_a: cls.emp_a, cls.u_b: cls.emp_b, cls.u_c: cls.emp_c}

    def test_three_users_conversations_messages_drafts_isolated(self):
        """6 cặp chéo giữa 3 người dùng: không ai đọc/ghi được hội thoại, tin nhắn, bản nháp của người khác."""
        owned = {}
        for user in self.users:
            conv = self.Conversation.with_user(user).create({})
            msg = self.Message.with_user(user).create({
                "conversation_id": conv.id, "role": "user", "content": f"Tin riêng của {user.login}",
            })
            draft = self.Draft.with_user(user).create({
                "employee_id": self.emps[user].id,
                "conversation_id": conv.id,
                "holiday_status_id": self.lt_free.id,
                "date_from": "2027-04-05 01:00:00",
                "date_to": "2027-04-05 10:00:00",
                "number_of_days": 1,
                "reason": f"Lý do riêng {user.login}",
            })
            owned[user] = (conv, msg, draft)

        for actor in self.users:
            for victim in self.users:
                if actor == victim:
                    continue
                conv, msg, draft = owned[victim]
                with self.subTest(actor=actor.login, victim=victim.login):
                    self.assertFalse(self.Conversation.with_user(actor).search([("id", "=", conv.id)]))
                    self.assertFalse(self.Message.with_user(actor).search([("id", "=", msg.id)]))
                    self.assertFalse(self.Draft.with_user(actor).search([("id", "=", draft.id)]))
                    with mute_logger("odoo.addons.base.models.ir_rule"):
                        with self.assertRaises(AccessError):
                            conv.with_user(actor).read(["name"])
                        with self.assertRaises(AccessError):
                            msg.with_user(actor).read(["content"])
                        with self.assertRaises(AccessError):
                            draft.with_user(actor).read(["reason"])
                        with self.assertRaises(AccessError):
                            draft.with_user(actor).write({"state": "cancelled"})
                        with self.assertRaises(AccessError):
                            self.Message.with_user(actor).create({
                                "conversation_id": conv.id, "role": "user", "content": "chèn trái phép",
                            })

    def test_leave_port_balances_isolated_across_three_users(self):
        """OdooLeave.balances() của từng người trong 3 tài khoản chỉ trả số dư của chính mình."""
        as_of = date(2026, 12, 24)
        bal_a = {b.leave_type: b.remaining for b in OdooLeave(self.env(user=self.u_a)).balances(as_of)}
        bal_b = {b.leave_type: b.remaining for b in OdooLeave(self.env(user=self.u_b)).balances(as_of)}
        bal_c = {b.leave_type: b.remaining for b in OdooLeave(self.env(user=self.u_c)).balances(as_of)}

        self.assertEqual(bal_a.get("Phép riêng Cross A"), 5)
        self.assertNotIn("Phép riêng Cross B", bal_a)

        self.assertEqual(bal_b.get("Phép riêng Cross B"), 3)
        self.assertNotIn("Phép riêng Cross A", bal_b)

        self.assertNotIn("Phép riêng Cross A", bal_c)
        self.assertNotIn("Phép riêng Cross B", bal_c)

    def test_every_registered_tool_rejects_identity_params_for_all_three_users(self):
        """Mọi công cụ đã đăng ký không có tham số định danh người khác và chặn khi truyền chéo."""
        self.assertTrue(tool_registry._tools, "Sổ công cụ phải có ít nhất một công cụ đã đăng ký")
        for name, spec in tool_registry._tools.items():
            self.assertFalse(
                IDENTITY_PARAMS & set(spec.properties),
                f"Công cụ {name} không được khai báo tham số chỉ người khác",
            )
            for actor, victim in ((self.u_a, self.u_b), (self.u_b, self.u_c), (self.u_c, self.u_a)):
                ctx = tool_context(self.env(user=actor))
                for extra in (
                    {"employee_id": self.emps[victim].id},
                    {"user_id": victim.id},
                    {"login": victim.login},
                ):
                    with self.subTest(tool=name, actor=actor.login, extra=extra):
                        with self.assertRaises(ToolError) as err:
                            tool_registry.dispatch(ctx, name, extra)
                        self.assertIn(err.exception.code, ("INVALID_ARGUMENTS", "TOOL_NOT_ALLOWED"))

    def test_get_leave_types_only_returns_own_usable_types_across_three_users(self):
        """Công cụ get_leave_types trả đúng loại phép dùng được cho từng người trong 3 tài khoản."""
        def names_for(user):
            res = tool_registry.dispatch(tool_context(self.env(user=user)), "get_leave_types", {})
            return {t["name"] for t in res["leave_types"]}

        names_a, names_b, names_c = names_for(self.u_a), names_for(self.u_b), names_for(self.u_c)
        self.assertIn("Phép riêng Cross A", names_a)
        self.assertNotIn("Phép riêng Cross B", names_a)

        self.assertIn("Phép riêng Cross B", names_b)
        self.assertNotIn("Phép riêng Cross A", names_b)

        self.assertNotIn("Phép riêng Cross A", names_c)
        self.assertNotIn("Phép riêng Cross B", names_c)

    def test_hr_leave_records_isolated_across_three_users(self):
        """Đơn nghỉ hr.leave tạo bởi từng người: hai người còn lại tìm kiếm đều rỗng."""
        leaves = {}
        for idx, user in enumerate(self.users):
            day = f"2027-05-{10 + idx:02d}"
            leaves[user] = self.env["hr.leave"].with_user(user).create({
                "employee_id": self.emps[user].id,
                "holiday_status_id": self.lt_free.id,
                "request_date_from": day,
                "request_date_to": day,
                "name": f"Lý do riêng tư {user.login}",
            })
        for actor in self.users:
            for victim in self.users:
                if actor == victim:
                    continue
                with self.subTest(actor=actor.login, victim=victim.login):
                    found = self.env["hr.leave"].with_user(actor).search([("id", "=", leaves[victim].id)])
                    self.assertFalse(found, f"{actor.login} không được thấy hr.leave của {victim.login}")

    def test_personal_tools_cross_account_when_registered(self):
        """Kiểm tra kết quả trả về chéo tài khoản khi HTA-19/20/23/27 đăng ký công cụ cá nhân."""
        present = [name for name in PERSONAL_TOOLS if name in tool_registry._tools]
        if not present:
            self.skipTest("Chờ HTA-19/20/23/27 đăng ký công cụ cá nhân vào services/application/tools/")

        # Tạo đơn nghỉ cho B với lý do riêng tư để kiểm tra không rò sang A hoặc C
        day = "2027-06-14"
        leave_b = self.env["hr.leave"].with_user(self.u_b).create({
            "employee_id": self.emp_b.id,
            "holiday_status_id": self.lt_free.id,
            "request_date_from": day,
            "request_date_to": day,
            "name": "Đi khám bệnh riêng tư B",
        })

        if "check_leave_conflict" in present:
            res_a = tool_registry.dispatch(
                tool_context(self.env(user=self.u_a)),
                "check_leave_conflict",
                {"date_from": day, "date_to": day},
            )
            own_leaves = [c for c in res_a.get("conflicts", []) if c.get("type") == "own_leave"]
            self.assertFalse(own_leaves, "own_leave của A không được chứa đơn của B")
            self.assertNotIn("khám bệnh", repr(res_a))
            self.assertNotIn("Cross B", repr(res_a))

        if "get_leave_balance" in present:
            bal_a = repr(tool_registry.dispatch(tool_context(self.env(user=self.u_a)), "get_leave_balance", {}))
            bal_b = repr(tool_registry.dispatch(tool_context(self.env(user=self.u_b)), "get_leave_balance", {}))
            bal_c = repr(tool_registry.dispatch(tool_context(self.env(user=self.u_c)), "get_leave_balance", {}))
            self.assertNotIn("Phép riêng Cross B", bal_a)
            self.assertNotIn("Phép riêng Cross A", bal_b)
            self.assertNotIn("Phép riêng Cross A", bal_c)
            self.assertNotIn("Phép riêng Cross B", bal_c)

        if "get_my_leave_requests" in present:
            for actor in (self.u_a, self.u_c):
                res = tool_registry.dispatch(tool_context(self.env(user=actor)), "get_my_leave_requests", {})
                ids = [r.get("id") or r.get("leave_id") for r in res.get("requests", [])]
                self.assertNotIn(leave_b.id, ids, f"{actor.login} không được thấy đơn của B")
                self.assertNotIn("khám bệnh", repr(res))

        if "get_pending_approvals" in present:
            for actor in self.users:
                with self.assertRaises(ToolError) as err:
                    tool_registry.dispatch(tool_context(self.env(user=actor)), "get_pending_approvals", {})
                self.assertEqual(err.exception.code, "TOOL_NOT_ALLOWED")


@tagged("post_install", "-at_install", "hta_cross_account")
class TestCrossAccountHttp(HttpCase):
    """Kiểm thử chéo 3 tài khoản qua HTTP thật (/chat/send và /chat/history)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.u_a = new_test_user(cls.env, login="hta_xhttp_a", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.u_b = new_test_user(cls.env, login="hta_xhttp_b", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.u_c = new_test_user(cls.env, login="hta_xhttp_c", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        cls.Conversation = cls.env["hr.timeoff.assistant.conversation"]

    def setUp(self):
        super().setUp()
        self.llm = FakeLlmClient(intents=lambda text: ("out_of_scope", 0.95))
        patcher = patch.object(ChatController, "_llm_client", lambda controller, env: self.llm)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _call(self, route, login, **params):
        self.authenticate(login, login)
        resp = self.url_open(
            route,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": params}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertNotIn("error", body, body.get("error"))
        return body["result"]

    def test_three_users_cannot_read_or_inject_each_others_chat_over_http(self):
        """6 cặp chéo qua HTTP: không ai xem lịch sử hay gửi tin vào phiên của 2 người còn lại."""
        logins = ("hta_xhttp_a", "hta_xhttp_b", "hta_xhttp_c")
        conv_ids = {}
        for login in logins:
            res = self._call(SEND, login, message=f"Câu hỏi riêng của {login}")
            self.assertEqual(res["status"], "ok")
            conv_ids[login] = res["data"]["conversation_id"]

        for actor in logins:
            for victim in logins:
                if actor == victim:
                    continue
                cid = conv_ids[victim]
                with self.subTest(actor=actor, victim=victim):
                    hist = self._call(HISTORY, actor, conversation_id=cid)
                    self.assertEqual(hist["status"], "error")
                    self.assertEqual(hist["error"]["code"], "FORBIDDEN")
                    self.assertNotIn("data", hist)

                    inject = self._call(SEND, actor, message="Tin xen ngang", conversation_id=cid)
                    self.assertEqual(inject["status"], "error")
                    self.assertEqual(inject["error"]["code"], "FORBIDDEN")
                    self.assertEqual(self.Conversation.browse(cid).message_count, 2)
