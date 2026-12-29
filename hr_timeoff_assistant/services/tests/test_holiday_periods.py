"""Kiểm thử HTA-65: lịch lễ Việt Nam thành các dòng ngày nghỉ chung (T-FUNC-08; BR-14, DEC-12).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_holiday_periods
"""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from ..domain.holiday_periods import announced_years, holiday_periods

SAT_SUN = {5, 6}


def rows(*args):
    return [(p.name, p.date_from.isoformat(), p.date_to.isoformat()) for p in holiday_periods(*args)]


class TestHolidayPeriods(unittest.TestCase):
    def test_2027(self):
        """Tết 04/02–10/02 và Quốc khánh 02–03/9 theo Thông báo 11483/TB-BNV (docs/business)."""
        found = rows(2027, SAT_SUN)
        self.assertEqual([(start, end) for _name, start, end in found], [
            ("2027-01-01", "2027-01-01"), ("2027-02-04", "2027-02-08"), ("2027-02-09", "2027-02-09"),
            ("2027-02-10", "2027-02-10"), ("2027-04-16", "2027-04-16"), ("2027-04-30", "2027-04-30"),
            ("2027-05-01", "2027-05-01"), ("2027-05-03", "2027-05-03"), ("2027-07-27", "2027-07-27"),
            ("2027-09-02", "2027-09-03"), ("2027-11-24", "2027-11-24")])
        self.assertEqual(found[1][0], "Tết Âm lịch")
        self.assertTrue(found[2][0].startswith("Nghỉ bù Tết Âm lịch"))

    def test_loaded_days_are_skipped(self):
        everything = {date(2027, 1, 1) + timedelta(days=n) for n in range(365)}
        self.assertEqual(rows(2027, SAT_SUN, everything), [])
        self.assertIn(("Tết Âm lịch", "2027-02-04", "2027-02-05"), rows(2027, SAT_SUN, {date(2027, 2, 6)}))
        self.assertIn(("Tết Âm lịch", "2027-02-07", "2027-02-08"), rows(2027, SAT_SUN, {date(2027, 2, 6)}))

    def test_company_working_on_saturday_has_less_compensation(self):
        names = [name for name, _start, _end in rows(2027, {6})]
        self.assertEqual(sum(name.startswith("Nghỉ bù") for name in names), 1)

    def test_only_announced_years(self):
        self.assertEqual(announced_years(date(2026, 12, 29)), [2027])
        self.assertEqual(announced_years(date(2028, 1, 1)), [])


if __name__ == "__main__":
    unittest.main()
