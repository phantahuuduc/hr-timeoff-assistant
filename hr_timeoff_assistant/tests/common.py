"""Dữ liệu dùng chung cho test của module (SDS 11.1) và nền kiểm thử Hi5 (vùng 04).

Giữ nguyên ``AssistantCase`` của repo để toàn bộ test trên ``main`` chạy không đổi.
Các tên model, route và đường dẫn Python của bộ test vùng 04 được nối trực tiếp vào
kiến trúc hexagonal (DEC-14, PR #33) trong khối "ĐIỂM NỐI" bên dưới.
"""
import json
import os
from contextlib import contextmanager
from datetime import date, timedelta
from importlib import import_module
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged  # noqa: F401

from ..services.domain.holiday_periods import known_holidays

MODULE = "hr_timeoff_assistant"

# ============================ ĐIỂM NỐI VỚI MÃ THẬT (HEXAGONAL) ===============
M_CONVERSATION = "hr.timeoff.assistant.conversation"
M_MESSAGE = "hr.timeoff.assistant.message"
M_DRAFT = "hr.timeoff.assistant.draft"
M_LOG = "hr.timeoff.assistant.log"
M_DOCUMENT = "hr.timeoff.assistant.document"   # chờ HTA-14
M_CONFIG = "hr.timeoff.assistant.config"       # chờ HTA-07 (nếu tách model riêng)
CONFIG_KEY_FIELD = "hta_api_key"               # chờ HTA-07 trên res.config.settings

ROUTE_SEND = "/hr_timeoff_assistant/chat/send"
ROUTE_HISTORY = "/hr_timeoff_assistant/chat/history"
ROUTE_CONFIRM = "/hr_timeoff_assistant/chat/confirm"

# Đường dẫn Python thật trong kiến trúc hexagonal (services/domain, ports, application, adapters)
PATH_CHAT_CONTROLLER = f"odoo.addons.{MODULE}.controllers.chat_controller"
PATH_BOOTSTRAP = f"odoo.addons.{MODULE}.services.bootstrap"
PATH_LLM = f"odoo.addons.{MODULE}.services.ports.llm"
PATH_FAKE_LLM = f"odoo.addons.{MODULE}.services.adapters.fake_llm"
PATH_ORCHESTRATOR = f"odoo.addons.{MODULE}.services.application.orchestrator"
PATH_TOOL_REGISTRY = f"odoo.addons.{MODULE}.services.application.tool_registry"
PATH_TOOL_LOOP = f"odoo.addons.{MODULE}.services.application.tool_loop"
PATH_TOOLS = f"odoo.addons.{MODULE}.services.application.tools"
PATH_FILTER = f"odoo.addons.{MODULE}.services.application.prompt_builder"
PATH_CALL_LOG = f"odoo.addons.{MODULE}.services.adapters.odoo_call_log"
PATH_LEAVE_ADAPTER = f"odoo.addons.{MODULE}.services.adapters.odoo_leave"
PATH_LEAVE_POLICY = f"odoo.addons.{MODULE}.services.domain.leave_rules.leave_policy"
# Đường dẫn các thành phần chờ Sprint sau (HTA-14..16, HTA-26)
PATH_CHUNKER = f"odoo.addons.{MODULE}.services.domain.chunker"
PATH_VECTOR = f"odoo.addons.{MODULE}.services.adapters.chroma_index"
PATH_RAG = f"odoo.addons.{MODULE}.services.application.rag_service"
PATH_TOOLS_DIR = os.path.join("services", "application", "tools")

# Tên công cụ (khớp SDS 5.4.2 / Testing Strategy mục 4)
TOOL_BALANCE = "get_leave_balance"
TOOL_CONFLICTS = "check_leave_conflict"
TOOL_PREPARE = "prepare_leave_request"
TOOL_MY_REQUESTS = "get_my_leave_requests"
TOOL_PENDING = "get_pending_approvals"
# =============================================================================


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


# ---- tiện ích cho bộ kiểm thử vùng 04 -------------------------------------

def mod(path):
    """Import theo đường dẫn thật trong module."""
    return import_module(path)


def has_module(path):
    """Kiểm tra module Python đã tồn tại chưa (dùng cho unittest.skipUnless)."""
    try:
        import_module(path)
        return True
    except ImportError:
        return False


def tool_registry():
    return mod(PATH_TOOLS).registry


def has_tool(name):
    """Kiểm tra công cụ nghiệp vụ đã được đăng ký trong services/application/tools/ chưa."""
    try:
        return name in tool_registry()._tools
    except Exception:
        return False


def call_tool(env, name, **arguments):
    """Gọi công cụ qua sổ đăng ký với tool_context(env) bằng quyền người hỏi (không sudo)."""
    ctx = mod(PATH_BOOTSTRAP).tool_context(env)
    # Công cụ chưa đưa cho mô hình (expose_to_model=False) vẫn cần kiểm được phần nghiệp vụ (HTA-23).
    spec = tool_registry()._tools.get(name)
    return tool_registry().dispatch(ctx, name, arguments, from_model=spec is None or spec.expose_to_model)


def confirm_draft(env, draft_id):
    """Xác nhận bản nháp đúng như endpoint chat/confirm: LeaveRequestService.submit (HTA-24, SDS 2.4)."""
    return mod(PATH_BOOTSTRAP).leave_request_service(env).submit(draft_id)


def tool_declarations(env):
    ctx = mod(PATH_BOOTSTRAP).tool_context(env)
    return tool_registry().declarations(ctx)


def balance_of(result, leave_type):
    """Rút số dư của một loại phép từ kết quả get_leave_balance."""
    for item in result["balances"]:
        if item.get("leave_type_id") == leave_type.id or item.get("name") == leave_type.name:
            return item["remaining"]
    raise AssertionError(f"Không có số dư cho loại phép {leave_type.name}")


def odoo_balance(employee, leave_type):
    """Số dư theo Odoo (cùng nguồn với màn hình Time Off): hr.leave.type.get_allocation_data."""
    data = leave_type.get_allocation_data(employee)
    return data[employee][0][1]["virtual_remaining_leaves"]


@contextmanager
def use_fake_llm(fake):
    """Thay ChatController._llm_client bằng FakeLlmClient: không gọi API thật."""
    ctrl = mod(PATH_CHAT_CONTROLLER).ChatController
    with patch.object(ctrl, "_llm_client", lambda controller, env: fake):
        yield fake


def future_monday(weeks=10):
    """Thứ Hai trong tương lai, để không vướng luật 'không hủy đơn đã qua'. Bỏ qua tuần có ngày lễ."""
    monday = date.today() - timedelta(days=date.today().weekday())
    while weeks:
        monday += timedelta(weeks=1)
        weeks -= not _has_holiday(monday)
    return monday


def _has_holiday(monday):
    """Tuần có ngày lễ thì đơn mẫu bị chặn hoặc ra số ngày khác, tùy hôm chạy test (HTA-65)."""
    return any(monday <= holiday.day < monday + timedelta(days=7) for holiday in known_holidays(monday.year, {5, 6}))


class HtaCommon(TransactionCase):
    """Dữ liệu mục 3: nv_a, nv_b, ql, hr; hai loại phép. Tự tạo, không dùng demo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept = env["hr.department"].create({"name": "Kế toán (test)"})

        cls.u_a = new_test_user(env, login="nv_a", groups="base.group_user", tz="UTC")
        cls.u_b = new_test_user(env, login="nv_b", groups="base.group_user", tz="UTC")
        cls.u_ql = new_test_user(env, login="ql", groups="base.group_user", tz="UTC")
        cls.u_hr = new_test_user(
            env, login="hr", groups="base.group_user,hr_holidays.group_hr_holidays_user", tz="UTC"
        )

        cls.emp_ql = cls._mk_emp(cls.u_ql, cls.dept)
        cls.emp_a = cls._mk_emp(cls.u_a, cls.dept, manager_user=cls.u_ql)
        cls.emp_b = cls._mk_emp(cls.u_b, cls.dept)
        cls.emp_hr = cls._mk_emp(cls.u_hr, cls.dept)
        cls.emp_a.leave_manager_id = cls.u_ql

        LT = env["hr.leave.type"]
        cls.lt_alloc = LT.create({
            "name": "Phép năm (test)",
            "requires_allocation": True,
            "leave_validation_type": "manager",
            "request_unit": "day",
        })
        cls.lt_free = LT.create({
            "name": "Việc riêng không cấp phép (test)",
            "requires_allocation": False,
            "leave_validation_type": "no_validation",
            "request_unit": "day",
        })
        # Cấp 5 ngày cho nv_a (thiết lập dữ liệu nền, được phép dùng sudo)
        alloc = env["hr.leave.allocation"].sudo().create({
            "name": "Cấp phép test",
            "holiday_status_id": cls.lt_alloc.id,
            "employee_id": cls.emp_a.id,
            "number_of_days": 5,
            "allocation_type": "regular",
        })
        if alloc.state != "validate":
            alloc.action_approve()

    @classmethod
    def _mk_user(cls, login, group_ids):
        return cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": login,
            "login": login,
            "email": f"{login}@test.example",
            "group_ids": [(6, 0, group_ids)],
            "password": login,
            "tz": "UTC",
        })

    @classmethod
    def _mk_emp(cls, user, dept, manager_user=None):
        emp = cls.env["hr.employee"].search([("user_id", "=", user.id)], limit=1)
        vals = {"name": user.name, "user_id": user.id, "department_id": dept.id, "tz": "UTC"}
        if manager_user:
            vals["leave_manager_id"] = manager_user.id
        if emp:
            emp.write(vals)
            return emp
        return cls.env["hr.employee"].create(vals)

    def as_user(self, user):
        """Môi trường chạy bằng quyền người dùng thật."""
        return self.env(user=user)

    def new_leave(self, emp, leave_type, d_from, d_to, **kw):
        vals = {
            "employee_id": emp.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": d_from,
            "request_date_to": d_to,
        }
        vals.update(kw)
        return self.env["hr.leave"].with_user(emp.user_id).create(vals)

    def leave_count(self):
        return self.env["hr.leave"].sudo().search_count([])


class HtaHttpCommon(HtaCommon, HttpCase):
    """HtaCommon + HttpCase: đăng nhập được bằng nv_a/nv_a, nv_b/nv_b, ql/ql, hr/hr."""

    def rpc(self, route, **params):
        resp = self.url_open(
            route,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": params}),
            headers={"Content-Type": "application/json"},
        )
        body = resp.json()
        return body.get("result", body)
