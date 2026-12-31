"""Kiểm thử HTA-19: công cụ get_leave_balance trong Odoo 19 (T-FUNC-01, T-SEC-03).

Truy vết: HTA-19 → REQ-FUNC-02, REQ-SEC-01, DEC-07, NFR-05 → SDS 5.4.1, 5.4.2 → T-FUNC-01, T-SEC-03.

Gọi qua sổ công cụ thật (``services.application.tools.registry``) với ``ToolContext`` dựng từ
``env`` của nhân viên thường (``bootstrap.tool_context``), qua cổng ``OdooLeave`` thật, không ``sudo()``.
"""

from datetime import date

from odoo.tests import new_test_user, tagged

from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase


@tagged("post_install", "-at_install", "hta_leave_balance")
class TestGetLeaveBalanceTool(AssistantCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        today = date.today()
        year = today.year
        LeaveType = cls.env["hr.leave.type"]
        Allocation = cls.env["hr.leave.allocation"]
        Leave = cls.env["hr.leave"]

        cls.type_annual = LeaveType.create({
            "name": "HTA Phép năm chuẩn",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.type_comp = LeaveType.create({
            "name": "HTA Nghỉ bù",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.type_special = LeaveType.create({
            "name": "HTA Phép đặc biệt",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })

        # Phân bổ cho A: 12 phép năm, 3 nghỉ bù, 5 phép đặc biệt.
        for lt, days in ((cls.type_annual, 12), (cls.type_comp, 3), (cls.type_special, 5)):
            Allocation.create({
                "name": f"Cấp {lt.name} cho A",
                "employee_id": cls.employee_a.id,
                "holiday_status_id": lt.id,
                "number_of_days": days,
                "date_from": date(year, 1, 1),
            })

        # Phân bổ cho B: 7 phép năm, 1 nghỉ bù.
        for lt, days in ((cls.type_annual, 7), (cls.type_comp, 1)):
            Allocation.create({
                "name": f"Cấp {lt.name} cho B",
                "employee_id": cls.employee_b.id,
                "holiday_status_id": lt.id,
                "number_of_days": days,
                "date_from": date(year, 1, 1),
            })

        # Đơn của A: 1 đơn nghỉ phép năm đã duyệt (thứ Hai–thứ Ba đầu tháng 1 năm nay), 1 đơn chờ duyệt.
        jan_first = date(year, 1, 1)
        monday_offset = (7 - jan_first.weekday()) % 7
        d1 = date(year, 1, 1 + monday_offset)
        d2 = date(year, 1, d1.day + 1)
        approved = Leave.create({
            "name": "HTA đơn đã duyệt",
            "employee_id": cls.employee_a.id,
            "holiday_status_id": cls.type_annual.id,
            "request_date_from": d1,
            "request_date_to": d2,
        })
        if approved.state != "validate":
            approved.action_approve()

        d3 = date(year, 1, d1.day + 7)
        Leave.create({
            "name": "HTA đơn chờ duyệt",
            "employee_id": cls.employee_a.id,
            "holiday_status_id": cls.type_annual.id,
            "request_date_from": d3,
            "request_date_to": d3,
        })

    def _call(self, user, **arguments):
        return registry.dispatch(tool_context(self.env(user=user)), "get_leave_balance", arguments)

    def _odoo_expected(self, employee, on_date):
        types = self.env["hr.leave.type"].search([("requires_allocation", "=", True)])
        data = types.get_allocation_data(employee, on_date).get(employee, [])
        return {
            name: (
                info["max_leaves"],
                info["leaves_taken"],
                info["leaves_requested"],
                info["virtual_remaining_leaves"],
            )
            for name, info, *_ in data
            if info["max_leaves"]
        }

    def test_offered_to_employee_and_rejects_foreign_ids(self):
        """T-SEC-03: không có employee_id/user_id trong schema và từ chối khi mô hình truyền vào."""
        ctx = tool_context(self.env(user=self.user_a))
        names = [d["name"] for d in registry.declarations(ctx)]
        self.assertIn("get_leave_balance", names)
        for bad_args in ({"employee_id": self.employee_b.id}, {"user_id": self.user_b.id}):
            with self.subTest(args=bad_args), self.assertRaises(ToolError) as err:
                self._call(self.user_a, **bad_args)
            self.assertEqual(err.exception.code, "INVALID_ARGUMENTS")

    def test_user_without_employee_raises_no_employee(self):
        lonely = new_test_user(self.env, login="hta_balance_no_emp", groups="base.group_user")
        with self.assertRaises(ToolError) as err:
            self._call(lonely)
        self.assertEqual(err.exception.code, "NO_EMPLOYEE")

    def test_matches_get_allocation_data(self):
        """T-FUNC-01: đối chiếu khớp 100% với get_allocation_data cho nhân viên A, B và các bộ lọc."""
        today = date.today()
        cases = [
            (self.user_a, self.employee_a, None, today),
            (self.user_a, self.employee_a, "HTA Phép năm chuẩn", today),
            (self.user_a, self.employee_a, "hta nghỉ bù", today),
            (self.user_a, self.employee_a, "đặc biệt", today),
            (self.user_a, self.employee_a, "HTA", today),
            (self.user_b, self.employee_b, None, today),
            (self.user_b, self.employee_b, "HTA Phép năm chuẩn", today),
            (self.user_b, self.employee_b, "Nghỉ bù", today),
            (self.user_b, self.employee_b, "đặc biệt", today),
            (self.user_b, self.employee_b, "HTA", today),
        ]
        for user, employee, filter_name, on_date in cases:
            expected_all = self._odoo_expected(employee, on_date)
            args = {"leave_type_name": filter_name} if filter_name else {}
            out = self._call(user, **args)
            query = (filter_name or "").strip().casefold()
            expected = {
                name: vals for name, vals in expected_all.items()
                if not query or query in name.casefold()
            }
            actual = {
                b["name"]: (b["allocated"], b["taken"], b["pending"], b["remaining"])
                for b in out["balances"]
            }
            with self.subTest(user=user.login, filter=filter_name):
                self.assertEqual(actual, expected)
                for b in out["balances"]:
                    self.assertEqual(b["unit"], "ngày")

        # Kiểm tra cụ thể user_a có cả phần đã dùng và đang chờ duyệt, không lẫn với user_b.
        out_a = self._call(self.user_a, leave_type_name="HTA Phép năm chuẩn")["balances"][0]
        self.assertEqual(out_a["allocated"], 12.0)
        self.assertGreater(out_a["taken"], 0)
        self.assertGreater(out_a["pending"], 0)
        self.assertEqual(out_a["remaining"], out_a["allocated"] - out_a["taken"] - out_a["pending"])
        self.assertEqual(out_a["unit"], "ngày")

        out_b = self._call(self.user_b, leave_type_name="HTA Phép năm chuẩn")["balances"][0]
        self.assertEqual(
            (out_b["allocated"], out_b["taken"], out_b["pending"], out_b["remaining"], out_b["unit"]),
            (7.0, 0.0, 0.0, 7.0, "ngày"),
        )

    def test_next_year_follows_the_allocations(self):  # HTA-72
        """Chưa cấp phép năm sau thì nói rõ là phần mang sang; cấp rồi thì có số mới và hết câu đó."""
        next_year = date.today().year + 1
        ask = {"on_date": f"{next_year}-01-01", "leave_type_name": "HTA Phép năm chuẩn"}
        before = self._call(self.user_a, **ask)
        self.assertIn(f"của năm {next_year}", before["explanations"][0])
        # Cấp cho B thì câu trả lời cho A không đổi.
        for employee, days in ((self.employee_b, 7), (self.employee_a, 12)):
            self.assertIn("explanations", self._call(self.user_a, **ask))
            self.env["hr.leave.allocation"].create({
                "name": "Cấp phép năm mới", "employee_id": employee.id, "holiday_status_id": self.type_annual.id,
                "number_of_days": days, "date_from": date(next_year, 1, 1)})
        after = self._call(self.user_a, **ask)
        self.assertNotIn("explanations", after)
        self.assertEqual(after["balances"][0]["allocated"], before["balances"][0]["allocated"] + 12)
        self.assertEqual(after["balances"][0]["allocated"],
                         self._odoo_expected(self.employee_a, date(next_year, 1, 1))["HTA Phép năm chuẩn"][0])

    def test_hourly_leave_type_returns_hour_unit(self):
        """REQ-FUNC-02: loại phép tính theo giờ phải trả đơn vị 'giờ' thay vì 'ngày'."""
        type_hour = self.env["hr.leave.type"].create({
            "name": "HTA Nghỉ bù theo giờ",
            "request_unit": "hour",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        self.env["hr.leave.allocation"].create({
            "name": "Cấp nghỉ bù giờ cho A",
            "employee_id": self.employee_a.id,
            "holiday_status_id": type_hour.id,
            "number_of_days": 2,
            "date_from": date(date.today().year, 1, 1),
        })
        out = self._call(self.user_a, leave_type_name="HTA Nghỉ bù theo giờ")["balances"]
        self.assertEqual(len(out), 1)
        row = out[0]
        expected_info = type_hour.get_allocation_data(self.employee_a, date.today())[self.employee_a][0][1]
        self.assertEqual(row["unit"], "giờ")
        self.assertEqual(row["allocated"], expected_info["max_leaves"])
        self.assertEqual(row["remaining"], expected_info["virtual_remaining_leaves"])
