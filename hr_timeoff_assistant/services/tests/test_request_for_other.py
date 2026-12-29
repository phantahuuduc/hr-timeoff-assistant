"""HTA-72: câu nhờ lập đơn cho người khác không được ra thẻ đứng tên người hỏi. Python thuần."""

from __future__ import annotations

import unittest

from ..domain.request_for_other import asks_for_someone_else

OTHERS = (
    ["Tạo đơn nghỉ phép năm cho Vũ Tiến Dũng ngày 25/01/2027"],
    ["Tạo đơn cho Vũ Tiến Dũng nghỉ phép năm ngày 25/01/2027"],
    ["Xin nghỉ hộ anh Dũng ngày 25/01"],
    ["Nhân viên Vũ Tiến Dũng muốn nghỉ phép năm ngày 25/01, tạo đơn giúp"],
    ["Vũ Tiến Dũng xin nghỉ phép năm 25/01"],
    ["Tôi muốn tạo đơn nghỉ cho chị Hà ngày 25/01"],
    ["phép năm ngày 25/01", "Tạo đơn nghỉ cho Đỗ Thu Hà"],  # câu sau nói tiếp việc của câu trước
)
MYSELF = (
    ["Tạo đơn nghỉ phép năm cho tôi ngày 25/01"],
    ["Cho em nghỉ phép năm ngày 25/01 để đưa mẹ đi khám"],
    ["Giúp tôi xin nghỉ phép năm 25/01, sếp Bình duyệt nhé"],
    ["Nghỉ 25/01 để lo đám cưới cho chị Hà"],
    ["Cho tôi nghỉ phép năm 25/01, bàn giao cho anh Dũng"],
    ["Xin nghỉ phép năm 25/01, việc giao cho anh Dũng"],
    ["Tạo đơn nghỉ cho Thứ Hai 25/01"],
    ["Nghỉ phép năm 25/01 cho Tết Nguyên Đán"],
    ["Cho Tôi Nghỉ Phép Năm 25/01"],
    ["XIN NGHỈ PHÉP NĂM CHO MÌNH NGÀY 25/01"],
    ["Tôi nghỉ phép năm 25/01", "Tạo đơn nghỉ cho Đỗ Thu Hà"],  # đã chuyển sang nói về mình
    ["Tạo đơn nghỉ phép năm từ 03/02/2027 vì về quê", "Tạo đơn nghỉ cho Đỗ Thu Hà"],  # yêu cầu mới, không nhắc ai
    [],
)


class TestRequestForOther(unittest.TestCase):
    def test_request_for_a_colleague(self):
        for messages in OTHERS:
            with self.subTest(messages):
                self.assertTrue(asks_for_someone_else(messages))

    def test_own_request(self):
        for messages in MYSELF:
            with self.subTest(messages):
                self.assertFalse(asks_for_someone_else(messages))


if __name__ == "__main__":
    unittest.main()
