"""Kiểm thử HTA-65: lịch lễ Việt Nam thành các dòng ngày nghỉ chung (T-FUNC-08; BR-14, DEC-12).

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_holiday_periods
"""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from ..domain.holiday_periods import (
    consecutive_periods,
    holiday_periods,
    is_announced,
    known_holidays,
    missing_holidays,
    no_working_day_message,
    year_totals,
    years_to_load,
)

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

    def test_years_to_load(self):
        self.assertEqual(years_to_load(date(2026, 12, 29)), [2026, 2027, 2028])
        self.assertEqual([is_announced(year) for year in (2026, 2027, 2028)], [False, True, False])

    def test_year_without_an_announcement(self):
        """2028: mùng 1 Tết là 26/01, 01/01 và 02/9 đều là thứ Bảy. Ngày 24/01, 29/01 và 01/9, 03/9 tùy phương án."""
        days = [holiday.day.isoformat() for holiday in known_holidays(2028, SAT_SUN)]
        self.assertEqual(days, [
            "2028-01-01", "2028-01-03", "2028-01-25", "2028-01-26", "2028-01-27", "2028-01-28", "2028-04-04",
            "2028-04-30", "2028-05-01", "2028-05-02", "2028-07-27", "2028-09-02", "2028-09-04", "2028-11-24"])


class TestMissingHolidays(unittest.TestCase):
    """Lịch công ty thiếu ngày lễ thì phải biết, không được lẳng lặng trừ phép."""

    def _missing(self, start, end, on_calendar=(), loaded_years=(), rest=SAT_SUN, today=date(2026, 12, 29)):
        return [holiday.day.isoformat() for holiday in missing_holidays(
            date.fromisoformat(start), date.fromisoformat(end), today=today, weekly_rest_days=rest,
            on_calendar=on_calendar, loaded_years=loaded_years)]

    def test_empty_calendar(self):
        self.assertEqual(self._missing("2027-01-01", "2027-01-01"), ["2027-01-01"])
        self.assertEqual(self._missing("2026-12-31", "2027-01-04"), ["2027-01-01"])
        self.assertEqual(self._missing("2028-01-26", "2028-01-26"), ["2028-01-26"])
        self.assertEqual(self._missing("2027-01-04", "2027-01-08"), [])

    def test_loaded_calendar(self):
        self.assertEqual(self._missing("2027-01-01", "2027-01-01", {date(2027, 1, 1)}, {2027}), [])

    def test_weekly_rest_days_need_nothing(self):
        self.assertEqual(self._missing("2027-05-01", "2027-05-01"), [])  # thứ Bảy
        self.assertEqual(self._missing("2027-05-01", "2027-05-01", rest={6}), ["2027-05-01"])

    def test_company_may_drop_compensation_but_not_the_holiday(self):
        """Đã nạp rồi nhân sự xóa: ngày nghỉ bù 03/5 thì theo ý công ty, ngày lễ 30/4 thì vẫn phải có."""
        self.assertEqual(self._missing("2027-04-30", "2027-05-03", loaded_years={2027}), ["2027-04-30"])
        self.assertEqual(self._missing("2027-04-30", "2027-05-03"), ["2027-04-30", "2027-05-03"])

    def test_past_years_are_left_alone(self):
        self.assertEqual(self._missing("2026-11-24", "2026-11-24", today=date(2027, 1, 5)), [])

    def test_message_names_the_holiday(self):
        self.assertIn("Tết Dương lịch", no_working_day_message(known_holidays(2027, SAT_SUN)[:1]))
        self.assertNotIn("ngày lễ", no_working_day_message([]))


class TestConsecutivePeriods(unittest.TestCase):
    """Mô hình tự cộng Tết 04–08/02 với nghỉ bù 09, 10/02 có lúc ra 11/02 nên Python cộng sẵn."""

    def _periods(self, rest):
        def is_free(first, last):
            return all((first + timedelta(days=n)).weekday() in rest for n in range((last - first).days + 1))
        return [(p.name, f"{p.date_from:%d/%m}", f"{p.date_to:%d/%m}")
                for p in consecutive_periods(holiday_periods(2027, rest), is_free)]

    def test_compensation_and_weekends_join_the_holiday(self):
        self.assertEqual(self._periods(SAT_SUN), [
            ("Tết Âm lịch", "04/02", "10/02"),
            ("Ngày Chiến thắng 30/4, Ngày Quốc tế Lao động 1/5", "30/04", "03/05")])

    def test_a_working_day_in_between_separates(self):
        days = date(2027, 4, 30), date(2027, 5, 1)
        victory, labour = (p for p in holiday_periods(2027, {6}) if p.date_from in days)
        later = type(labour)("Nghỉ bù", labour.date_from + timedelta(days=3), labour.date_from + timedelta(days=3))
        [period] = consecutive_periods([later, labour, victory], lambda first, last: False)
        self.assertEqual((period.date_from, period.date_to), (victory.date_from, labour.date_to))


class TestYearTotals(unittest.TestCase):
    """"Năm 2027 nghỉ lễ mấy ngày": lịch có 11 dòng nhưng là 13 ngày lễ và 3 ngày nghỉ bù."""

    TODAY = date(2026, 12, 30)

    def _totals(self, first, last, year):
        return year_totals(holiday_periods(year, SAT_SUN), first, last, self.TODAY)

    def test_days_are_counted_not_rows(self):
        self.assertEqual(self._totals(date(2027, 1, 1), date(2027, 12, 31), 2027),
                         [{"year": 2027, "holiday_days": 13, "compensatory_days": 3}])

    def test_year_without_an_announcement_says_so(self):
        [total] = self._totals(date(2028, 1, 1), date(2028, 12, 31), 2028)
        self.assertIn("chưa thông báo lịch nghỉ năm 2028", total["note"])

    def test_calendar_kept_by_hr_is_final(self):  # DEC-23: tắt bảng có sẵn thì số ngày nhân sự nhập là số cuối
        [total] = year_totals(holiday_periods(2028, SAT_SUN), date(2028, 1, 1), date(2028, 12, 31), self.TODAY,
                              builtin=False)
        self.assertNotIn("note", total)

    def test_part_of_a_year_has_no_total(self):
        self.assertEqual(self._totals(date(2027, 1, 2), date(2027, 12, 31), 2027), [])


if __name__ == "__main__":
    unittest.main()
