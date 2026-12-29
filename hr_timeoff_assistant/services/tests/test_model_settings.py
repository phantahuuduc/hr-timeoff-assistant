"""HTA-78: đọc các ô "Tham số trả lời" của trang cài đặt.

Truy vết: HTA-78 → REQ-CORE-02 → SDS 5.1 → T-CORE-02.
"""

import unittest

from services.domain.model_settings import max_output_tokens, number_in_range, temperature


class TestModelSettings(unittest.TestCase):
    def test_saved_values_are_used(self):
        self.assertEqual([temperature(raw) for raw in ("0.0", "0.35", "1.0", 0.5)], [0.0, 0.35, 1.0, 0.5])
        self.assertEqual([max_output_tokens(raw) for raw in ("256", "500", "128000")], [256, 500, 128000])
        self.assertIsInstance(max_output_tokens("500"), int)

    def test_missing_broken_or_out_of_range_values_fall_back(self):
        for raw in (None, False, "", "abc", "nan", "inf", "-0.1", "1.5"):
            self.assertEqual(temperature(raw), 0.2, raw)
        for raw in (None, False, "", "abc", "nan", "inf", "0", "1", "255", "128001"):
            self.assertEqual(max_output_tokens(raw), 2048, raw)

    def test_unset_parameter_is_not_read_as_zero(self):
        # get_param trả False khi chưa lưu. Đọc thành 0 thì ngưỡng tương đồng không chặn câu nào.
        self.assertIsNone(number_in_range(False, 0.0, 1.0))
        self.assertEqual(number_in_range("0.0", 0.0, 1.0), 0.0)

    def test_range_includes_both_ends(self):
        self.assertEqual((number_in_range("0", 0, 1), number_in_range("1", 0, 1)), (0.0, 1.0))
        self.assertIsNone(number_in_range("1.01", 0, 1))
