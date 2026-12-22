"""HTA-54: phần kiểm tra đầu vào của leave_calculator — Python thuần, không cần Odoo.

Phần hỏi Odoo trên bản ghi ảo nằm ở ``tests/test_leave_calculator.py`` (nhãn ``hta_leave_calc``).
"""

import unittest
from datetime import date

from services.domain.leave_request import LeaveCalculatorError, validate_leave_type_id, validate_request


class TestValidateRequest(unittest.TestCase):

    def assertCode(self, code, *args):
        with self.assertRaises(LeaveCalculatorError) as ctx:
            validate_request(*args)
        self.assertEqual(ctx.exception.code, code)
        # Câu báo lỗi là tiếng Việt để controller trả thẳng cho người dùng.
        self.assertTrue(str(ctx.exception))

    def test_accepts_iso_strings_and_dates(self):
        r = validate_request("2027-03-01", date(2027, 3, 3))
        self.assertEqual((r.date_from, r.date_to), (date(2027, 3, 1), date(2027, 3, 3)))
        self.assertEqual((r.date_from_period, r.date_to_period), ("am", "pm"))

    def test_strips_whitespace(self):
        self.assertEqual(validate_request(" 2027-03-01 ", "2027-03-01").date_from, date(2027, 3, 1))

    def test_single_day_is_valid(self):
        r = validate_request("2027-03-01", "2027-03-01", "am", "am")
        self.assertEqual(r.date_from, r.date_to)

    def test_invalid_date_text(self):
        self.assertCode("INVALID_DATE", "thứ hai tuần sau", "2027-03-01")

    def test_impossible_calendar_date(self):
        self.assertCode("INVALID_DATE", "2027-02-30", "2027-03-01")

    def test_non_string_non_date(self):
        self.assertCode("INVALID_DATE", 20270301, "2027-03-01")
        self.assertCode("INVALID_DATE", None, "2027-03-01")

    def test_end_before_start(self):
        self.assertCode("DATE_RANGE_INVERTED", "2027-03-05", "2027-03-01")

    def test_range_longer_than_a_year(self):
        # Kiểu lỗi hay gặp: mô hình ghi nhầm năm của ngày kết thúc.
        self.assertCode("RANGE_TOO_LONG", "2027-03-01", "2028-03-05")

    def test_exactly_366_days_is_allowed(self):
        validate_request("2027-01-01", "2028-01-01")

    def test_unknown_period(self):
        self.assertCode("INVALID_PERIOD", "2027-03-01", "2027-03-01", "morning", "pm")
        self.assertCode("INVALID_PERIOD", "2027-03-01", "2027-03-01", "am", "")

    def test_afternoon_to_morning_same_day(self):
        self.assertCode("PERIOD_INVERTED", "2027-03-01", "2027-03-01", "pm", "am")

    def test_afternoon_to_morning_across_days_is_fine(self):
        # Chiều thứ Hai đến sáng thứ Tư là một khoảng hợp lệ.
        validate_request("2027-03-01", "2027-03-03", "pm", "am")


if __name__ == "__main__":
    unittest.main()


class TestValidateLeaveTypeId(unittest.TestCase):
    """Loại phép sẽ do mô hình chọn (HTA-23): chặn giá trị sai kiểu trước khi chạm ORM."""

    def test_accepts_positive_int(self):
        self.assertEqual(validate_leave_type_id(7), 7)

    def test_rejects_non_ids(self):
        # True là int trong Python; "7" là chuỗi mô hình hay trả về; 0 và số âm không phải ID.
        for value in (None, False, True, 0, -1, "7", 7.0, [7]):
            with self.subTest(value=value):
                with self.assertRaises(LeaveCalculatorError) as ctx:
                    validate_leave_type_id(value)
                self.assertEqual(ctx.exception.code, "INVALID_LEAVE_TYPE")
