"""Kiểm thử HTA-19: công cụ get_leave_balance trong Odoo 19 (T-FUNC-01, T-SEC-03).

Truy vết: HTA-19 → REQ-FUNC-02, REQ-SEC-01, DEC-07, NFR-05 → SDS 5.4.1, 5.4.2 → T-FUNC-01, T-SEC-03.

Gọi qua sổ công cụ thật (``services.application.tools.registry``) với ``ToolContext`` dựng từ
``env`` của nhân viên thường (``bootstrap.tool_context``), qua cổng ``OdooLeave`` thật, không ``sudo()``.
"""

import logging
from datetime import date, timedelta

from odoo.tests import new_test_user, tagged

from ..services.application.tool_registry import ToolError
from ..services.application.tools import registry
from ..services.bootstrap import tool_context
from .common import AssistantCase

_logger = logging.getLogger(__name__)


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


@tagged("post_install", "-at_install", "hta_leave_balance")
class TestBalance30CasesMatchTimeOff(AssistantCase):
    """HTA-84: đối chiếu 30 trường hợp khác nhau giữa get_leave_balance và màn hình Time Off (NFR-05, T-FUNC-01)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = date.today()
        cls.alloc_start = date(cls.today.year - 1, 1, 1)
        # Tháng 6 và tháng 7 không có ngày lễ Việt Nam, tránh lệch số ngày làm việc.
        june_first = date(cls.today.year, 6, 1)
        cls.base_mon = june_first + timedelta(days=(7 - june_first.weekday()) % 7)

        LeaveType = cls.env["hr.leave.type"]
        cls.lt_day = LeaveType.create({
            "name": "HTA84 Phép năm (ngày)",
            "request_unit": "day",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.lt_half = LeaveType.create({
            "name": "HTA84 Phép nửa ngày",
            "request_unit": "half_day",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.lt_hour = LeaveType.create({
            "name": "HTA84 Nghỉ bù (giờ)",
            "request_unit": "hour",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.lt_both = LeaveType.create({
            "name": "HTA84 Phép hai cấp",
            "request_unit": "day",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "both",
        })
        cls.lt_exp = LeaveType.create({
            "name": "HTA84 Phép có hạn",
            "request_unit": "day",
            "requires_allocation": True,
            "allocation_validation_type": "no_validation",
            "leave_validation_type": "hr",
        })
        cls.lt_alloc_hr = LeaveType.create({
            "name": "HTA84 Phép chờ duyệt cấp",
            "request_unit": "day",
            "requires_allocation": True,
            "allocation_validation_type": "hr",
            "leave_validation_type": "hr",
        })

        cls.mgr_user = new_test_user(
            cls.env,
            login="hta84_mgr",
            groups="base.group_user,hr_holidays.group_hr_holidays_responsible",
        )
        cls.emps = {}
        cls.users = {}
        for idx in range(1, 7):
            key = f"nv_{idx:02d}"
            user = new_test_user(cls.env, login=f"hta84_{key}", groups="base.group_user")
            emp = cls.env["hr.employee"].create({
                "name": f"Nhân viên HTA84 {idx:02d}",
                "user_id": user.id,
                "leave_manager_id": cls.mgr_user.id,
            })
            cls.users[key] = user
            cls.emps[key] = emp

    def _alloc(self, emp_key, lt, days, *, date_from=None, date_to=False, approve=True):
        alloc = self.env["hr.leave.allocation"].create({
            "name": f"Cấp {lt.name} cho {emp_key}",
            "employee_id": self.emps[emp_key].id,
            "holiday_status_id": lt.id,
            "number_of_days": days,
            "date_from": date_from or self.alloc_start,
            "date_to": date_to,
        })
        if approve and alloc.state != "validate":
            alloc.action_approve()
        return alloc

    def _leave(self, emp_key, lt, d_from, d_to, *, state="confirm", **extra):
        vals = {
            "name": f"Đơn {emp_key} {lt.name}",
            "employee_id": self.emps[emp_key].id,
            "holiday_status_id": lt.id,
            "request_date_from": d_from,
            "request_date_to": d_to,
            **extra,
        }
        lv = self.env["hr.leave"].create(vals)
        if state == "validate1" and lv.state == "confirm":
            lv.with_user(self.mgr_user).action_approve()
            self.assertEqual(lv.state, "validate1")
        elif state == "validate":
            while lv.state != "validate":
                lv.action_approve()
        elif state == "refuse":
            lv.action_refuse()
        return lv

    def _day(self, week_offset, day_offset=0):
        return self.base_mon + timedelta(weeks=week_offset, days=day_offset)

    def _assistant_rows(self, emp_key, filter_name=None):
        args = {"leave_type_name": filter_name} if filter_name else {}
        out = registry.dispatch(tool_context(self.env(user=self.users[emp_key])), "get_leave_balance", args)
        return out["balances"]

    def _timeoff_screen_rows(self, emp_key, filter_name=None):
        """Đọc đúng dữ liệu màn hình Time Off bằng RPC ``get_allocation_data_request`` của Odoo 19."""
        user = self.users[emp_key]
        raw = (
            self.env["hr.leave.type"]
            .with_user(user)
            .with_context(allowed_company_ids=user.company_ids.ids)
            .get_allocation_data_request(target_date=self.today)
        )
        query = (filter_name or "").strip().casefold()
        rows = []
        for name, info, *_ in raw:
            if query and query not in name.casefold():
                continue
            rows.append({
                "name": name,
                "allocated": float(info["max_leaves"]),
                "taken": float(info["leaves_taken"]),
                "pending": float(info["leaves_requested"]),
                "remaining": float(info["virtual_remaining_leaves"]),
                "unit": "giờ" if info["request_unit"] == "hour" else "ngày",
            })
        return rows

    @staticmethod
    def _fmt(rows):
        if not rows:
            return "(trống)"
        return "; ".join(
            f"{r['name']}: cap={r['allocated']:g}, dung={r['taken']:g}, "
            f"cho={r['pending']:g}, con={r['remaining']:g} {r['unit']}"
            for r in rows
        )

    def test_30_distinct_cases_match_timeoff_screen(self):
        """HTA-84: 30 trường hợp khác nhau (nhiều nhân viên, loại phép, đã duyệt, chờ duyệt, hết hạn) khớp 100%."""
        checked = []

        def verify(code, emp_key, desc, filter_name=None):
            got = self._assistant_rows(emp_key, filter_name=filter_name)
            expected = self._timeoff_screen_rows(emp_key, filter_name=filter_name)
            with self.subTest(case=code, emp=emp_key, desc=desc):
                self.assertEqual(got, expected, f"{code} ({desc}) lệch màn hình Time Off")
            checked.append(code)
            _logger.info(
                "HTA-84_ROW | %s | %s | %s | %s | %s | KHỚP",
                code, emp_key, desc, self._fmt(got), self._fmt(expected),
            )
            return got

        # --- nv_01: ngày, nửa ngày, giờ, hai cấp, từ chối (B-01 → B-10) ---
        self._alloc("nv_01", self.lt_day, 12)
        verify("B-01", "nv_01", "Phép năm mới cấp 12 ngày, chưa nghỉ", self.lt_day.name)

        self._leave("nv_01", self.lt_day, self._day(0, 0), self._day(0, 1), state="validate")
        verify("B-02", "nv_01", "Phép năm sau khi duyệt 1 đơn 2 ngày", self.lt_day.name)

        self._leave("nv_01", self.lt_day, self._day(1, 0), self._day(1, 0), state="confirm")
        verify("B-03", "nv_01", "Phép năm thêm 1 đơn chờ duyệt 1 ngày", self.lt_day.name)

        self._leave("nv_01", self.lt_day, self._day(2, 0), self._day(2, 2), state="refuse")
        verify("B-04", "nv_01", "Phép năm có thêm đơn 3 ngày bị từ chối (không trừ)", self.lt_day.name)

        self._alloc("nv_01", self.lt_half, 5)
        self._leave(
            "nv_01", self.lt_half, self._day(3, 0), self._day(3, 0),
            state="validate", request_unit_half=True,
            request_date_from_period="am", request_date_to_period="am",
        )
        rows = verify("B-05", "nv_01", "Phép nửa ngày cấp 5 ngày, duyệt 0.5 ngày sáng", self.lt_half.name)
        self.assertEqual((rows[0]["taken"], rows[0]["remaining"]), (0.5, 4.5))

        self._leave(
            "nv_01", self.lt_half, self._day(3, 1), self._day(3, 1),
            state="confirm", request_unit_half=True,
            request_date_from_period="pm", request_date_to_period="pm",
        )
        rows = verify("B-06", "nv_01", "Phép nửa ngày thêm 0.5 ngày chiều chờ duyệt", self.lt_half.name)
        self.assertEqual((rows[0]["taken"], rows[0]["pending"], rows[0]["remaining"]), (0.5, 0.5, 4.0))

        self._alloc("nv_01", self.lt_hour, 2)
        rows = verify("B-07", "nv_01", "Nghỉ bù theo giờ mới cấp 16 giờ", self.lt_hour.name)
        self.assertEqual(rows[0]["unit"], "giờ")

        self._leave(
            "nv_01", self.lt_hour, self._day(4, 0), self._day(4, 0),
            state="validate", request_unit_hours=True, request_hour_from=8.0, request_hour_to=10.0,
        )
        verify("B-08", "nv_01", "Nghỉ bù theo giờ đã duyệt 2 giờ", self.lt_hour.name)

        self._leave(
            "nv_01", self.lt_hour, self._day(4, 1), self._day(4, 1),
            state="confirm", request_unit_hours=True, request_hour_from=13.0, request_hour_to=16.0,
        )
        verify("B-09", "nv_01", "Nghỉ bù theo giờ thêm 3 giờ chờ duyệt", self.lt_hour.name)

        self._alloc("nv_01", self.lt_both, 6)
        self._leave("nv_01", self.lt_both, self._day(5, 0), self._day(5, 1), state="validate1")
        verify("B-10", "nv_01", "Phép hai cấp có đơn 2 ngày đã qua cấp 1 (validate1)", self.lt_both.name)

        # --- nv_02: dùng hết phép, hết hạn, chưa tới hạn, cộng dồn (B-11 → B-15) ---
        self._alloc("nv_02", self.lt_day, 10)
        self._leave("nv_02", self.lt_day, self._day(0, 0), self._day(0, 4), state="validate")
        self._leave("nv_02", self.lt_day, self._day(1, 0), self._day(1, 4), state="validate")
        rows = verify("B-11", "nv_02", "Phép năm dùng hết 10/10 ngày (còn 0)", self.lt_day.name)
        self.assertEqual(rows[0]["remaining"], 0.0)

        self._alloc(
            "nv_02", self.lt_exp, 5,
            date_from=self.today - timedelta(days=60),
            date_to=self.today - timedelta(days=1),
        )
        rows = verify("B-12", "nv_02", "Phân bổ 5 ngày đã hết hạn hôm qua (không tính)", self.lt_exp.name)
        self.assertEqual(rows, [])

        self._alloc("nv_02", self.lt_exp, 4, date_from=self.today - timedelta(days=10), date_to=False)
        rows = verify("B-13", "nv_02", "Cùng loại có 1 phân bổ hết hạn + 1 phân bổ 4 ngày còn hạn", self.lt_exp.name)
        self.assertEqual(rows[0]["allocated"], 4.0)

        self._alloc(
            "nv_02", self.lt_exp, 3,
            date_from=self.today + timedelta(days=30),
            date_to=self.today + timedelta(days=180),
        )
        rows = verify("B-14", "nv_02", "Thêm phân bổ 3 ngày chưa tới ngày hiệu lực (chỉ tính 4)", self.lt_exp.name)
        self.assertEqual(rows[0]["allocated"], 4.0)

        self._alloc("nv_02", self.lt_day, 4)
        rows = verify("B-15", "nv_02", "Hai phân bổ phép năm cộng dồn (10+4=14, đã dùng 10)", self.lt_day.name)
        self.assertEqual((rows[0]["allocated"], rows[0]["remaining"]), (14.0, 4.0))

        # --- nv_03: nhiều đơn rời, hai cấp hỗn hợp, giờ còn 0, lọc không phân biệt hoa thường (B-16 → B-20) ---
        self._alloc("nv_03", self.lt_day, 8)
        self._leave("nv_03", self.lt_day, self._day(0, 0), self._day(0, 0), state="validate")
        self._leave("nv_03", self.lt_day, self._day(1, 0), self._day(1, 1), state="validate")
        verify("B-16", "nv_03", "Phép năm có 2 đơn đã duyệt tách rời (1+2=3 ngày)", self.lt_day.name)

        self._leave("nv_03", self.lt_day, self._day(2, 0), self._day(2, 0), state="confirm")
        self._leave("nv_03", self.lt_day, self._day(3, 0), self._day(3, 0), state="confirm")
        verify("B-17", "nv_03", "Phép năm thêm 2 đơn chờ duyệt tách rời (1+1=2 ngày)", self.lt_day.name)

        self._alloc("nv_03", self.lt_both, 6)
        self._leave("nv_03", self.lt_both, self._day(4, 0), self._day(4, 0), state="validate")
        self._leave("nv_03", self.lt_both, self._day(5, 0), self._day(5, 1), state="validate1")
        verify("B-18", "nv_03", "Phép hai cấp: 1 ngày duyệt xong + 2 ngày chờ cấp 2", self.lt_both.name)

        self._alloc("nv_03", self.lt_hour, 1)
        self._leave(
            "nv_03", self.lt_hour, self._day(6, 0), self._day(6, 0),
            state="validate", request_unit_hours=True, request_hour_from=8.0, request_hour_to=12.0,
        )
        self._leave(
            "nv_03", self.lt_hour, self._day(6, 1), self._day(6, 1),
            state="confirm", request_unit_hours=True, request_hour_from=13.0, request_hour_to=17.0,
        )
        rows = verify("B-19", "nv_03", "Nghỉ bù giờ: cấp 8 giờ, duyệt 4 giờ, chờ 4 giờ (còn 0 giờ)", self.lt_hour.name)
        self.assertEqual((rows[0]["remaining"], rows[0]["unit"]), (0.0, "giờ"))

        verify("B-20", "nv_03", "Lọc tên loại phép không phân biệt hoa/thường", "hta84 phép năm")

        # --- nv_04: phân bổ chờ duyệt, duyệt xong, hủy đơn chờ, nửa ngày 3 lần, hết hạn hôm nay (B-21 → B-25) ---
        alloc_pending = self._alloc("nv_04", self.lt_alloc_hr, 6, approve=False)
        rows = verify("B-21", "nv_04", "Phân bổ 6 ngày đang chờ duyệt (chưa tính)", self.lt_alloc_hr.name)
        self.assertEqual(rows, [])

        alloc_pending.action_approve()
        lv_withdraw = self._leave("nv_04", self.lt_alloc_hr, self._day(0, 0), self._day(0, 0), state="confirm")
        verify("B-22", "nv_04", "Phân bổ 6 ngày vừa duyệt, nộp 1 ngày chờ duyệt (còn 5)", self.lt_alloc_hr.name)

        lv_withdraw.unlink()
        verify("B-23", "nv_04", "Sau khi rút đơn 1 ngày chờ duyệt (hoàn lại đủ 6 ngày)", self.lt_alloc_hr.name)

        self._alloc("nv_04", self.lt_half, 3)
        for offset in (0, 1, 2):
            self._leave(
                "nv_04", self.lt_half, self._day(1, offset), self._day(1, offset),
                state="validate", request_unit_half=True,
                request_date_from_period="am", request_date_to_period="am",
            )
        rows = verify(
            "B-24", "nv_04", "Phép nửa ngày cấp 3 ngày, 3 đơn nửa ngày đã duyệt (1.5 ngày)", self.lt_half.name,
        )
        self.assertEqual((rows[0]["taken"], rows[0]["remaining"]), (1.5, 1.5))

        self._alloc("nv_04", self.lt_exp, 5, date_from=self.today - timedelta(days=30), date_to=self.today)
        rows = verify("B-25", "nv_04", "Phân bổ 5 ngày hết hạn đúng hôm nay (vẫn còn hiệu lực)", self.lt_exp.name)
        self.assertEqual(rows[0]["remaining"], 5.0)

        # --- nv_05: chưa cấp phép, nghỉ vắt qua cuối tuần, đơn từ trợ lý (B-26 → B-28) ---
        rows = verify("B-26", "nv_05", "Nhân viên chưa có phân bổ nào (danh sách rỗng)")
        self.assertEqual(rows, [])

        self._alloc("nv_05", self.lt_day, 15)
        # Thứ Năm tuần 0 đến thứ Tư tuần 1 = 5 ngày làm việc (bỏ thứ Bảy, Chủ nhật).
        self._leave("nv_05", self.lt_day, self._day(0, 3), self._day(1, 2), state="validate")
        rows = verify("B-27", "nv_05", "Nghỉ vắt qua cuối tuần (5 ngày làm việc đã duyệt)", self.lt_day.name)
        self.assertEqual((rows[0]["taken"], rows[0]["remaining"]), (5.0, 10.0))

        self._leave("nv_05", self.lt_day, self._day(2, 0), self._day(2, 0), state="confirm", assistant_origin=True)
        verify("B-28", "nv_05", "Đơn tạo qua trợ lý (assistant_origin=True) đang chờ duyệt", self.lt_day.name)

        # --- nv_06: đa loại phép và đối chiếu toàn bộ không lọc (B-29 → B-30) ---
        self._alloc("nv_06", self.lt_day, 12)
        self._leave("nv_06", self.lt_day, self._day(0, 0), self._day(0, 2), state="validate")
        self._leave("nv_06", self.lt_day, self._day(1, 0), self._day(1, 1), state="confirm")
        verify("B-29", "nv_06", "Phép năm cấp 12, duyệt 3 ngày, chờ duyệt 2 ngày (còn 7)", self.lt_day.name)

        self._alloc("nv_06", self.lt_half, 4)
        self._leave(
            "nv_06", self.lt_half, self._day(2, 0), self._day(2, 0),
            state="validate", request_unit_half=True, request_date_from_period="pm",
        )
        self._alloc("nv_06", self.lt_hour, 2)
        self._leave(
            "nv_06", self.lt_hour, self._day(3, 0), self._day(3, 0),
            state="confirm", request_unit_hours=True, request_hour_from=9.0, request_hour_to=11.0,
        )
        rows = verify("B-30", "nv_06", "Gọi không lọc trả đủ 3 loại phép (ngày, nửa ngày, giờ)")
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(checked), 30)
