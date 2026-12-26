"""Kiểm thử HTA-29 — nhật ký không chứa định danh (T-SEC-05, REQ-SEC-04, BR-11). Python thuần.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_log_masking
"""

from __future__ import annotations

import json
import unittest

from ..adapters.odoo_call_log import OdooCallLog
from ..application.error_log import describe_error
from ..application.tool_loop import mask_arguments
from ..application.tool_registry import ToolError, ToolRegistry
from .fakes import FakeEnv, fake_context
from .test_tool_loop import LoopCase, call

SECRET = "Trần Thị Bí Mật"
PHONE = "0912345678"
SCHEMA = {
    "type": "object",
    "properties": {
        "day": {"type": "string", "format": "date"},
        "state": {"type": "string", "enum": ["confirm", "Chờ duyệt"]},
        "reason": {"type": "string"},
        "limit": {"type": "integer", "minimum": 1, "maximum": 50},
        "leave_id": {"type": "integer"},
        "half_day": {"type": "boolean"},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
}


def dump(value):
    return json.dumps(value, ensure_ascii=False)


class TestMaskArguments(unittest.TestCase):
    def setUp(self):
        registry = ToolRegistry()
        registry.tool("demo", "Thử.", SCHEMA)(lambda ctx: {})
        self.spec = registry.get("demo")

    def masked(self, **arguments):
        return mask_arguments(self.spec, arguments)

    def test_values_needed_to_trace_an_incident_are_kept(self):
        kept = {"day": "2026-12-28", "state": "Chờ duyệt", "limit": 5, "leave_id": 1234, "half_day": True}
        self.assertEqual(self.masked(**kept), kept)

    def test_everything_else_is_masked(self):
        cases = {
            "chữ tự do": {"reason": f"{SECRET} {PHONE}"},
            "một từ cũng là chữ tự do": {"reason": "ung_thu"},
            "ngày sinh trong ô chữ tự do": {"reason": "1999-09-09"},
            "số điện thoại viết ở ô ngày": {"day": "0912-34567"},
            "ngày không có thật": {"day": "2026-02-31"},
            "số điện thoại ở ô số": {"leave_id": 912345678},
            "số âm lớn": {"leave_id": -912345678},
            "số ngoài khoảng khai báo": {"limit": 1990},
            "sai kiểu": {"day": 20261228, "half_day": 1, "leave_id": True},
            "ngoài danh sách chọn": {"state": SECRET},
            "danh sách": {"tags": [SECRET]},
        }
        for name, arguments in cases.items():
            with self.subTest(name):
                self.assertEqual(self.masked(**arguments), dict.fromkeys(arguments, "***"))

    def test_undeclared_and_null_arguments_are_dropped(self):
        self.assertEqual(self.masked(ghi_chu=SECRET, reason=None), {})
        self.assertEqual(mask_arguments(None, {"reason": SECRET}), {})


class TestToolNames(LoopCase):
    def test_made_up_name_that_looks_like_a_tool_is_not_stored(self):
        # Tên đúng khuôn (chữ thường, gạch dưới) vẫn là chữ mô hình tự nghĩ ra.
        for name in ("tran_thi_bi_mat", "goi_0912345678"):
            with self.subTest(name):
                self.env = FakeEnv()
                result = self.run_loop("abc", call(name, reason=SECRET))
                self.assertEqual(self.tool_logs()[0]["operation"], "unknown_tool")
                self.assertEqual(self.tool_logs()[0]["error_code"], "TOOL_NOT_ALLOWED")
                self.assertNotIn(name, dump([self.env.log.rows, result["tool_calls"]]))

    def test_refused_tool_keeps_its_name(self):
        # Công cụ có thật nhưng mô hình không được gọi: quản trị cần thấy tên để truy vết.
        self.run_loop("Gửi luôn đi", call("submit_leave_request"))
        self.assertEqual(self.tool_logs()[0]["operation"], "submit_leave_request")


class TestLogGate(unittest.TestCase):
    """Chốt cuối ở ``OdooCallLog``: nơi gọi quên che thì chữ tự do vẫn không vào nhật ký."""

    def record(self, **values):
        env = FakeEnv()
        OdooCallLog(env).record("tool", values.pop("operation", "submit_leave_request"), **values)
        return env.log.rows[0]

    def test_free_text_is_masked_even_if_the_caller_forgot(self):
        row = self.record(arguments={"reason": f"{SECRET} đi khám", "phone": PHONE, "id_number": 1099012345,
                                     "extra": {"name": SECRET}, "names": [SECRET],
                                     "leave_id": 42, "date_from": "2026-12-28", "state": "confirm", "note": None})
        self.assertEqual(row["arguments"], {
            "reason": "***", "phone": "***", "id_number": "***", "extra": "***", "names": "***",
            "leave_id": 42, "date_from": "2026-12-28", "state": "confirm", "note": None})

    def test_error_code_is_a_code_not_a_sentence(self):
        self.assertEqual(self.record(error_code="TOOL_FAILED")["error_code"], "TOOL_FAILED")
        row = self.record(error_code=f"Không tìm thấy {SECRET}")
        self.assertEqual((row["error_code"], row["success"]), ("UNKNOWN_ERROR", False))


class TestServerLog(unittest.TestCase):
    def crash(self):
        try:
            raise ValueError(f"Failing row contains ({SECRET})")
        except ValueError as exc:
            raise RuntimeError(f"Không lưu được {PHONE}") from exc

    def test_error_keeps_type_and_place_but_not_the_message(self):
        try:
            self.crash()
        except RuntimeError as exc:
            text = describe_error(exc)
        for needed in ("RuntimeError", "ValueError", "test_log_masking.py", "in crash"):
            self.assertIn(needed, text)
        # Dòng mã nguồn có chữ {SECRET}, không có giá trị của nó.
        for leaked in (SECRET, PHONE):
            self.assertNotIn(leaked, text)

    def test_circular_causes_do_not_hang(self):
        first, second = ValueError(SECRET), KeyError(SECRET)
        first.__cause__, second.__cause__ = second, first
        self.assertEqual(describe_error(first).count("ValueError"), 1)

    def test_tool_crash_does_not_write_personal_data_to_the_server_log(self):
        registry = ToolRegistry()

        @registry.tool("demo", "Thử.", {"type": "object", "properties": {}})
        def broken(ctx):
            raise RuntimeError(f"Bạn {SECRET} không có quyền")

        with self.assertLogs("services.application.tool_registry", "ERROR") as logs, self.assertRaises(ToolError):
            registry.dispatch(fake_context(FakeEnv()), "demo")
        self.assertIn("RuntimeError", logs.output[0])
        self.assertIn("in broken", logs.output[0])
        self.assertNotIn(SECRET, logs.output[0])


if __name__ == "__main__":
    unittest.main()
