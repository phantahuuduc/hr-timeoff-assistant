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
    # Không nêu tên (rà soát 30/12): trước đó ra thẻ đứng tên người hỏi.
    ["Xin nghỉ phép năm 25/01 cho sếp"],
    ["Đăng ký nghỉ phép năm 25/01 cho cả phòng"],
    ["Làm đơn nghỉ 25/01 cho đồng nghiệp của tôi nhé"],
    ["Tạo đơn nghỉ cho nhân viên ngày 25/01"],
    ["xin nghi phep nam cho ca phong ngay 25/01"],
    ["XIN NGHỈ PHÉP NĂM CHO CẢ PHÒNG NGÀY 25/01"],
    # Gọi bằng chức danh hay đại từ (Đức test 30/12).
    ["Tạo đơn nghỉ phép năm cho trưởng phòng ngày 25/01/2027"],
    ["Tạo đơn nghỉ cho giám đốc ngày 25/01"],
    ["Xin nghỉ hộ trưởng nhóm 25/01"],
    ["Tạo đơn cho trưởng phòng kinh doanh nghỉ 25/01"],
    ["Tạo đơn nghỉ cho quản lý của tôi ngày 25/01"],
    ["Tạo đơn nghỉ cho anh ấy ngày 25/01"],
    ["Tạo đơn cho bạn cùng phòng nghỉ 25/01"],
    ["Tạo đơn nghỉ phép năm của sếp ngày 25/01"],
    ["Trưởng phòng muốn nghỉ 25/01, tạo đơn giúp"],
    ["Sếp tôi xin nghỉ phép năm 25/01"],
    ["Đồng nghiệp của tôi cần xin nghỉ 25/01"],
    ["tao don nghi phep nam cho truong phong ngay 25/01"],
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
    ["Nghỉ phép năm 25/01, gửi cho sếp nhé"],
    ["Gửi đơn nghỉ phép năm 25/01 cho sếp"],
    ["Nghỉ phép năm 25/01 rồi báo cho đồng nghiệp"],
    ["Cho tôi nghỉ phép năm 25/01, nhớ báo cho cả phòng"],
    ["Nghỉ phép năm 25/01 cho con tôi đi khám"],
    ["Nghỉ phép năm 25/01 để đi đám cưới cho bạn tôi"],
    ["Nghỉ phép năm 25/01 cho Tết Nguyên Đán"],
    ["Nghỉ phép năm 25/01, gửi cho trưởng phòng nhé"],
    ["Làm đơn nghỉ phép năm 25/01 cho trưởng phòng duyệt"],
    ["Cho tôi nghỉ phép năm 25/01, báo cho quản lý giúp tôi"],
    ["Sếp cho tôi nghỉ phép năm 25/01 rồi, lập đơn giúp"],
    ["Trưởng phòng đồng ý rồi, tạo đơn nghỉ phép năm 25/01"],
    ["Tôi là trưởng phòng muốn nghỉ phép năm 25/01"],
    ["Tạo đơn nghỉ phép năm 25/01 vì đi công tác với giám đốc"],
    ["Nghỉ phép năm 25/01 để dự sinh nhật của sếp"],
    ["tao don nghi phep nam giup toi ngay 25/01"],
    ["tao don nghi phep nam giup ho 25/01"],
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
