"""Kiểm thử HTA-18 — sổ đăng ký công cụ (T-FUNC-09, REQ-FUNC-01). Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_tool_registry
"""

from __future__ import annotations

import unittest

from ..application.tool_registry import ToolError, ToolRegistry
from ..domain.tool_schema import validate_arguments
from .fakes import FakeEnv, fake_context

DATES = {
    "type": "object",
    "properties": {
        "date_from": {"type": "string", "format": "date"},
        "date_to": {"type": "string", "format": "date"},
        "state": {"type": "string", "enum": ["confirm", "validate"]},
        "limit": {"type": "integer", "minimum": 1, "maximum": 10},
    },
    "required": ["date_from", "date_to"],
}
EMPTY = {"type": "object", "properties": {}}


def registry_with(**overrides):
    registry = ToolRegistry()
    options = {"name": "demo", "description": "Công cụ thử.", "schema": EMPTY} | overrides
    fn = options.pop("fn", lambda env, **kwargs: {"received": kwargs})
    registry.tool(**options)(fn)
    return registry


class TestDeclaration(unittest.TestCase):
    def test_decorated_function_is_declared_to_the_model(self):
        registry = ToolRegistry()

        @registry.tool(name="demo", description="Công cụ thử.", schema=DATES, requires_confirmation=True)
        def demo(env, date_from, date_to, state=None, limit=None):
            return {}

        [declaration] = registry.declarations(fake_context(FakeEnv()))
        self.assertEqual(declaration["name"], "demo")
        self.assertEqual(declaration["description"], "Công cụ thử.")
        self.assertEqual(declaration["parameters"]["required"], ["date_from", "date_to"])
        self.assertIs(declaration["parameters"]["additionalProperties"], False)
        self.assertTrue(registry.get("demo").requires_confirmation)
        self.assertIs(demo, registry.get("demo").fn)  # decorator trả lại nguyên hàm

    def test_declaration_is_a_copy(self):
        registry = registry_with(schema=DATES)
        registry.declarations(fake_context(FakeEnv()))[0]["parameters"]["properties"].clear()
        self.assertIn("date_from", registry.declarations(fake_context(FakeEnv()))[0]["parameters"]["properties"])

    def test_hidden_tool_is_not_declared(self):
        registry = registry_with(name="submit_leave_request", writes_data=True, expose_to_model=False)
        self.assertEqual(registry.declarations(fake_context(FakeEnv())), [])

    def test_group_tool_is_declared_only_to_that_group(self):
        registry = registry_with(group="hr.manager")
        self.assertEqual(registry.declarations(fake_context(FakeEnv())), [])
        self.assertEqual(len(registry.declarations(fake_context(FakeEnv(groups=["hr.manager"])))), 1)


class TestRegistrationRules(unittest.TestCase):
    """Khai báo sai phải hỏng ngay lúc nạp module, không đợi tới lúc người dùng hỏi."""

    def assertRejected(self, **overrides):
        with self.assertRaises(ValueError):
            registry_with(**overrides)

    def test_exact_dates_cannot_be_turned_off_for_requests(self):
        self.assertRejected(schema=DATES, exact_dates=False, requires_confirmation=True)
        self.assertRejected(schema=DATES, exact_dates=False, writes_data=True, expose_to_model=False)
        self.assertTrue(registry_with(schema=DATES).get("demo").exact_dates)  # quên khai thì vẫn kiểm tra chặt
        self.assertFalse(registry_with(schema=DATES, exact_dates=False).get("demo").exact_dates)

    def test_duplicate_name(self):
        registry = registry_with()
        with self.assertRaises(ValueError):
            registry.tool(name="demo", description="Trùng.", schema=EMPTY)(lambda env: {})

    def test_bad_name_or_missing_description(self):
        self.assertRejected(name="Tên Có Dấu")
        self.assertRejected(description="  ")

    def test_write_tool_exposed_to_model_must_need_confirmation(self):
        self.assertRejected(writes_data=True)
        registry_with(writes_data=True, requires_confirmation=True)

    def test_unsupported_schema_keyword(self):
        self.assertRejected(schema={"type": "object", "properties": {"a": {"type": "string", "pattern": "x"}}})
        self.assertRejected(schema={"type": "object", "properties": {"a": {"type": "date"}}})
        self.assertRejected(schema={"type": "object", "properties": {}, "required": ["a"]})

    def test_parameter_naming_another_person(self):
        # SDS 5.4.1: công cụ không nhận định danh nhân viên khác, nên không hỏi hộ được.
        for name in ("employee_id", "user_id", "employee_name"):
            self.assertRejected(schema={"type": "object", "properties": {name: {"type": "integer"}}})


class TestValidateArguments(unittest.TestCase):
    OK = {"date_from": "2026-12-28", "date_to": "2026-12-29"}

    def errors(self, **changes):
        return validate_arguments(DATES, self.OK | changes)

    def test_valid(self):
        self.assertEqual(self.errors(), [])
        self.assertEqual(self.errors(state="confirm", limit=10), [])

    def test_missing_and_unknown(self):
        self.assertEqual(len(validate_arguments(DATES, {})), 2)
        self.assertEqual(len(self.errors(employee_id=3)), 1)

    def test_wrong_values(self):
        for changes in ({"date_from": "28/12/2026"}, {"date_from": "2026-02-30"}, {"date_from": "20261228"},
                        {"date_from": 5}, {"state": "draft"}, {"limit": 0}, {"limit": 11}, {"limit": True},
                        {"limit": "3"}, {"limit": 2.5}):
            self.assertEqual(len(self.errors(**changes)), 1, changes)

    def test_array_items(self):
        schema = {"type": "object", "properties": {"ids": {"type": "array", "items": {"type": "integer"}}}}
        self.assertEqual(validate_arguments(schema, {"ids": [1, 2]}), [])
        self.assertEqual(len(validate_arguments(schema, {"ids": [1, "2"]})), 1)


class TestDispatch(unittest.TestCase):
    def assertCode(self, code, registry, name="demo", arguments=None, env=None, **kwargs):
        with self.assertRaises(ToolError) as ctx:
            registry.dispatch(fake_context(env or FakeEnv()), name, arguments or {}, **kwargs)
        self.assertEqual(ctx.exception.code, code)
        return ctx.exception

    def test_runs_with_the_callers_env(self):
        env = fake_context()
        seen = []
        registry = registry_with(fn=lambda env: seen.append(env) or {"ok": 1})
        self.assertEqual(registry.dispatch(env, "demo", {}), {"ok": 1})
        self.assertIs(seen[0], env)

    def test_null_optional_argument_is_dropped(self):
        registry = registry_with(schema=DATES)
        data = registry.dispatch(fake_context(FakeEnv()), "demo", TestValidateArguments.OK | {"state": None})
        self.assertNotIn("state", data["received"])

    def test_unknown_tool(self):
        self.assertCode("TOOL_NOT_ALLOWED", registry_with(), name="action_approve")

    def test_hidden_tool_only_runs_from_an_endpoint(self):
        registry = registry_with(name="submit_leave_request", writes_data=True, expose_to_model=False)
        self.assertCode("TOOL_NOT_ALLOWED", registry, name="submit_leave_request")
        registry.dispatch(fake_context(FakeEnv()), "submit_leave_request", {}, from_model=False)

    def test_group_is_checked_even_if_the_model_guesses_the_name(self):
        registry = registry_with(group="hr.manager")
        self.assertCode("TOOL_NOT_ALLOWED", registry)
        registry.dispatch(fake_context(FakeEnv(groups=["hr.manager"])), "demo", {})

    def test_invalid_arguments_do_not_reach_the_function(self):
        calls = []
        registry = registry_with(schema=DATES, fn=lambda env, **kw: calls.append(kw) or {})
        error = self.assertCode("INVALID_ARGUMENTS", registry, arguments={"date_from": "mai"})
        self.assertIn("date_to", error.detail)
        self.assertEqual(calls, [])

    def test_business_error_returned_by_the_tool(self):
        registry = registry_with(fn=lambda env: {"error": "NO_EMPLOYEE", "message": "Chưa gắn hồ sơ."})
        self.assertEqual(self.assertCode("NO_EMPLOYEE", registry).message, "Chưa gắn hồ sơ.")

    def test_crash_is_contained_and_rolled_back(self):
        env = FakeEnv()

        def crash(env):
            raise RuntimeError("hr.leave.type(999,)")

        with self.assertLogs("services.application.tool_registry", "ERROR"):
            error = self.assertCode("TOOL_FAILED", registry_with(fn=crash), env=env)
        self.assertNotIn("hr.leave", error.message or "")
        self.assertEqual(env.cr.rolled_back, 1)

    def test_concurrency_error_is_left_to_odoo(self):
        # Odoo tự chạy lại yêu cầu khi gặp lỗi tuần tự hóa; nuốt lỗi này là mất cơ chế đó.
        class SerializationFailure(Exception):
            pgcode = "40001"

        def crash(env):
            raise SerializationFailure()

        with self.assertRaises(SerializationFailure):
            registry_with(fn=crash).dispatch(fake_context(FakeEnv()), "demo", {})

    def test_result_must_follow_the_contract(self):
        cases = [
            {"fn": lambda env: [1, 2]},
            {"fn": lambda env: {"pending_action": {"kind": "create_leave"}}},  # chưa khai requires_confirmation
            {"fn": lambda env: {"pending_action": {"kind": "approve"}}, "requires_confirmation": True},
        ]
        for case in cases:
            with self.assertLogs("services.application.tool_registry", "ERROR"):
                self.assertCode("TOOL_FAILED", registry_with(**case))


if __name__ == "__main__":
    unittest.main()
