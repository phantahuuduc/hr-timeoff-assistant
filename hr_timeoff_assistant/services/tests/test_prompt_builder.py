"""Kiểm thử HTA-28 — lọc dữ liệu trước khi gửi cho AI (T-SEC-04). Python thuần, không cần Odoo.

Truy vết: HTA-28 → REQ-SEC-05, NFR-10 → SDS 5.5 → T-SEC-04.
Phần đối chiếu với bản ghi và tên trường thật của Odoo 19 ở ``tests/test_outbound_filter.py``.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_prompt_builder
"""

from __future__ import annotations

import json
import unittest
from collections import namedtuple
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from ..adapters.fake_llm import FakeLlmClient
from ..adapters.odoo_call_log import OdooCallLog
from ..application.orchestrator import Orchestrator
from ..application.prompt_builder import FORBIDDEN_KEYS, HIDDEN, forbidden_keys, sanitize
from ..application.tool_loop import ToolLoop
from ..application.tool_registry import ToolRegistry
from .fakes import FakeEnv, fake_context

SECRET = "GIA_TRI_BI_MAT"


def dump(value):
    return json.dumps(value, ensure_ascii=False, default=str)


class TestForbiddenKeys(unittest.TestCase):
    def test_every_group_named_by_the_requirement_is_covered(self):
        # NFR-10: họ tên đầy đủ, mã nhân viên, email, số căn cước, lương. Research mục 5 thêm số
        # điện thoại, tài khoản ngân hàng, lý do nghỉ.
        for key in ("employee_name", "full_name", "legal_name", "employee_id", "barcode", "employee_code",
                    "work_email", "private_email", "email", "identification_id", "passport_id", "ssnid",
                    "wage", "contract_wage", "salary", "mobile_phone", "work_phone", "private_phone",
                    "bank_account_ids", "primary_bank_account_id", "private_name", "notes"):
            self.assertIn(key, FORBIDDEN_KEYS)

    def test_every_key_is_dropped_at_every_depth(self):
        for key in sorted(FORBIDDEN_KEYS):
            with self.subTest(key=key):
                data = {key: SECRET, "days": 2, "rows": [{"days": 3, key: [7, SECRET]}], "a": {"b": ({key: SECRET},)}}
                self.assertEqual(sanitize(data), {"days": 2, "rows": [{"days": 3}], "a": {"b": [{}]}})

    def test_spelling_of_the_key_does_not_matter(self):
        for key in ("workEmail", "Work Email", "WORK_EMAIL", "work-email", "employee_id.name", "employee_id/name",
                    "leave.employee_id.work_email"):
            with self.subTest(key=key):
                self.assertEqual(sanitize({key: SECRET, "days": 1}), {"days": 1})

    def test_name_patterns_cover_keys_nobody_listed(self):
        for key in ("private_moi_them", "bank_name", "image_64", "avatar_url", "emergency_note", "manager_email",
                    "home_phone", "gross_wage", "user", "colleague_names", "first_approver", "direct_manager_name"):
            with self.subTest(key=key):
                self.assertNotIn(key, FORBIDDEN_KEYS)
                self.assertEqual(sanitize({key: SECRET}), {})

    def test_list_of_people_is_dropped_but_a_count_is_kept(self):
        for people in ([{"name": SECRET, "date_from": "2026-12-28"}], [SECRET], SECRET):
            self.assertEqual(sanitize({"colleagues": people, "absent_employees": people}), {})
        self.assertEqual(sanitize({"colleagues": 3, "absent_employees": 0}), {"colleagues": 3, "absent_employees": 0})

    def test_useful_keys_are_kept(self):
        # Đúng các khóa công cụ trả theo SDS 5.4.2 và HTA-63. Lọc nhầm ở đây là trợ lý trả lời sai.
        data = {
            "balances": [{"type": "Phép năm", "allocated": 12, "taken": 6.5, "pending": 1, "remaining": 5}],
            "leave_types": [{"name": "Phép năm", "unit": "ngày", "requires_allocation": True}],
            "holidays": [{"name": "Tết Dương lịch", "date_from": "2027-01-01", "date_to": "2027-01-01"}],
            "requests": [{"leave_id": 42, "leave_type": "Nghỉ ốm", "state": "Chờ duyệt", "number_of_days": 2}],
            "working_days": 3, "colleagues_off": 2, "department": "Kế toán", "waiting_days": 4,
            "draft_id": 17, "message": "Khoảng này có 1 ngày lễ.", "imaged": 1, "employee_count": 3, "none": None,
        }
        self.assertEqual(sanitize(data), data)


class TestAmbiguousName(unittest.TestCase):
    def test_name_in_a_record_about_a_person_is_dropped(self):
        for record in ({"id": 7, "name": "Lê Bí Mật", "work_email": "bm@hi5.vn"},
                       {"id": 7, "name": "Lê Bí Mật", "employee_id": 7},
                       {"id": 9, "name": "đi khám Bí Mật", "description": "Bí Mật", "private_name": "Bí Mật"}):
            with self.subTest(record=record):
                self.assertEqual(sanitize({"rows": [record]}), {"rows": [{"id": record["id"]}]})

    def test_name_of_a_neighbour_record_is_kept(self):
        data = {"rows": [{"name": "Phép năm"}, {"name": "Lê Bí Mật", "work_email": "x"}]}
        self.assertEqual(sanitize(data), {"rows": [{"name": "Phép năm"}, {}]})


class TestFreeText(unittest.TestCase):
    def test_identifiers_inside_text_are_hidden(self):
        for text in ("chi.le+hr@hi5.com.vn", "0912345678", "+84912345678", "84912345678", "0912 345 678",
                     "0912.345.678", "091-234-5678", "+84 912 345 678", "024 3825 1234", "001099012345",
                     "123456789", "19001234567890", "C1234567"):
            with self.subTest(text=text):
                self.assertEqual(sanitize({"message": f"Liên hệ {text}, cảm ơn."}),
                                 {"message": f"Liên hệ {HIDDEN}, cảm ơn."})

    def test_dates_numbers_and_plain_text_are_untouched(self):
        for text in ("2026-12-28", "28/12/2026", "28-12-2026", "2026-12-28 08:00:00", "08:00 2026-12-28",
                     "00:00 28-12-2026", "2026-12-28T01:00:00+07:00", "20261228", "2026-12-28 - 2026-12-30",
                     "12.5 ngày", "0,5 ngày", "0.3333333333333333", "Bộ luật 45/2019/QH14", "Điều 113 khoản 1",
                     "1.000.000.000", "Phép năm 2026-2027", "@all", "Nghỉ 01-02-2027 08-02-2027"):
            with self.subTest(text=text):
                self.assertEqual(sanitize(text), text)

    def test_text_used_as_a_key_is_hidden_too(self):
        self.assertEqual(sanitize({"chi@hi5.vn": 2}), {HIDDEN: 2})

    def test_long_text_is_filtered_quickly(self):
        # Biểu thức chính quy viết không khéo sẽ treo ở chuỗi dài không khớp.
        started = datetime.now()
        for text in ("a" * 200_000, "a." * 100_000, "1 " * 100_000, "a@" * 100_000, "a@b." * 50_000):
            sanitize(text)
        self.assertLess((datetime.now() - started).total_seconds(), 5)


class TestObjects(unittest.TestCase):
    """Đối tượng Python phải được lọc theo trường, không được đổi nguyên khối ra chữ."""

    def test_dataclass_and_namedtuple_are_filtered_by_field(self):
        @dataclass(frozen=True)
        class Row:
            employee_name: str
            days: int

        Pair = namedtuple("Pair", "work_email days")
        self.assertEqual(sanitize([Row(SECRET, 2), Pair(SECRET, 3)]), [{"days": 2}, {"days": 3}])

    def test_unknown_objects_are_hidden(self):
        class Record:
            def __repr__(self):
                return SECRET

        self.assertEqual(sanitize({"a": Record(), "b": b"\x89PNG", "c": {Record()}}),
                         {"a": HIDDEN, "b": HIDDEN, "c": [HIDDEN]})

    def test_plain_values_keep_their_type(self):
        data = {"a": 1, "b": 1.5, "c": True, "d": None, "e": date(2026, 12, 28), "f": Decimal("2.5")}
        self.assertEqual(sanitize(data), data)

    def test_input_is_not_changed(self):
        data = {"employee_name": SECRET, "rows": [{"wage": 1}]}
        sanitize(data)
        self.assertEqual(data, {"employee_name": SECRET, "rows": [{"wage": 1}]})


class TestConfiguredKeys(unittest.TestCase):
    def test_empty_setting_keeps_the_default_list(self):
        for extra in (None, "", "  ", ",,;\n"):
            self.assertEqual(forbidden_keys(extra), FORBIDDEN_KEYS)

    def test_setting_adds_keys_and_never_removes(self):
        keys = forbidden_keys("project_code, Mã Dự Án;clientName\nwage")
        self.assertEqual(keys - FORBIDDEN_KEYS, {"project_code", "mã_dự_án", "client_name"})
        self.assertLessEqual(FORBIDDEN_KEYS, keys)
        self.assertEqual(sanitize({"projectCode": 1, "client_name": 2, "wage": 3, "days": 4}, keys), {"days": 4})


class TestWholePrompt(unittest.TestCase):
    """T-SEC-04: soi MỌI thứ gửi cho mô hình trong một lượt hỏi, không chỉ kết quả của ``sanitize``."""

    def ask(self, result, *replies, **kwargs):
        registry = ToolRegistry()
        registry.tool("fake_tool", "Công cụ giả.", {"type": "object", "properties": {}})(lambda ctx: result)
        call = {"tool_call": {"name": "fake_tool", "arguments": {}, "call_id": "c1"}}
        self.env = FakeEnv()
        self.llm = FakeLlmClient(intents=lambda text: ("data_action", 0.95), replies=[call, *(replies or ["Xong."])])
        loop = ToolLoop(self.llm, registry, fake_context(self.env), OdooCallLog(self.env), **kwargs)
        return Orchestrator(self.llm, tools=loop).handle("Tôi còn mấy ngày phép?")

    def test_no_forbidden_key_or_value_reaches_the_model(self):
        secrets = {key: f"{SECRET}_{i}" for i, key in enumerate(sorted(FORBIDDEN_KEYS))}
        self.ask({**secrets, "remaining": 5, "rows": [{"remaining": 6, "deep": secrets}]})
        self.assertEqual([kind for kind, _ in self.llm.calls], ["classify", "generate", "generate"])
        self.assertNotIn(SECRET, dump(self.llm.calls))
        content = json.loads(self.llm.calls[-1][1]["messages"][-1]["content"])
        self.assertEqual(content, {"remaining": 5, "rows": [{"remaining": 6, "deep": {}}]})

    def test_raw_answer_is_filtered_the_same_way(self):
        again = {"tool_call": {"name": "fake_tool", "arguments": {}, "call_id": "c2"}}
        result = self.ask({"employee_name": SECRET, "project": SECRET, "remaining": 5}, again,
                          forbidden_keys=forbidden_keys("project"))
        self.assertIn("remaining: 5", result["answer"])
        self.assertNotIn(SECRET, result["answer"] + dump(self.llm.calls))

    def test_log_does_not_keep_the_result(self):
        self.ask({"employee_name": SECRET, "remaining": 5})
        self.assertNotIn(SECRET, dump(self.env.log.rows))


if __name__ == "__main__":
    unittest.main()
