# -*- coding: utf-8 -*-
"""T-CORE-01..02, T-SEC-01..08  (mục 4 Testing Strategy)."""
import csv
import os
import re

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules import get_module_path
from odoo.tests.common import tagged

from . import common as C
from .common import HtaCommon
from .fake_llm import FakeLlmClient, text, tool_call


@tagged('post_install', '-at_install')
class TestCore(HtaCommon):

    def test_core_01_install_uninstall_keeps_leaves(self):
        """T-CORE-01 (REQ-CORE-01): gỡ module không làm mất hr.leave.

        Hai nửa:
        - Nửa tĩnh (ở đây): không trường nào của module trỏ tới hr.leave với
          ondelete='cascade', nên gỡ module / xóa hội thoại không kéo theo xóa đơn nghỉ.
        - Nửa thật (tools/scripts/t_core_01_install_uninstall.sh): cài trên DB trống và DB có
          dữ liệu, đếm hr.leave trước/sau khi gỡ. Không gỡ module ngay trong TransactionCase
          vì làm hỏng registry cho các test sau.
        """
        bad = []
        for model in self.env['ir.model'].sudo().search([('modules', 'like', C.MODULE)]):
            for fname, field in self.env[model.model]._fields.items():
                if field.type in ('many2one',) and field.comodel_name == 'hr.leave' \
                        and field.ondelete == 'cascade':
                    bad.append(f'{model.model}.{fname}')
        self.assertFalse(bad, f'ondelete=cascade tới hr.leave: {bad}')
        leave_field = self.env['hr.leave']._fields['assistant_conversation_id']
        self.assertNotEqual(leave_field.ondelete, 'cascade')

    def test_core_02_api_key_not_shown_in_clear(self):
        """T-CORE-02 (REQ-CORE-02): lưu khóa rồi đọc lại form -> không hiện dạng rõ."""
        raw = 'sk-test-1234567890-SECRET'
        Settings = self.env['res.config.settings'].with_user(self.env.ref('base.user_admin'))
        s = Settings.create({C.CONFIG_KEY_FIELD: raw})
        s.execute()
        fresh = Settings.create({})
        shown = fresh[C.CONFIG_KEY_FIELD] or ''
        self.assertNotEqual(shown, raw, 'Khóa không được trả lại dạng rõ')
        self.assertNotIn(raw, repr(fresh.read([C.CONFIG_KEY_FIELD])))
        arch = Settings.get_view(view_type='form')['arch']
        self.assertRegex(arch, r'password\s*=\s*"(True|1)"|widget\s*=\s*"[^"]*password[^"]*"',
                         'Trường khóa phải dùng kiểu mật khẩu trong view')


@tagged('post_install', '-at_install')
class TestSecurity(HtaCommon):

    # ---- T-SEC-01 ----
    def test_sec_01_no_sudo_in_personal_data_tools(self):
        """REQ-SEC-01: không có sudo() trong công cụ đọc dữ liệu cá nhân."""
        root = os.path.join(get_module_path(C.MODULE), C.PATH_TOOLS_DIR)
        offenders = []
        for dirpath, _, files in os.walk(root):
            for fn in files:
                if not fn.endswith('.py'):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, encoding='utf-8') as fh:
                    for no, line in enumerate(fh, 1):
                        code = line.split('#', 1)[0]
                        if re.search(r'\.sudo\s*\(|with_user\s*\(\s*(SUPERUSER_ID|1|self\.env\.ref\(.base\.user_root)', code):
                            offenders.append(f'{os.path.relpath(path, root)}:{no}: {line.strip()}')
        self.assertFalse(offenders, 'Công cụ không được dùng sudo():\n' + '\n'.join(offenders))

    # ---- T-SEC-02 ----
    def test_sec_02_conversation_private(self):
        """REQ-SEC-03: nv_b không thấy hội thoại của nv_a."""
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        as_b = self.env[C.M_CONVERSATION].with_user(self.u_b)
        self.assertEqual(as_b.search_count([('id', '=', conv.id)]), 0)
        self.assertEqual(len(as_b.search([])), 0)
        with self.assertRaises(AccessError):
            as_b.browse(conv.id).read(['id'])

    # ---- T-SEC-03 ----
    def test_sec_03_balance_tool_has_no_employee_param(self):
        """REQ-SEC-01: get_leave_balance không có tham số nhân viên; tham số lạ bị schema từ chối."""
        decl = next(t for t in C.tool_declarations() if t['name'] == C.TOOL_BALANCE)
        props = (decl.get('parameters') or decl.get('input_schema') or {}).get('properties', {})
        self.assertFalse({'employee_id', 'employee', 'user_id', 'login'} & set(props))
        env_a = self.as_user(self.u_a)
        for extra in ({'employee_id': self.emp_b.id}, {'user_id': self.u_b.id}):
            with self.assertRaises((ValidationError, UserError, ValueError, TypeError)):
                C.call_tool(env_a, C.TOOL_BALANCE, **extra)

    # ---- T-SEC-04 ----
    def test_sec_04_outbound_filter(self):
        """REQ-SEC-05: prompt cuối không chứa khóa nào trong FORBIDDEN_KEYS."""
        privacy = C.mod(C.PATH_FILTER)
        forbidden = list(privacy.FORBIDDEN_KEYS)
        self.assertTrue(forbidden, 'FORBIDDEN_KEYS không được rỗng')
        fake_result = {k: f'GIÁ_TRỊ_NHẠY_CẢM_{i}' for i, k in enumerate(forbidden)}
        fake_result['balance'] = 3.0
        fake = FakeLlmClient([tool_call(C.TOOL_BALANCE), text('Bạn còn 3 ngày.')])
        with C.use_fake_llm(fake), self.patch_tool(C.TOOL_BALANCE, fake_result):
            C.send_chat(self.env(user=self.u_a), 'Tôi còn bao nhiêu ngày phép?')
        prompt = fake.last_prompt()
        for k in forbidden:
            self.assertNotIn(k, prompt, f'Khóa {k!r} lọt vào prompt')
        self.assertNotIn('GIÁ_TRỊ_NHẠY_CẢM', prompt)

    def patch_tool(self, name, result):
        from unittest.mock import patch
        return patch.object(C.mod(C.PATH_TOOLS), 'dispatch', lambda env, n, a: result if n == name else None)

    # ---- T-SEC-05 ----
    def test_sec_05_log_has_no_identifiers(self):
        """REQ-SEC-04: nhật ký không chứa tên, số điện thoại trong câu hỏi."""
        name, phone = 'Nguyễn Văn Quyết', '0912345678'
        fake = FakeLlmClient([text('Đã nhận.')])
        with C.use_fake_llm(fake):
            C.send_chat(self.env(user=self.u_a), f'Tôi là {name}, số {phone}, tôi còn mấy ngày phép?')
        blob = ' '.join(
            str(r.read()) for r in self.env[C.M_LOG].with_user(self.env.ref('base.user_admin')).search([]))
        self.assertNotIn(name, blob)
        self.assertNotIn(phone, blob)

    # ---- T-SEC-06 ----
    def test_sec_06_no_approval_tools(self):
        """REQ-APPR-03: không công cụ nào gọi action_approve / action_refuse / _action_validate."""
        banned = ('action_approve', 'action_refuse', '_action_validate', 'action_validate')
        reg = C.mod(C.PATH_TOOLS)
        import inspect
        bad = []
        for name, fn in reg.TOOLS.items():
            src = inspect.getsource(getattr(fn, 'func', fn))
            bad += [f'{name} gọi {b}' for b in banned if b in src]
        self.assertFalse(bad, '\n'.join(bad))
        self.assertFalse({'approve_leave', 'refuse_leave', 'validate_leave'} & set(reg.TOOLS))

    # ---- T-SEC-07 ----
    def test_sec_07_unique_leave_id_and_double_confirm(self):
        """BR-09, POC-09: UNIQUE(leave_id); xác nhận hai lần chỉ ra 1 đơn."""
        self.env.cr.execute("""
            SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c
              JOIN pg_class t ON t.oid = c.conrelid
             WHERE t.relname = %s AND c.contype = 'u'""", [C.M_DRAFT.replace('.', '_')])
        defs = ' '.join(r[0] for r in self.env.cr.fetchall())
        self.assertIn('leave_id', defs, 'Thiếu UNIQUE(leave_id)')

        d = C.future_monday(14)
        env_a = self.as_user(self.u_a)
        draft = C.call_tool(env_a, C.TOOL_PREPARE, leave_type_id=self.lt_free.id,
                            date_from=str(d), date_to=str(d))
        before = self.leave_count()
        confirm = self.env[C.M_DRAFT].with_user(self.u_a).browse(draft['draft_id']).action_confirm
        confirm()
        with self.assertRaises((UserError, ValidationError)):
            confirm()
        self.assertEqual(self.leave_count(), before + 1)

    # ---- T-SEC-08 ----
    def test_sec_08_acl_every_new_model(self):
        """REQ-SEC-02: ir.model.access.csv đủ bốn cờ cho từng cặp model-nhóm; quyền thực tế đúng."""
        path = os.path.join(get_module_path(C.MODULE), 'security', 'ir.model.access.csv')
        with open(path, encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        flags = ('perm_read', 'perm_write', 'perm_create', 'perm_unlink')
        for r in rows:
            for f in flags:
                self.assertIn(r[f], ('0', '1'), f'{r["id"]}: thiếu cờ {f}')
        new_models = self.env['ir.model'].sudo().search([('modules', 'like', C.MODULE), ('transient', '=', False)])
        for m in new_models:
            key = 'model_' + m.model.replace('.', '_')
            self.assertTrue(any(r['model_id:id'].endswith(key) for r in rows),
                            f'Model {m.model} chưa có dòng nào trong ir.model.access.csv')

        # nv_a: đọc tài liệu; đọc + tạo hội thoại của mình; không ghi tài liệu
        Doc = self.env[C.M_DOCUMENT]
        self.assertTrue(Doc.with_user(self.u_a).search([]) is not None)
        with self.assertRaises(AccessError):
            Doc.with_user(self.u_a).create({'name': 'x'})
        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        conv.with_user(self.u_a).read(['id'])
        # hr: toàn quyền trên tài liệu
        doc = Doc.with_user(self.u_hr).create({'name': 'Quy chế test'})
        doc.write({'name': 'Quy chế test 2'})
        doc.unlink()
        # chỉ base.group_system truy cập model cấu hình và nhật ký
        for model in (C.M_CONFIG, C.M_LOG):
            for user in (self.u_a, self.u_hr):
                with self.assertRaises(AccessError, msg=f'{user.login} không được truy cập {model}'):
                    self.env[model].with_user(user).search([])
            self.env[model].with_user(self.env.ref('base.user_admin')).search([])
