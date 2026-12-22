"""Nền chung cho bộ test hr_timeoff_assistant (Odoo 19).

ĐIỂM NỐI VỚI MÃ NGUỒN MODULE
Tài liệu Testing Strategy không nêu tên model / hàm cụ thể của module, nên mọi tên
được giả định nằm ở MỘT chỗ duy nhất là file này (khối "ĐIỂM NỐI"). Khi mã module
đặt tên khác, chỉ cần sửa tại đây, các file test_*.py không phải đổi.
"""
import json
from contextlib import contextmanager
from datetime import date, timedelta
from importlib import import_module
from unittest.mock import patch

from odoo.tests.common import HttpCase, TransactionCase, tagged  # noqa: F401

MODULE = 'hr_timeoff_assistant'

# ============================ ĐIỂM NỐI (sửa nếu tên khác) ====================
M_CONVERSATION = 'hr.timeoff.assistant.conversation'    # hội thoại
M_MESSAGE = 'hr.timeoff.assistant.message'              # tin nhắn
M_DOCUMENT = 'hr.timeoff.assistant.document'            # tài liệu quy chế
M_LOG = 'hr.timeoff.assistant.log'                      # nhật ký (trường kind: 'tool', ...)
M_DRAFT = 'hr.timeoff.assistant.draft'                  # bản nháp đơn nghỉ (trường expires_at)
M_CONFIG = 'hr.timeoff.assistant.config'                # cấu hình (chỉ base.group_system)
CONFIG_KEY_FIELD = 'hta_api_key'       # trường khóa API trong res.config.settings

M_SERVICE = 'hta.chat.service'         # dịch vụ chat: send(text, conversation=None) -> dict
ROUTE_SEND = '/hr_timeoff_assistant/chat/send'
ROUTE_CONFIRM = '/hr_timeoff_assistant/chat/confirm'

# Đường dẫn Python (trong odoo.addons.hr_timeoff_assistant.<...>)
PATH_LLM_FACTORY = f'odoo.addons.{MODULE}.services.llm.get_client'
PATH_TOOLS = f'odoo.addons.{MODULE}.tools.registry'      # TOOLS, tool(), dispatch(), declarations()
PATH_FILTER = f'odoo.addons.{MODULE}.services.privacy'   # FORBIDDEN_KEYS, sanitize()
PATH_CHUNKER = f'odoo.addons.{MODULE}.services.chunker'  # split_document()
PATH_LEAVE_RULES = f'odoo.addons.{MODULE}.services.leave_rules'  # evaluate_leave_request()
PATH_VECTOR = f'odoo.addons.{MODULE}.services.vector_store'      # collection_name(), ...
PATH_TOOLS_DIR = 'tools'               # thư mục lớp công cụ, để quét sudo()

# Tên công cụ (khớp mục 4)
TOOL_BALANCE = 'get_leave_balance'
TOOL_CONFLICTS = 'check_leave_conflicts'
TOOL_PREPARE = 'prepare_leave_request'
TOOL_MY_REQUESTS = 'get_my_leave_requests'
TOOL_PENDING = 'get_pending_approvals'
# =============================================================================


def mod(path):
    """Import theo đường dẫn ở trên, lỗi rõ ràng nếu module đặt tên khác."""
    return import_module(path)


def has_module(path):
    """Kiểm tra module Python đã tồn tại chưa (dùng cho unittest.skipUnless)."""
    try:
        import_module(path)
        return True
    except ImportError:
        return False


def call_tool(env, name, **arguments):
    """Gọi công cụ qua sổ đăng ký, bằng đúng quyền của env (không sudo)."""
    return mod(PATH_TOOLS).dispatch(env, name, arguments)


def send_chat(env, message, conversation=None):
    """Gửi một tin nhắn qua dịch vụ chat (cùng đường đi với endpoint chat/send)."""
    return env[M_SERVICE].send(message, conversation=conversation)


def balance_of(result, leave_type):
    """Rút số dư của một loại phép từ kết quả get_leave_balance.
    GIẢ ĐỊNH hình dạng: {'balances': [{'leave_type_id': int, 'remaining': float}, ...]}"""
    for item in result['balances']:
        if item['leave_type_id'] == leave_type.id:
            return item['remaining']
    raise AssertionError(f'Không có số dư cho loại phép {leave_type.name}')


def odoo_balance(employee, leave_type):
    """Số dư theo Odoo (cùng nguồn với màn hình Time Off): hr.employee.get_allocation_data."""
    data = employee.get_allocation_data(leave_type)
    return data[employee][0][1]['remaining_leaves']


def tool_declarations():
    return mod(PATH_TOOLS).declarations()


@contextmanager
def use_fake_llm(fake):
    """Thay toàn bộ lớp gọi mô hình bằng FakeLlmClient: không gọi API thật."""
    with patch(PATH_LLM_FACTORY, return_value=fake):
        yield fake


def future_monday(weeks=10):
    """Thứ Hai trong tương lai, để không vướng luật 'không hủy đơn đã qua'."""
    today = date.today()
    d = today + timedelta(weeks=weeks)
    return d - timedelta(days=d.weekday())


class HtaCommon(TransactionCase):
    """Dữ liệu mục 3: nv_a, nv_b, ql, hr; hai loại phép. Tự tạo, không dùng demo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept = env['hr.department'].create({'name': 'Kế toán (test)'})

        grp_user = env.ref('base.group_user')
        grp_hr = env.ref('hr_holidays.group_hr_holidays_user')
        # Odoo 19: trường nhóm của res.users là `group_ids` (trước 18 là `groups_id`)
        cls.u_a = cls._mk_user('nv_a', [grp_user.id])
        cls.u_b = cls._mk_user('nv_b', [grp_user.id])
        cls.u_ql = cls._mk_user('ql', [grp_user.id])
        cls.u_hr = cls._mk_user('hr', [grp_user.id, grp_hr.id])

        cls.emp_ql = cls._mk_emp(cls.u_ql, cls.dept)
        cls.emp_a = cls._mk_emp(cls.u_a, cls.dept, manager_user=cls.u_ql)
        cls.emp_b = cls._mk_emp(cls.u_b, cls.dept)
        cls.emp_hr = cls._mk_emp(cls.u_hr, cls.dept)
        # `ql` là leave_manager_id của nv_a và tự có nhóm responsible
        cls.emp_a.leave_manager_id = cls.u_ql
        # ql là leave_manager_id nên Odoo tự cấp nhóm responsible; test T-APPR-01 dựa vào điều này
        assert cls.env.ref('hr_holidays.group_hr_holidays_responsible') in cls.u_ql.group_ids

        LT = env['hr.leave.type']
        cls.lt_alloc = LT.create({
            'name': 'Phép năm (test)', 'requires_allocation': 'yes',
            'leave_validation_type': 'manager', 'request_unit': 'day',
        })
        cls.lt_free = LT.create({
            'name': 'Việc riêng không cấp phép (test)', 'requires_allocation': 'no',
            'leave_validation_type': 'no_validation', 'request_unit': 'day',
        })
        # Cấp 5 ngày cho nv_a (thiết lập dữ liệu nền, được phép dùng sudo)
        alloc = env['hr.leave.allocation'].sudo().create({
            'name': 'Cấp phép test', 'holiday_status_id': cls.lt_alloc.id,
            'employee_id': cls.emp_a.id, 'number_of_days': 5,
            'allocation_type': 'regular',
        })
        alloc.action_approve()

    # ---- tiện ích ----
    @classmethod
    def _mk_user(cls, login, group_ids):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'email': f'{login}@test.example',
            'group_ids': [(6, 0, group_ids)], 'password': login,
        })

    @classmethod
    def _mk_emp(cls, user, dept, manager_user=None):
        emp = cls.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
        vals = {'name': user.name, 'user_id': user.id, 'department_id': dept.id}
        if manager_user:
            vals['leave_manager_id'] = manager_user.id
        if emp:
            emp.write(vals)
            return emp
        return cls.env['hr.employee'].create(vals)

    def as_user(self, user):
        """Môi trường chạy bằng quyền người dùng thật."""
        return self.env(user=user)

    def new_leave(self, emp, leave_type, d_from, d_to, **kw):
        vals = {'employee_id': emp.id, 'holiday_status_id': leave_type.id,
                'request_date_from': d_from, 'request_date_to': d_to}
        vals.update(kw)
        return self.env['hr.leave'].with_user(emp.user_id).create(vals)

    def leave_count(self):
        return self.env['hr.leave'].sudo().search_count([])


class HtaHttpCommon(HtaCommon, HttpCase):
    """HtaCommon + HttpCase: đăng nhập được bằng nv_a/nv_a, nv_b/nv_b, ql/ql, hr/hr."""

    def rpc(self, route, **params):
        resp = self.url_open(
            route, data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
            headers={'Content-Type': 'application/json'})
        body = resp.json()
        return body.get('result', body)


# ---------------------------------------------------------------------------
# Nền test hiện có của repo (HTA-04/05/06), giữ nguyên để test_models/test_security/test_hr_leave vẫn chạy.
# ---------------------------------------------------------------------------
from odoo.tests import new_test_user


class AssistantCase(TransactionCase):
    """Hai nhân viên A, B, một cán bộ nhân sự và một loại nghỉ không cần cấp phép."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_a = new_test_user(cls.env, login="hta_user_a", groups="base.group_user")
        cls.user_b = new_test_user(cls.env, login="hta_user_b", groups="base.group_user")
        cls.user_hr = new_test_user(
            cls.env, login="hta_hr_officer",
            groups="base.group_user,hr_holidays.group_hr_holidays_user")
        Employee = cls.env["hr.employee"]
        cls.employee_a = Employee.create({"name": "Nhân viên A", "user_id": cls.user_a.id})
        cls.employee_b = Employee.create({"name": "Nhân viên B", "user_id": cls.user_b.id})
        cls.leave_type = cls.env["hr.leave.type"].create({
            "name": "Nghỉ thử nghiệm HTA",
            "requires_allocation": False,
            "request_unit": "day",
        })
        cls.Conversation = cls.env["hr.timeoff.assistant.conversation"]
        cls.Message = cls.env["hr.timeoff.assistant.message"]
        cls.Draft = cls.env["hr.timeoff.assistant.draft"]
        cls.Log = cls.env["hr.timeoff.assistant.log"]

    # Dữ liệu mẫu tạo bằng env của test (quyền hệ thống). Việc kiểm tra quyền người dùng
    # nằm ở test_security.py (HTA-05), nơi gọi with_user() trên từng thao tác.
    @classmethod
    def _new_conversation(cls, user, text="Tôi còn bao nhiêu ngày phép năm?"):
        conversation = cls.Conversation.create({"user_id": user.id})
        cls.Message.create({
            "conversation_id": conversation.id, "role": "user", "content": text})
        return conversation

    @classmethod
    def _new_draft(cls, user, employee, conversation=None):
        return cls.Draft.create({
            "user_id": user.id,
            "employee_id": employee.id,
            "conversation_id": conversation.id if conversation else False,
            "holiday_status_id": cls.leave_type.id,
            "date_from": "2027-03-01 01:00:00",
            "date_to": "2027-03-01 10:00:00",
            "number_of_days": 1,
            "reason": "Việc gia đình",
        })

    def _new_leave(self, employee, day="2027-03-01"):
        return self.env["hr.leave"].create({
            "employee_id": employee.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": day,
            "request_date_to": day,
        })
