# -*- coding: utf-8 -*-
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

from . import common as C
from .common import HtaCommon, HtaHttpCommon
from .fake_llm import FakeLlmClient, text, tool_call

VI_DIACRITICS = re.compile(r'[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]', re.I)
STATES_ODOO19 = {'draft', 'confirm', 'refuse', 'validate1', 'validate'}


def _add_global_holiday(env, d, name='Ngày lễ (test)'):
    return env['resource.calendar.leaves'].sudo().create({
        'name': name, 'calendar_id': env.company.resource_calendar_id.id,
        'date_from': f'{d} 00:00:00', 'date_to': f'{d} 23:59:59', 'resource_id': False,
    })


@unittest.skipUnless(C.has_module(C.PATH_TOOLS), 'Chưa triển khai tools.registry')
@tagged('post_install', '-at_install')
class TestFunctions(HtaCommon):

    def test_func_01_balance_matches_odoo_30_cases(self):
        """REQ-FUNC-02, NFR-05: số dư công cụ = get_allocation_data, 30 ca, khớp 100%."""
        grp_user = self.env.ref('base.group_user')
        mismatches = []
        for i in range(30):
            user = self._mk_user(f'bal_{i}', [grp_user.id])
            emp = self._mk_emp(user, self.dept)
            total = (i % 10) + 1
            alloc = self.env['hr.leave.allocation'].sudo().create({
                'name': f'Cấp {i}', 'holiday_status_id': self.lt_alloc.id, 'employee_id': emp.id,
                'number_of_days': total, 'allocation_type': 'regular'})
            alloc.action_approve()
            used = min(i % total, 4)                  # 0..4 ngày làm việc trong một tuần (không vắt cuối tuần)
            if used:
                d = C.future_monday(20 + i)
                self.new_leave(emp, self.lt_alloc, d, d + timedelta(days=used - 1))
            tool = C.balance_of(C.call_tool(self.env(user=user), C.TOOL_BALANCE), self.lt_alloc)
            odoo = C.odoo_balance(emp, self.lt_alloc)
            if abs(tool - odoo) > 1e-6:
                mismatches.append((i, tool, odoo))
        self.assertFalse(mismatches, f'Lệch số dư (ca, công cụ, Odoo): {mismatches}')

    def test_func_08_holidays_and_accrual_both_sides(self):
        """BR-13, BR-14, DEC-12: leave_rules khớp số ngày Odoo tính và số dư sau khi nạp ngày lễ.

        Ví dụ 30/8-06/9/2027, có hai ngày lễ 1/9 và 2/9 -> 4 ngày trừ phép. Lệch là lỗi cấu hình.
        """
        d_from, d_to = date(2027, 8, 30), date(2027, 9, 6)
        _add_global_holiday(self.env, date(2027, 9, 1))
        _add_global_holiday(self.env, date(2027, 9, 2))
        rules = C.mod(C.PATH_LEAVE_RULES)
        ours = rules.evaluate_leave_request(self.env(user=self.u_a), self.emp_a, self.lt_alloc, d_from, d_to)
        odoo_days = self.env['hr.leave'].with_user(self.u_a).new({
            'employee_id': self.emp_a.id, 'holiday_status_id': self.lt_alloc.id,
            'request_date_from': d_from, 'request_date_to': d_to}).number_of_days
        self.assertEqual(ours['days'], odoo_days)
        self.assertEqual(odoo_days, 4)
        remaining = C.odoo_balance(self.emp_a, self.lt_alloc)
        self.assertAlmostEqual(ours['remaining_after'], remaining - odoo_days)

    def test_func_09_tool_registry_decorator(self):
        """REQ-FUNC-01: đăng ký công cụ bằng decorator, không sửa file điều phối."""
        reg = C.mod(C.PATH_TOOLS)
        schema = {'type': 'object', 'properties': {'x': {'type': 'string'}}, 'required': ['x'],
                  'additionalProperties': False}

        @reg.tool(name='fake_echo', description='Công cụ giả để kiểm thử sổ đăng ký',
                  schema=schema, requires_confirmation=True)
        def fake_echo(env, x):
            return {'echo': x}

        self.addCleanup(reg.TOOLS.pop, 'fake_echo', None)
        decl = next((t for t in C.tool_declarations() if t['name'] == 'fake_echo'), None)
        self.assertIsNotNone(decl, 'Công cụ mới không có trong danh sách khai báo gửi mô hình')
        self.assertTrue(VI_DIACRITICS.search(decl['description']), 'Mô tả phải bằng tiếng Việt')
        self.assertEqual((decl.get('parameters') or decl.get('input_schema'))['required'], ['x'])
        self.assertIs(decl['requires_confirmation'], True)

    def test_func_02_conflicts_three_kinds(self):
        """REQ-FUNC-03, BR-08: đơn trùng của mình, ngày lễ, đồng nghiệp trùng; không lộ lý do nghỉ."""
        d = C.future_monday(16)
        self.new_leave(self.emp_a, self.lt_free, d, d)                                   # đơn của mình
        _add_global_holiday(self.env, d + timedelta(days=1))                              # ngày lễ
        self.new_leave(self.emp_b, self.lt_free, d + timedelta(days=2), d + timedelta(days=2),
                       name='Đi khám bệnh riêng tư')                                      # đồng nghiệp
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_CONFLICTS,
                          date_from=str(d), date_to=str(d + timedelta(days=2)))
        kinds = {c['type'] for c in res['conflicts']}
        self.assertEqual(kinds, {'own_leave', 'public_holiday', 'colleague'})
        self.assertNotIn('khám bệnh', repr(res))

    def test_func_03_prepare_does_not_create_leave(self):
        """REQ-FUNC-04, BR-02: lập bản nháp không tạo hr.leave."""
        d = C.future_monday(17)
        before = self.leave_count()
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_PREPARE, leave_type_id=self.lt_alloc.id,
                          date_from=str(d), date_to=str(d + timedelta(days=1)))
        self.assertTrue(res.get('draft_id'))
        self.assertEqual(self.leave_count(), before)

    def _draft(self, days=2, weeks=18, lt=None):
        d = C.future_monday(weeks)
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_PREPARE,
                          leave_type_id=(lt or self.lt_alloc).id,
                          date_from=str(d), date_to=str(d + timedelta(days=days - 1)))
        return self.env[C.M_DRAFT].with_user(self.u_a).browse(res['draft_id'])

    def test_func_04_confirm_creates_one_leave(self):
        """REQ-FUNC-05: xác nhận bản nháp hợp lệ -> 1 hr.leave, state=confirm, assistant_origin=True."""
        draft = self._draft(days=2)
        before = self.leave_count()
        draft.action_confirm()
        self.assertEqual(self.leave_count(), before + 1)
        leave = self.env['hr.leave'].sudo().search([], order='id desc', limit=1)
        self.assertEqual(leave.state, 'confirm')
        self.assertTrue(leave.assistant_origin)

    def test_func_05_expired_draft_rejected(self):
        """REQ-FUNC-05: bản nháp quá hạn -> từ chối, không tạo đơn."""
        draft = self._draft(days=1, weeks=19)
        draft.sudo().expires_at = date.today() - timedelta(days=1)
        before = self.leave_count()
        with self.assertRaises((UserError, ValidationError)):
            draft.action_confirm()
        self.assertEqual(self.leave_count(), before)


@unittest.skipUnless(C.has_module(C.PATH_TOOLS), 'Chưa triển khai tools.registry')
@tagged('post_install', '-at_install')
class TestFunctionsHttp(HtaHttpCommon):

    def test_func_06_odoo_refuses_over_balance(self):
        """REQ-LEAVE-02, POC-04: bản nháp vượt số dư -> trả lời tiếng Việt, bản nháp giữ lại."""
        self.authenticate('nv_a', 'nv_a')
        d = C.future_monday(22)
        # nv_a được cấp 5 ngày; xin thứ Hai tuần này đến thứ Hai tuần sau = 6 ngày làm việc
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_PREPARE, leave_type_id=self.lt_alloc.id,
                          date_from=str(d), date_to=str(d + timedelta(days=7)))
        draft_id = res['draft_id']
        before = self.leave_count()
        out = self.rpc(C.ROUTE_CONFIRM, draft_id=draft_id)
        self.assertNotEqual(out.get('status'), 'ok')
        self.assertRegex(out.get('reply') or out.get('message') or '', VI_DIACRITICS)
        self.assertEqual(self.leave_count(), before)
        self.assertTrue(self.env[C.M_DRAFT].sudo().browse(draft_id).exists(), 'Bản nháp phải được giữ lại')


@unittest.skipUnless(C.has_module(C.PATH_TOOLS), 'Chưa triển khai tools.registry')
@tagged('post_install', '-at_install')
class TestMyRequests(HtaCommon):

    def test_func_07_my_requests_five_states(self):
        """REQ-FUNC-06: đúng 5 trạng thái Odoo 19, nhãn tiếng Việt."""
        base = C.future_monday(24)
        for i, state in enumerate(sorted(STATES_ODOO19)):
            d = base + timedelta(days=i)
            leave = self.new_leave(self.emp_a, self.lt_free, d, d)
            leave.sudo().write({'state': state})          # dữ liệu nền: ép trạng thái, cho phép sudo
        res = C.call_tool(self.env(user=self.u_a), C.TOOL_MY_REQUESTS)
        got = {r['state'] for r in res['requests']}
        self.assertEqual(got, STATES_ODOO19)
        for r in res['requests']:
            self.assertNotEqual(r['state_label'], r['state'])
            self.assertRegex(r['state_label'], VI_DIACRITICS)


@unittest.skipUnless(C.has_module(C.PATH_TOOLS) and C.has_module(C.PATH_LEAVE_RULES), 'Chưa triển khai tools.registry / leave_rules')
@tagged('post_install', '-at_install')
class TestLeaveFields(HtaCommon):

    def test_leave_01_assistant_origin_flag(self):
        """REQ-LEAVE-01: đơn từ trợ lý đánh dấu; đơn tay mặc định False; hai trường chỉ-đọc cho HR."""
        d = C.future_monday(26)
        manual = self.new_leave(self.emp_a, self.lt_free, d, d)
        self.assertFalse(manual.assistant_origin)
        self.assertFalse(manual.assistant_conversation_id)

        conv = self.env[C.M_CONVERSATION].with_user(self.u_a).create({})
        draft_res = C.call_tool(self.env(user=self.u_a), C.TOOL_PREPARE, leave_type_id=self.lt_free.id,
                                date_from=str(d + timedelta(days=7)), date_to=str(d + timedelta(days=7)),
                                conversation_id=conv.id)
        self.env[C.M_DRAFT].with_user(self.u_a).browse(draft_res['draft_id']).action_confirm()
        leave = self.env['hr.leave'].sudo().search([('assistant_origin', '=', True)], limit=1)
        self.assertTrue(leave)
        self.assertEqual(leave.assistant_conversation_id, conv)

        arch = self.env['hr.leave'].with_user(self.u_hr).get_view(view_type='form')['arch']
        tree = etree.fromstring(arch.encode())
        for fname in ('assistant_origin', 'assistant_conversation_id'):
            nodes = tree.xpath(f'//field[@name="{fname}"]')
            self.assertTrue(nodes, f'Form đơn nghỉ thiếu trường {fname}')
            self.assertIn(nodes[0].get('readonly'), ('1', 'True', 'true'), f'{fname} phải chỉ-đọc')

    def test_leave_02_calendar_day_count(self):
        """REQ-LEAVE-03, POC-16: ba ca tính ngày; bằng số Odoo tính; số hr.leave không đổi."""
        rules = C.mod(C.PATH_LEAVE_RULES)
        mon = C.future_monday(28)
        holiday = mon + timedelta(days=2)
        _add_global_holiday(self.env, holiday)
        cases = {
            'không cuối tuần': (mon, mon + timedelta(days=1), None),            # thứ Hai-thứ Ba
            'vắt qua cuối tuần': (mon + timedelta(days=4), mon + timedelta(days=7), 2),   # thứ Sáu-thứ Hai = 2
            'chứa ngày lễ': (mon, mon + timedelta(days=3), None),                # thứ Hai-thứ Năm, lễ thứ Tư
        }
        before = self.leave_count()
        for name, (a, b, fixed) in cases.items():
            with self.subTest(name):
                ours = rules.evaluate_leave_request(self.env(user=self.u_a), self.emp_a, self.lt_alloc, a, b)
                theirs = self.env['hr.leave'].with_user(self.u_a).new({
                    'employee_id': self.emp_a.id, 'holiday_status_id': self.lt_alloc.id,
                    'request_date_from': a, 'request_date_to': b}).number_of_days
                self.assertEqual(ours['days'], theirs)
                if fixed is not None:
                    self.assertEqual(ours['days'], fixed)
        self.assertEqual(self.leave_count(), before)


@unittest.skipUnless(C.has_module(C.PATH_TOOLS), 'Chưa triển khai tools.registry')
@tagged('post_install', '-at_install')
class TestApproval(HtaCommon):

    def test_appr_01_pending_approvals(self):
        """REQ-APPR-02: ql thấy đơn của nv_a; nv_b không có quyền dùng công cụ."""
        d = C.future_monday(30)
        leave = self.new_leave(self.emp_a, self.lt_alloc, d, d)
        res = C.call_tool(self.env(user=self.u_ql), C.TOOL_PENDING)
        self.assertIn(leave.id, [r['leave_id'] for r in res['requests']])
        with self.assertRaises((AccessError, UserError)):
            C.call_tool(self.env(user=self.u_b), C.TOOL_PENDING)

    def test_appr_02_context_summary_in_chatter(self):
        """REQ-APPR-01: đơn vào confirm -> chatter có thông điệp bốn chỉ số, khớp ORM.

        GIẢ ĐỊNH bốn chỉ số (xem bản chốt của vùng 02): số ngày xin, số dư còn lại,
        số đồng nghiệp cùng phòng nghỉ trùng, số đơn đang chờ duyệt của người xin.
        """
        d = C.future_monday(32)
        self.new_leave(self.emp_b, self.lt_free, d, d)                      # 1 đồng nghiệp trùng
        leave = self.new_leave(self.emp_a, self.lt_alloc, d, d + timedelta(days=1))
        msgs = leave.sudo().message_ids.filtered(lambda m: '<li' in (m.body or ''))
        self.assertTrue(msgs, 'Chatter chưa có thông điệp tóm tắt')
        items = etree.HTML(msgs[0].body).xpath('//li')
        self.assertEqual(len(items), 4, 'Phải có đúng bốn chỉ số')
        numbers = [float(x.replace(',', '.')) for li in items for x in re.findall(r'\d+(?:[.,]\d+)?', li.text_content())[:1]]
        expected = [leave.number_of_days,
                    C.odoo_balance(self.emp_a, self.lt_alloc),
                    1.0,
                    float(self.env['hr.leave'].sudo().search_count(
                        [('employee_id', '=', self.emp_a.id), ('state', 'in', ('confirm', 'validate1'))]))]
        self.assertEqual(numbers, expected)


@tagged('post_install', '-at_install')
class TestObservabilityOps(HtaCommon):

    def test_obs_01_tool_log(self):
        """REQ-OBS-01: gọi công cụ -> có bản ghi kind=tool, tên công cụ, kết quả."""
        fake = FakeLlmClient([tool_call(C.TOOL_BALANCE), text('Bạn còn 5 ngày.')])
        with C.use_fake_llm(fake):
            C.send_chat(self.env(user=self.u_a), 'Tôi còn mấy ngày phép?')
        logs = self.env[C.M_LOG].with_user(self.env.ref('base.user_admin')).search([('kind', '=', 'tool')])
        self.assertTrue(logs)
        self.assertEqual(logs[0].tool_name, C.TOOL_BALANCE)
        self.assertTrue(logs[0].result)

    def test_ops_01_readme_for_clean_machine(self):
        """REQ-OPS-02: phần tự động = README có đủ bước. Phần chạy thật là kịch bản tay
        (thành viên không viết README làm theo từ đầu), ghi trong docs/testing/E2E_Scenarios.md."""
        path = os.path.join(get_module_path(C.MODULE), '..', 'README.md')
        if not os.path.exists(path):
            path = os.path.join(get_module_path(C.MODULE), 'README.md')
        self.assertTrue(os.path.exists(path), 'Thiếu README.md')
        content = open(path, encoding='utf-8').read()
        self.assertIn('localhost:8069', content)
        self.assertRegex(content, r'-i\s+hr_timeoff_assistant')

    def test_ops_02_green_without_network(self):
        """REQ-OPS-01: FakeLlmClient thay hoàn toàn lớp gọi mô hình -> chạy được khi chặn mạng ra ngoài."""
        real_connect = socket.socket.connect

        def guarded(sock, address):
            if isinstance(address, tuple) and address[0] not in ('127.0.0.1', '::1', 'localhost'):
                raise OSError(f'Mạng ngoài bị chặn trong test: {address}')
            return real_connect(sock, address)

        fake = FakeLlmClient([text('Xin chào.')])
        with patch.object(socket.socket, 'connect', guarded), C.use_fake_llm(fake):
            res = C.send_chat(self.env(user=self.u_a), 'Xin chào')
        self.assertEqual(res.get('status', 'ok'), 'ok')
        self.assertEqual(fake.call_count, 1)
