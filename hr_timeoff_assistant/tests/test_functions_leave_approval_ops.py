"""T-FUNC-01..09, T-LEAVE-01..02, T-APPR-01..02, T-OBS-01, T-OPS-01..02."""
import os
import re
import socket
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from lxml import etree
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules import get_module_path
from odoo.tests.common import tagged

from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_call_log import OdooCallLog
from ..services.adapters.odoo_leave import OdooLeave
from ..services.application.orchestrator import Orchestrator
from ..services.application.tool_loop import ToolLoop
from ..services.application.tool_registry import ToolRegistry
from ..services.bootstrap import tool_context
from ..services.domain.leave_request import validate_request
from ..services.domain.leave_rules.leave_policy import EmployeeLeaveContext, evaluate_leave_request
from . import common as C
from .common import HtaCommon, HtaHttpCommon

VI_DIACRITICS = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.IGNORECASE)
STATES_ODOO19 = {"confirm", "refuse", "validate1", "validate"}


def _add_global_holiday(env, d, name="Ngày lễ (test)"):
    return env["resource.calendar.leaves"].sudo().create({
        "name": name,
        "calendar_id": False,
        "company_id": env.company.id,
        "date_from": f"{d} 00:00:00",
        "date_to": f"{d} 23:59:59",
        "resource_id": False,
    })


@tagged("post_install", "-at_install")
class TestFunctions(HtaCommon):

    @unittest.skipUnless(C.has_tool(C.TOOL_BALANCE), "Chờ HTA-19 (get_leave_balance)")
    def test_func_01_balance_matches_odoo_30_cases(self):
        """REQ-FUNC-02, NFR-05: số dư công cụ = get_allocation_data, 30 ca, khớp 100%."""
        grp_user = self.env.ref("base.group_user")
        mismatches = []
        for i in range(30):
            user = self._mk_user(f"bal_{i}", [grp_user.id])
            emp = self._mk_emp(user, self.dept)
            total = (i % 10) + 1
            alloc = self.env["hr.leave.allocation"].sudo().create({
                "name": f"Cấp {i}",
                "holiday_status_id": self.lt_alloc.id,
                "employee_id": emp.id,
                "number_of_days": total,
                "allocation_type": "regular",
            })
            if alloc.state != "validate":
                alloc.action_approve()
            used = min(i % total, 4)
            if used:
                d = C.future_monday(20 + i)
                self.new_leave(emp, self.lt_alloc, d, d + timedelta(days=used - 1))
            tool = C.balance_of(C.call_tool(self.env(user=user), C.TOOL_BALANCE), self.lt_alloc)
            odoo = C.odoo_balance(emp, self.lt_alloc)
            if abs(tool - odoo) > 1e-6:
                mismatches.append((i, tool, odoo))
        self.assertFalse(mismatches, f"Lệch số dư (ca, công cụ, Odoo): {mismatches}")

    def test_func_08_holidays_and_accrual_both_sides(self):
        """BR-13, BR-14, DEC-12: leave_rules khớp số ngày Odoo tính sau khi nạp ngày lễ 2/9 và 3/9/2027."""
        d_from, d_to = date(2027, 8, 30), date(2027, 9, 6)
        _add_global_holiday(self.env, date(2027, 9, 2), "Quốc khánh 2/9")
        _add_global_holiday(self.env, date(2027, 9, 3), "Quốc khánh 3/9")
        ours = evaluate_leave_request(
            d_from,
            d_to,
            EmployeeLeaveContext(hire_date=date(2024, 1, 2)),
            as_of=date(2027, 8, 1),
        )
        calc = OdooLeave(self.env(user=self.u_a)).duration(self.lt_alloc.id, validate_request(d_from, d_to))
        self.assertEqual(ours.deducted_days, 4.0)
        self.assertEqual(calc.number_of_days, ours.deducted_days)

    def test_func_09_tool_registry_decorator(self):
        """REQ-FUNC-01: đăng ký công cụ bằng decorator, không sửa file điều phối."""
        reg = ToolRegistry()
        schema = {
            "type": "object",
            "properties": {"x": {"type": "string"}},
            "required": ["x"],
            "additionalProperties": False,
        }

        @reg.tool(
            name="fake_echo",
            description="Công cụ giả để kiểm thử sổ đăng ký",
            schema=schema,
            requires_confirmation=True,
        )
        def fake_echo(ctx, x):
            return {"echo": x}

        ctx = tool_context(self.env(user=self.u_a))
        decl = next((t for t in reg.declarations(ctx) if t["name"] == "fake_echo"), None)
        self.assertIsNotNone(decl, "Công cụ mới không có trong danh sách khai báo gửi mô hình")
        self.assertTrue(VI_DIACRITICS.search(decl["description"]), "Mô tả phải bằng tiếng Việt")
        self.assertEqual(decl["parameters"]["required"], ["x"])
        self.assertIs(reg._tools["fake_echo"].requires_confirmation, True)

    @unittest.skipUnless(C.has_tool(C.TOOL_CONFLICTS), "Chờ HTA-20 (check_leave_conflict)")
    def test_func_02_conflicts_three_kinds(self):
        """REQ-FUNC-03, BR-08: đơn trùng của mình, ngày lễ, đồng nghiệp trùng; không lộ lý do nghỉ."""
        d = C.future_monday(16)
        self.new_leave(self.emp_a, self.lt_free, d, d)
        _add_global_holiday(self.env, d + timedelta(days=1))
        self.new_leave(
            self.emp_b, self.lt_free, d + timedelta(days=2), d + timedelta(days=2), name="Đi khám bệnh riêng tư"
        )
        res = C.call_tool(
            self.env(user=self.u_a), C.TOOL_CONFLICTS, date_from=str(d), date_to=str(d + timedelta(days=2))
        )
        kinds = {c["type"] for c in res["conflicts"]}
        self.assertEqual(kinds, {"own_leave", "public_holiday", "colleague"})
        self.assertNotIn("khám bệnh", repr(res))

    @unittest.skipUnless(C.has_tool(C.TOOL_PREPARE), "Chờ HTA-21 (prepare_leave_request)")
    def test_func_03_prepare_does_not_create_leave(self):
        """REQ-FUNC-04, BR-02: lập bản nháp không tạo hr.leave."""
        d = C.future_monday(17)
        before = self.leave_count()
        res = C.call_tool(
            self.env(user=self.u_a),
            C.TOOL_PREPARE,
            leave_type_id=self.lt_alloc.id,
            date_from=str(d),
            date_to=str(d + timedelta(days=1)),
        )
        self.assertTrue(res.get("draft_id"))
        self.assertEqual(self.leave_count(), before)

    def _draft(self, days=2, weeks=18, lt=None):
        d = C.future_monday(weeks)
        res = C.call_tool(
            self.env(user=self.u_a),
            C.TOOL_PREPARE,
            leave_type_id=(lt or self.lt_alloc).id,
            date_from=str(d),
            date_to=str(d + timedelta(days=days - 1)),
        )
        return self.env[C.M_DRAFT].with_user(self.u_a).browse(res["draft_id"])

    @unittest.skipUnless(C.has_tool(C.TOOL_PREPARE), "Chờ HTA-21/HTA-24 (prepare & confirm)")
    def test_func_04_confirm_creates_one_leave(self):
        """REQ-FUNC-05: xác nhận bản nháp hợp lệ -> 1 hr.leave, state=confirm, assistant_origin=True."""
        draft = self._draft(days=2)
        before = self.leave_count()
        draft.action_confirm()
        self.assertEqual(self.leave_count(), before + 1)
        leave = self.env["hr.leave"].sudo().search([], order="id desc", limit=1)
        self.assertEqual(leave.state, "confirm")
        self.assertTrue(leave.assistant_origin)

    @unittest.skipUnless(C.has_tool(C.TOOL_PREPARE), "Chờ HTA-21/HTA-24 (prepare & confirm)")
    def test_func_05_expired_draft_rejected(self):
        """REQ-FUNC-05: bản nháp quá hạn -> từ chối, không tạo đơn."""
        draft = self._draft(days=1, weeks=19)
        draft.sudo().expires_at = date.today() - timedelta(days=1)
        before = self.leave_count()
        with self.assertRaises((UserError, ValidationError)):
            draft.action_confirm()
        self.assertEqual(self.leave_count(), before)


@unittest.skipUnless(C.has_tool(C.TOOL_PREPARE), "Chờ HTA-21/HTA-24 (prepare & confirm)")
@tagged("post_install", "-at_install")
class TestFunctionsHttp(HtaHttpCommon):

    def test_func_06_odoo_refuses_over_balance(self):
        """REQ-LEAVE-02, POC-04: bản nháp vượt số dư -> trả lời tiếng Việt, bản nháp giữ lại."""
        self.authenticate("nv_a", "nv_a")
        d = C.future_monday(22)
        res = C.call_tool(
            self.env(user=self.u_a),
            C.TOOL_PREPARE,
            leave_type_id=self.lt_alloc.id,
            date_from=str(d),
            date_to=str(d + timedelta(days=7)),
        )
        draft_id = res["draft_id"]
        before = self.leave_count()
        out = self.rpc(C.ROUTE_CONFIRM, draft_id=draft_id)
        self.assertNotEqual(out.get("status"), "ok")
        self.assertRegex((out.get("error") or {}).get("message") or "", VI_DIACRITICS)
        self.assertEqual(self.leave_count(), before)
        self.assertTrue(self.env[C.M_DRAFT].sudo().browse(draft_id).exists(), "Bản nháp phải được giữ lại")


@unittest.skipUnless(C.has_tool(C.TOOL_MY_REQUESTS), "Chờ HTA-23 (get_my_leave_requests)")
@tagged("post_install", "-at_install")
class TestMyRequests(HtaCommon):

    def test_func_07_my_requests_states(self):
        """REQ-FUNC-06: trạng thái đơn nghỉ của tôi có nhãn tiếng Việt."""
        base = C.future_monday(24)
        for i, state in enumerate(sorted(STATES_ODOO19)):
            d = base + timedelta(days=i)
            leave = self.new_leave(self.emp_a, self.lt_free, d, d)
            leave.sudo().write({"state": state})
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_MY_REQUESTS)
        got = {r["state"] for r in res["requests"]}
        self.assertTrue(STATES_ODOO19 <= got)
        for r in res["requests"]:
            self.assertNotEqual(r["state_label"], r["state"])
            self.assertRegex(r["state_label"], VI_DIACRITICS)


@tagged("post_install", "-at_install")
class TestLeaveFields(HtaCommon):

    def test_leave_01_assistant_origin_flag(self):
        """REQ-LEAVE-01: đơn tay mặc định False; trường đánh dấu chỉ-đọc trên form view."""
        d = C.future_monday(26)
        manual = self.new_leave(self.emp_a, self.lt_free, d, d)
        self.assertFalse(manual.assistant_origin)
        self.assertFalse(manual.assistant_conversation_id)

        form_id = self.env.ref("hr_holidays.hr_leave_view_form").id
        arch_hr = self.env["hr.leave"].with_user(self.u_hr).get_view(form_id, "form")["arch"]
        nodes_origin = etree.fromstring(arch_hr.encode()).xpath('//field[@name="assistant_origin"]')
        self.assertTrue(nodes_origin, "Form đơn nghỉ thiếu trường assistant_origin")
        self.assertIn(nodes_origin[0].get("readonly"), ("1", "True", "true"))

        arch_admin = self.env["hr.leave"].with_user(self.env.ref("base.user_admin")).get_view(form_id, "form")["arch"]
        nodes_conv = etree.fromstring(arch_admin.encode()).xpath('//field[@name="assistant_conversation_id"]')
        self.assertTrue(nodes_conv, "Form đơn nghỉ thiếu trường assistant_conversation_id cho quản trị")
        self.assertIn(nodes_conv[0].get("readonly"), ("1", "True", "true"))

    def test_leave_02_calendar_day_count(self):
        """REQ-LEAVE-03, POC-16: ba ca tính ngày; bằng số Odoo tính; số hr.leave không đổi."""
        mon = C.future_monday(28)
        holiday = mon + timedelta(days=2)
        _add_global_holiday(self.env, holiday)
        cases = {
            "không cuối tuần": (mon, mon + timedelta(days=1), None),
            "vắt qua cuối tuần": (mon + timedelta(days=4), mon + timedelta(days=7), 2.0),
            "chứa ngày lễ": (mon, mon + timedelta(days=3), None),
        }
        before = self.leave_count()
        leave_port = OdooLeave(self.env(user=self.u_a))
        for name, (a, b, fixed) in cases.items():
            with self.subTest(name):
                ours = leave_port.duration(self.lt_alloc.id, validate_request(a, b))
                theirs = self.env["hr.leave"].with_user(self.u_a).new({
                    "employee_id": self.emp_a.id,
                    "holiday_status_id": self.lt_alloc.id,
                    "request_date_from": a,
                    "request_date_to": b,
                }).number_of_days
                self.assertEqual(ours.number_of_days, theirs)
                if fixed is not None:
                    self.assertEqual(ours.number_of_days, fixed)
        self.assertEqual(self.leave_count(), before)


@tagged("post_install", "-at_install")
class TestApproval(HtaCommon):

    @unittest.skipUnless(C.has_tool(C.TOOL_PENDING), "Chờ HTA-27 (get_pending_approvals)")
    def test_appr_01_pending_approvals(self):
        """REQ-APPR-02: ql thấy đơn của nv_a; nv_b không có quyền dùng công cụ."""
        d = C.future_monday(30)
        leave = self.new_leave(self.emp_a, self.lt_alloc, d, d)
        res = C.call_tool(self.env(user=self.u_ql), C.TOOL_PENDING)
        self.assertIn(leave.id, [r["leave_id"] for r in res["requests"]])
        with self.assertRaises((AccessError, UserError)):
            C.call_tool(self.env(user=self.u_b), C.TOOL_PENDING)

    @unittest.skipUnless(C.has_module(C.PATH_APPROVAL_SUMMARY), "Chờ HTA-26 (tóm tắt ngữ cảnh trong chatter)")
    def test_appr_02_context_summary_in_chatter(self):
        """REQ-APPR-01: đơn vào confirm -> chatter có thông điệp bốn chỉ số, khớp ORM."""
        d = C.future_monday(32)
        self.new_leave(self.emp_b, self.lt_free, d, d)
        leave = self.new_leave(self.emp_a, self.lt_alloc, d, d + timedelta(days=1))
        msgs = leave.sudo().message_ids.filtered(lambda m: "<li" in (m.body or ""))
        self.assertTrue(msgs, "Chatter chưa có thông điệp tóm tắt")
        items = etree.HTML(msgs[0].body).xpath("//li")
        self.assertEqual(len(items), 4, "Phải có đúng bốn chỉ số")
        numbers = [
            float(x.replace(",", "."))
            for li in items
            for x in re.findall(r"\d+(?:[.,]\d+)?", li.text_content())[:1]
        ]
        expected = [
            leave.number_of_days,
            C.odoo_balance(self.emp_a, self.lt_alloc),
            1.0,
            float(self.env["hr.leave"].sudo().search_count(
                [("employee_id", "=", self.emp_a.id), ("state", "in", ("confirm", "validate1"))]
            )),
        ]
        self.assertEqual(numbers, expected)


@tagged("post_install", "-at_install")
class TestObservabilityOps(HtaCommon):

    def test_obs_01_tool_log(self):
        """REQ-OBS-01: gọi công cụ qua ToolLoop -> có bản ghi kind=tool, operation, success=True."""
        reg = ToolRegistry()
        reg.tool("fake_balance", "Số dư phép.", {"type": "object", "properties": {}})(lambda ctx: {"remaining": 5})
        llm = FakeLlmClient(replies=[
            {"tool_call": {"name": "fake_balance", "arguments": {}, "call_id": "c1"}},
            {"text": "Anh/chị còn 5 ngày."},
        ])
        env_a = self.env(user=self.u_a)
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        loop = ToolLoop(llm, reg, tool_context(env_a), OdooCallLog(env_a, conv.id), date.today())
        loop.run("Tôi còn mấy ngày phép?")
        logs = self.env[C.M_LOG].with_user(self.env.ref("base.user_admin")).search(
            [("conversation_id", "=", conv.id), ("kind", "=", "tool")]
        )
        self.assertTrue(logs)
        self.assertEqual(logs[0].operation, "fake_balance")
        self.assertTrue(logs[0].success)

    def test_ops_01_readme_for_clean_machine(self):
        """REQ-OPS-02: README có đủ địa chỉ localhost:8069 và lệnh cài hr_timeoff_assistant."""
        path = os.path.join(get_module_path(C.MODULE), "..", "README.md")
        if not os.path.exists(path):
            path = os.path.join(get_module_path(C.MODULE), "README.md")
        if not os.path.exists(path):
            self.skipTest("README.md không nằm cạnh thư mục addon trong container này")
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn("localhost:8069", content)
        self.assertRegex(content, r"-i\s+hr_timeoff_assistant")

    def test_ops_02_green_without_network(self):
        """REQ-OPS-01: FakeLlmClient thay hoàn toàn lớp gọi mô hình -> chạy được khi chặn mạng ra ngoài."""
        real_connect = socket.socket.connect

        def guarded(sock, address):
            if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
                raise OSError(f"Mạng ngoài bị chặn trong test: {address}")
            return real_connect(sock, address)

        fake = FakeLlmClient(intents={"Xin chào": ("policy_query", 0.95)})
        with patch.object(socket.socket, "connect", guarded):
            res = Orchestrator(fake).handle("Xin chào")
        self.assertTrue(res["answer"])
        self.assertEqual(len(fake.calls), 1)
