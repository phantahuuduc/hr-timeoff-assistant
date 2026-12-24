"""Kiểm thử HTA-28 trong Odoo thật — dữ liệu nhân sự không lọt vào prompt (T-SEC-04, REQ-SEC-05).

Logic thuần đã test ở ``services/tests/test_prompt_builder.py``. Ở đây kiểm những gì cần Odoo: danh
sách khóa cấm khớp tên trường của Odoo 19, bản ghi thật đọc ra được lọc sạch, và khóa khai thêm
trong cấu hình có hiệu lực qua ``chat/send``.
"""
import json
import re
from unittest.mock import patch

from odoo.tests import HttpCase, new_test_user, tagged

from ..controllers import chat_controller
from ..controllers.chat_controller import PARAM_FORBIDDEN_KEYS, ChatController
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.prompt_builder import ODOO_PRIVATE_FIELDS, sanitize
from ..services.application.tool_registry import ToolRegistry
from .common import AssistantCase

SECRET = "BIMAT"
NO_PARAMS = {"type": "object", "properties": {}}

# Trường Odoo giới hạn cho nhóm nhân sự nhưng không mô tả con người: hoạt động, theo dõi, cờ kỹ
# thuật, phiên bản hồ sơ, tiền tệ. Thêm vào đây thì ghi rõ vì sao gửi ra ngoài được.
NOT_PERSONAL = re.compile(
    r"activity_.*|my_activity_.*|message_.*|has_message|is_.*|versions?_.*|date_(?:version|start|end)"
    r"|current_.*|last_modified_.*|company_country_.*|currency_id|lang|category_ids|active_employee"
    r"|allowed_country_state_ids|birthday_public_display|distance_home_work_unit|related_partners_count"
    r"|work_permit_scheduled_activity|allocations?_count|leave_date_from")


def dump(value):
    return json.dumps(value, ensure_ascii=False, default=str)


@tagged("post_install", "-at_install", "hta_privacy")
class TestOdooFields(AssistantCase):

    def test_every_listed_field_exists_in_odoo_19(self):
        known = set()
        for model in ("hr.employee", "hr.employee.public", "hr.leave"):
            known |= set(self.env[model]._fields)
        self.assertEqual(sorted(ODOO_PRIVATE_FIELDS - known), [], "Tên trường không có trong Odoo 19")

    def test_every_field_odoo_restricts_to_hr_is_filtered(self):
        """Odoo đã đánh dấu trường riêng tư bằng ``groups``. Bộ lọc không được bỏ sót trường nào."""
        fields = self.env["hr.employee"]._fields
        restricted = {
            name for name, field in fields.items()
            # Chỉ xét trường của module mình phụ thuộc: máy cài thêm hr_skills… không làm test đỏ.
            if field.groups and set(field._modules) & {"hr", "hr_holidays"} and not NOT_PERSONAL.fullmatch(name)
        }
        self.assertGreater(len(restricted), 40)
        self.assertEqual(sorted(sanitize(dict.fromkeys(restricted, 1))), [], "Trường riêng tư chưa được lọc")


@tagged("post_install", "-at_install", "hta_privacy")
class TestRealRecords(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee_a.write({
            "name": f"Nguyễn {SECRET} Tên", "legal_name": f"{SECRET} pháp lý", "barcode": f"{SECRET}001",
            "pin": "7391", "work_email": f"{SECRET}@hi5.vn", "mobile_phone": "0912345678",
            "private_email": f"{SECRET}@rieng.vn", "private_street": f"{SECRET} Lê Lợi",
            "identification_id": "001099012345", "ssnid": f"{SECRET}-SSN", "passport_id": "C1234567",
            "wage": 98765432, "birthday": "1999-09-09", "emergency_contact": f"{SECRET} người thân",
            "additional_note": f"{SECRET} ghi chú",
        })
        cls.leave = cls.env["hr.leave"].create({
            "name": f"đi khám {SECRET}", "employee_id": cls.employee_a.id, "holiday_status_id": cls.leave_type.id,
            "request_date_from": "2027-03-01", "request_date_to": "2027-03-01",
        })

    def assertClean(self, value):
        text = dump(value)
        for secret in (SECRET, "7391", "0912345678", "001099012345", "C1234567", "98765432", "1999-09-09"):
            self.assertNotIn(secret, text)

    def readable(self, record):
        """Mọi trường đọc được, trừ ảnh và trường kỹ thuật của mail."""
        names = [n for n, f in record._fields.items() if f.type != "binary" and not n.startswith("message_")]
        return record.read(names)

    def test_full_employee_record(self):
        rows = self.readable(self.employee_a)
        self.assertIn(SECRET, dump(rows))  # chắc chắn dữ liệu thử có bí mật để mà lọc
        self.assertClean(sanitize({"rows": rows}))

    def test_public_employee_record_read_by_a_colleague(self):
        rows = self.readable(self.env["hr.employee.public"].with_user(self.user_b).browse(self.employee_a.id))
        self.assertIn(SECRET, dump(rows))
        self.assertClean(sanitize(rows))

    def test_leave_keeps_dates_and_type_but_not_who_or_why(self):
        rows = self.readable(self.leave)
        self.assertIn(f"đi khám {SECRET}", dump(rows))
        clean = sanitize(rows)
        self.assertClean(clean)
        self.assertEqual(clean[0]["holiday_status_id"][1], self.leave_type.name)
        self.assertEqual((clean[0]["state"], clean[0]["number_of_days"]), ("confirm", 1))
        self.assertEqual(str(clean[0]["request_date_from"]), "2027-03-01")

    def test_recordset_returned_by_mistake_is_hidden(self):
        self.assertClean(sanitize({"rows": self.employee_a, "leave": self.leave}))
        self.assertNotIn("hr.employee", dump(sanitize({"rows": self.employee_a})))


@tagged("post_install", "-at_install", "hta_privacy")
class TestPromptOverHttp(HttpCase):

    def setUp(self):
        super().setUp()
        self.user = new_test_user(self.env, login="hta_privacy_a", groups="base.group_user", tz="Asia/Ho_Chi_Minh")
        self.env["hr.employee"].create({
            "name": f"Nguyễn {SECRET}", "user_id": self.user.id, "work_email": f"{SECRET}@hi5.vn"})
        registry = ToolRegistry()

        @registry.tool("get_leave_balance", "Số dư phép.", NO_PARAMS)
        def balance(ctx):
            # Công cụ viết ẩu: trả cả hồ sơ người hỏi kèm số dư.
            return {"remaining": 5, "ma_du_an": "DUAN42",
                    "owner": ctx.session.env.user.employee_id.read(["name", "work_email", "department_id"])}

        # Không dùng patch.stopall() trong HttpCase (AGENTS.md 9.6).
        for patcher in (patch.object(chat_controller, "registry", registry),
                        patch.object(ChatController, "_llm_client", lambda controller, env: self.llm)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def prompt(self):
        self.llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=[
            {"tool_call": {"name": "get_leave_balance", "arguments": {}, "call_id": "c1"}}, "Còn 5 ngày."])
        self.authenticate("hta_privacy_a", "hta_privacy_a")
        body = self.url_open(
            "/hr_timeoff_assistant/chat/send",
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"message": "Còn mấy ngày phép?"}}),
            headers={"Content-Type": "application/json"},
        ).json()
        self.assertEqual(body["result"]["data"]["answer"], "Còn 5 ngày.")
        return dump(self.llm.calls)

    def test_profile_of_the_asker_does_not_reach_the_model(self):
        prompt = self.prompt()
        self.assertNotIn(SECRET, prompt)
        self.assertIn('\\"remaining\\": 5', prompt)
        self.assertIn("DUAN42", prompt)  # chưa khai thì chưa cấm, đối chứng cho ca dưới

    def test_key_added_in_settings_is_filtered(self):
        self.env["ir.config_parameter"].sudo().set_param(PARAM_FORBIDDEN_KEYS, "ma_du_an")
        prompt = self.prompt()
        self.assertNotIn("DUAN42", prompt)
        self.assertNotIn(SECRET, prompt)  # khai thêm khóa không làm mất danh sách mặc định
        self.assertIn('\\"remaining\\": 5', prompt)
