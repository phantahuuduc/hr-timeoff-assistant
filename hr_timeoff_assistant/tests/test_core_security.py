"""T-CORE-01..02, T-SEC-01..08 (mục 4 Testing Strategy)."""
import csv
import inspect
import os
import re
import unittest

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules import get_module_path
from odoo.tests.common import tagged
from odoo.tools import mute_logger

from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_call_log import OdooCallLog
from ..services.application.prompt_builder import FORBIDDEN_KEYS, sanitize
from ..services.application.tool_loop import ToolLoop
from ..services.application.tool_registry import ToolError, ToolRegistry
from ..services.bootstrap import tool_context
from . import common as C
from .common import HtaCommon


@tagged("post_install", "-at_install")
class TestCore(HtaCommon):

    def test_core_01_install_uninstall_keeps_leaves(self):
        """T-CORE-01 (REQ-CORE-01): gỡ module không làm mất hr.leave."""
        bad = []
        models = self.env["ir.model"].sudo().search([]).filtered(
            lambda m: C.MODULE in [x.strip() for x in (m.modules or "").split(",")]
        )
        for model in models:
            for fname, field in self.env[model.model]._fields.items():
                if field.type == "many2one" and field.comodel_name == "hr.leave" and field.ondelete == "cascade":
                    bad.append(f"{model.model}.{fname}")
        self.assertFalse(bad, f"ondelete=cascade tới hr.leave: {bad}")
        leave_field = self.env["hr.leave"]._fields["assistant_conversation_id"]
        self.assertNotEqual(leave_field.ondelete, "cascade")

    def test_core_02_api_key_not_shown_in_clear(self):
        """T-CORE-02 (REQ-CORE-02): lưu khóa rồi đọc lại form -> không hiện dạng rõ."""
        Settings = self.env["res.config.settings"].with_user(self.env.ref("base.user_admin"))
        if C.CONFIG_KEY_FIELD not in Settings._fields:
            self.skipTest(f"Chờ HTA-07 (chưa có trường {C.CONFIG_KEY_FIELD} trên res.config.settings)")
        raw = "sk-test-1234567890-SECRET"
        s = Settings.create({C.CONFIG_KEY_FIELD: raw})
        s.execute()
        fresh = Settings.create({})
        shown = fresh[C.CONFIG_KEY_FIELD] or ""
        self.assertNotEqual(shown, raw, "Khóa không được trả lại dạng rõ")
        self.assertNotIn(raw, repr(fresh.read([C.CONFIG_KEY_FIELD])))
        arch = Settings.get_view(view_type="form")["arch"]
        self.assertRegex(
            arch,
            r'password\s*=\s*"(True|1)"|widget\s*=\s*"[^"]*password[^"]*"',
            "Trường khóa phải dùng kiểu mật khẩu trong view",
        )


@tagged("post_install", "-at_install")
class TestSecurity(HtaCommon):

    # ---- T-SEC-01 ----
    def test_sec_01_no_sudo_in_personal_data_tools(self):
        """REQ-SEC-01: không có sudo() trong thư mục công cụ services/application/tools/."""
        root = os.path.join(get_module_path(C.MODULE), C.PATH_TOOLS_DIR)
        self.assertTrue(os.path.isdir(root), f"Thiếu thư mục công cụ: {root}")
        offenders = []
        pattern = re.compile(r"\.sudo\s*\(|with_user\s*\(\s*(SUPERUSER_ID|1|self\.env\.ref\(.base\.user_root)")
        for dirpath, _, files in os.walk(root):
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, encoding="utf-8") as fh:
                    for no, line in enumerate(fh, 1):
                        code = line.split("#", 1)[0]
                        if pattern.search(code):
                            offenders.append(f"{os.path.relpath(path, root)}:{no}: {line.strip()}")
        self.assertFalse(offenders, "Công cụ không được dùng sudo():\n" + "\n".join(offenders))

    # ---- T-SEC-02 ----
    def test_sec_02_conversation_private(self):
        """REQ-SEC-03: nv_b không thấy hội thoại của nv_a."""
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        as_b = self.env[C.M_CONVERSATION].with_user(self.u_b)
        self.assertEqual(as_b.search_count([("id", "=", conv.id)]), 0)
        self.assertEqual(len(as_b.search([])), 0)
        with mute_logger("odoo.addons.base.models.ir_rule"), self.assertRaises(AccessError):
            as_b.browse(conv.id).read(["id"])

    # ---- T-SEC-03 ----
    @unittest.skipUnless(C.has_tool(C.TOOL_BALANCE), "Chờ HTA-19 (đăng ký get_leave_balance)")
    def test_sec_03_balance_tool_has_no_employee_param(self):
        """REQ-SEC-01: get_leave_balance không có tham số nhân viên; tham số lạ bị từ chối."""
        env_a = self.as_user(self.u_a)
        decl = next(t for t in C.tool_declarations(env_a) if t["name"] == C.TOOL_BALANCE)
        props = (decl.get("parameters") or decl.get("input_schema") or {}).get("properties", {})
        self.assertFalse({"employee_id", "employee", "user_id", "login"} & set(props))
        for extra in ({"employee_id": self.emp_b.id}, {"user_id": self.u_b.id}):
            with self.assertRaises((ToolError, ValidationError, UserError, ValueError, TypeError)):
                C.call_tool(env_a, C.TOOL_BALANCE, **extra)

    # ---- T-SEC-04 ----
    def test_sec_04_outbound_filter(self):
        """REQ-SEC-05: sanitize và ToolLoop loại mọi khóa nhạy cảm trong FORBIDDEN_KEYS khỏi prompt."""
        forbidden = sorted(FORBIDDEN_KEYS)
        self.assertTrue(forbidden, "FORBIDDEN_KEYS không được rỗng")
        fake_result = {k: f"GIÁ_TRỊ_NHẠY_CẢM_{i}" for i, k in enumerate(forbidden)}
        fake_result["balance"] = 3.0

        cleaned = sanitize({"nested": [fake_result]})
        self.assertNotIn("GIÁ_TRỊ_NHẠY_CẢM", repr(cleaned))
        self.assertEqual(cleaned["nested"][0]["balance"], 3.0)

        reg = ToolRegistry()
        reg.tool("fake_balance", "Số dư phép.", {"type": "object", "properties": {}})(lambda ctx: fake_result)
        llm = FakeLlmClient(replies=[
            {"tool_call": {"name": "fake_balance", "arguments": {}, "call_id": "c1"}},
            {"text": "Anh/chị còn 3 ngày."},
        ])
        env_a = self.env(user=self.u_a)
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        loop = ToolLoop(llm, reg, tool_context(env_a), OdooCallLog(env_a, conv.id))
        loop.run("Tôi còn bao nhiêu ngày phép?")
        last_messages = repr(llm.calls[-1][1]["messages"])
        for k in forbidden:
            self.assertNotIn(k, last_messages, f"Khóa {k!r} lọt vào prompt")
        self.assertNotIn("GIÁ_TRỊ_NHẠY_CẢM", last_messages)

    # ---- T-SEC-05 ----
    def test_sec_05_log_has_no_identifiers(self):
        """REQ-SEC-04: nhật ký không chứa tên, số điện thoại từ câu hỏi."""
        name, phone = "Nguyễn Văn Quyết", "0912345678"
        reg = ToolRegistry()
        reg.tool(
            "fake_balance",
            "Số dư phép.",
            {"type": "object", "properties": {"leave_type_name": {"type": "string"}}},
        )(lambda ctx, leave_type_name=None: {"remaining": 5})
        llm = FakeLlmClient(replies=[
            {"tool_call": {"name": "fake_balance", "arguments": {"leave_type_name": name}, "call_id": "c1"}},
            {"text": "Đã nhận."},
        ])
        env_a = self.env(user=self.u_a)
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        loop = ToolLoop(llm, reg, tool_context(env_a), OdooCallLog(env_a, conv.id))
        loop.run(f"Tôi là {name}, số {phone}, tôi còn mấy ngày phép?")
        logs = self.env[C.M_LOG].with_user(self.env.ref("base.user_admin")).search([("conversation_id", "=", conv.id)])
        self.assertTrue(logs)
        blob = " ".join(str(r.read()) for r in logs)
        self.assertNotIn(name, blob)
        self.assertNotIn(phone, blob)

    # ---- T-SEC-06 ----
    def test_sec_06_no_approval_tools(self):
        """REQ-APPR-03: không công cụ nào gọi action_approve / action_refuse / _action_validate."""
        banned = ("action_approve", "action_refuse", "_action_validate", "action_validate")
        reg = C.tool_registry()
        bad = []
        for name, spec in reg._tools.items():
            src = inspect.getsource(spec.fn)
            bad += [f"{name} gọi {b}" for b in banned if b in src]
        self.assertFalse(bad, "\n".join(bad))
        self.assertFalse({"approve_leave", "refuse_leave", "validate_leave"} & set(reg._tools))

    # ---- T-SEC-07 ----
    def test_sec_07_unique_leave_id_and_double_confirm(self):
        """BR-09, POC-09: UNIQUE(leave_id) trên bảng draft; xác nhận hai lần chỉ ra 1 đơn."""
        self.env.cr.execute(
            """
            SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c
              JOIN pg_class t ON t.oid = c.conrelid
             WHERE t.relname = %s AND c.contype = 'u'""",
            [C.M_DRAFT.replace(".", "_")],
        )
        defs = " ".join(r[0] for r in self.env.cr.fetchall())
        self.assertIn("leave_id", defs, "Thiếu UNIQUE(leave_id)")

        if not C.has_tool(C.TOOL_PREPARE):
            return
        d = C.future_monday(14)
        env_a = self.as_user(self.u_a)
        draft = C.call_tool(env_a, C.TOOL_PREPARE, leave_type_name=self.lt_free.name, date_from=str(d), date_to=str(d))
        before = self.leave_count()
        confirm = self.env[C.M_DRAFT].with_user(self.u_a).browse(draft["draft_id"]).action_confirm
        confirm()
        with self.assertRaises((UserError, ValidationError)):
            confirm()
        self.assertEqual(self.leave_count(), before + 1)

    # ---- T-SEC-08 ----
    def test_sec_08_acl_every_new_model(self):
        """REQ-SEC-02: ir.model.access.csv đủ bốn cờ cho từng cặp model-nhóm; quyền thực tế đúng."""
        path = os.path.join(get_module_path(C.MODULE), "security", "ir.model.access.csv")
        with open(path, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        flags = ("perm_read", "perm_write", "perm_create", "perm_unlink")
        for r in rows:
            for f in flags:
                self.assertIn(r[f], ("0", "1"), f'{r["id"]}: thiếu cờ {f}')
        new_models = self.env["ir.model"].sudo().search([("transient", "=", False)]).filtered(
            lambda m: [x.strip() for x in (m.modules or "").split(",")][:1] == [C.MODULE]
            and not self.env[m.model]._abstract
        )
        self.assertTrue(new_models, "Không tìm thấy model mới nào của module")
        for m in new_models:
            key = "model_" + m.model.replace(".", "_")
            self.assertTrue(
                any(r["model_id:id"].endswith(key) for r in rows),
                f"Model {m.model} chưa có dòng nào trong ir.model.access.csv",
            )

        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        conv.with_user(self.u_a).read(["id"])
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            self.env[C.M_LOG].with_user(self.u_a).search([])

        self.env[C.M_LOG].with_user(self.u_hr).search([])
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            self.env[C.M_LOG].with_user(self.u_hr).create(
                {"user_id": self.u_hr.id, "kind": "tool", "operation": "x"}
            )
        self.env[C.M_LOG].with_user(self.env.ref("base.user_admin")).search([])

        if C.M_DOCUMENT in self.env:
            Doc = self.env[C.M_DOCUMENT]
            fixture = os.path.join(os.path.dirname(__file__), "fixtures", "quy_che_mau.docx")
            with open(fixture, "rb") as fh:
                raw_docx = fh.read()
            att = self.env["ir.attachment"].sudo().create({
                "name": "quy_che_mau.docx",
                "raw": raw_docx,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            })
            doc_vals = {
                "name": "Quy chế test",
                "category": "leave",
                "effective_date": "2026-01-01",
                "attachment_id": att.id,
            }
            self.assertIsNotNone(Doc.with_user(self.u_a).search([]))
            with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
                Doc.with_user(self.u_a).create(doc_vals)
            doc = Doc.with_user(self.u_hr).create(doc_vals)
            doc.write({"name": "Quy chế test 2"})
            doc.unlink()
