# HTA-84 — Bảng đối chiếu 30 trường hợp số dư phép với màn hình Time Off

- **Truy vết:** `HTA-84` → `NFR-05`, `REQ-FUNC-02`, `T-FUNC-01`
- **Ngày chạy:** 31/12/2026 trên Odoo 19 Docker (`python tools/run_tests.py --tags hta_leave_balance`)
- **Nguồn đối chiếu:** Công cụ trợ lý `get_leave_balance` (`registry.dispatch`) so với RPC màn hình Time Off `hr.leave.type.get_allocation_data_request(target_date)` chạy bằng quyền chính nhân viên.
- **Kết quả tổng hợp:** **30/30 trường hợp khớp 100%** (0 sai lệch về `allocated`, `taken`, `pending`, `remaining`, `unit`).

| Mã | Nhân viên | Kịch bản kiểm thử | Trợ lý trả (`get_leave_balance`) | Màn hình Time Off (`get_allocation_data_request`) | Kết quả |
|---|---|---|---|---|---|
| B-01 | `nv_01` | Phép năm mới cấp 12 ngày, chưa nghỉ | HTA84 Phép năm (ngày): cap=12, dung=0, cho=0, con=12 ngày | HTA84 Phép năm (ngày): cap=12, dung=0, cho=0, con=12 ngày | **KHỚP** |
| B-02 | `nv_01` | Phép năm sau khi duyệt 1 đơn 2 ngày | HTA84 Phép năm (ngày): cap=12, dung=2, cho=0, con=10 ngày | HTA84 Phép năm (ngày): cap=12, dung=2, cho=0, con=10 ngày | **KHỚP** |
| B-03 | `nv_01` | Phép năm thêm 1 đơn chờ duyệt 1 ngày | HTA84 Phép năm (ngày): cap=12, dung=2, cho=1, con=9 ngày | HTA84 Phép năm (ngày): cap=12, dung=2, cho=1, con=9 ngày | **KHỚP** |
| B-04 | `nv_01` | Phép năm có thêm đơn 3 ngày bị từ chối (không trừ) | HTA84 Phép năm (ngày): cap=12, dung=2, cho=1, con=9 ngày | HTA84 Phép năm (ngày): cap=12, dung=2, cho=1, con=9 ngày | **KHỚP** |
| B-05 | `nv_01` | Phép nửa ngày cấp 5 ngày, duyệt 0.5 ngày sáng | HTA84 Phép nửa ngày: cap=5, dung=0.5, cho=0, con=4.5 ngày | HTA84 Phép nửa ngày: cap=5, dung=0.5, cho=0, con=4.5 ngày | **KHỚP** |
| B-06 | `nv_01` | Phép nửa ngày thêm 0.5 ngày chiều chờ duyệt | HTA84 Phép nửa ngày: cap=5, dung=0.5, cho=0.5, con=4 ngày | HTA84 Phép nửa ngày: cap=5, dung=0.5, cho=0.5, con=4 ngày | **KHỚP** |
| B-07 | `nv_01` | Nghỉ bù theo giờ mới cấp 16 giờ | HTA84 Nghỉ bù (giờ): cap=16, dung=0, cho=0, con=16 giờ | HTA84 Nghỉ bù (giờ): cap=16, dung=0, cho=0, con=16 giờ | **KHỚP** |
| B-08 | `nv_01` | Nghỉ bù theo giờ đã duyệt 2 giờ | HTA84 Nghỉ bù (giờ): cap=16, dung=2, cho=0, con=14 giờ | HTA84 Nghỉ bù (giờ): cap=16, dung=2, cho=0, con=14 giờ | **KHỚP** |
| B-09 | `nv_01` | Nghỉ bù theo giờ thêm 3 giờ chờ duyệt | HTA84 Nghỉ bù (giờ): cap=16, dung=2, cho=3, con=11 giờ | HTA84 Nghỉ bù (giờ): cap=16, dung=2, cho=3, con=11 giờ | **KHỚP** |
| B-10 | `nv_01` | Phép hai cấp có đơn 2 ngày đã qua cấp 1 (validate1) | HTA84 Phép hai cấp: cap=6, dung=0, cho=2, con=4 ngày | HTA84 Phép hai cấp: cap=6, dung=0, cho=2, con=4 ngày | **KHỚP** |
| B-11 | `nv_02` | Phép năm dùng hết 10/10 ngày (còn 0) | HTA84 Phép năm (ngày): cap=10, dung=10, cho=0, con=0 ngày | HTA84 Phép năm (ngày): cap=10, dung=10, cho=0, con=0 ngày | **KHỚP** |
| B-12 | `nv_02` | Phân bổ 5 ngày đã hết hạn hôm qua (không tính) | (trống) | (trống) | **KHỚP** |
| B-13 | `nv_02` | Cùng loại có 1 phân bổ hết hạn + 1 phân bổ 4 ngày còn hạn | HTA84 Phép có hạn: cap=4, dung=0, cho=0, con=4 ngày | HTA84 Phép có hạn: cap=4, dung=0, cho=0, con=4 ngày | **KHỚP** |
| B-14 | `nv_02` | Thêm phân bổ 3 ngày chưa tới ngày hiệu lực (chỉ tính 4) | HTA84 Phép có hạn: cap=4, dung=0, cho=0, con=4 ngày | HTA84 Phép có hạn: cap=4, dung=0, cho=0, con=4 ngày | **KHỚP** |
| B-15 | `nv_02` | Hai phân bổ phép năm cộng dồn (10+4=14, đã dùng 10) | HTA84 Phép năm (ngày): cap=14, dung=10, cho=0, con=4 ngày | HTA84 Phép năm (ngày): cap=14, dung=10, cho=0, con=4 ngày | **KHỚP** |
| B-16 | `nv_03` | Phép năm có 2 đơn đã duyệt tách rời (1+2=3 ngày) | HTA84 Phép năm (ngày): cap=8, dung=3, cho=0, con=5 ngày | HTA84 Phép năm (ngày): cap=8, dung=3, cho=0, con=5 ngày | **KHỚP** |
| B-17 | `nv_03` | Phép năm thêm 2 đơn chờ duyệt tách rời (1+1=2 ngày) | HTA84 Phép năm (ngày): cap=8, dung=3, cho=2, con=3 ngày | HTA84 Phép năm (ngày): cap=8, dung=3, cho=2, con=3 ngày | **KHỚP** |
| B-18 | `nv_03` | Phép hai cấp: 1 ngày duyệt xong + 2 ngày chờ cấp 2 | HTA84 Phép hai cấp: cap=6, dung=1, cho=2, con=3 ngày | HTA84 Phép hai cấp: cap=6, dung=1, cho=2, con=3 ngày | **KHỚP** |
| B-19 | `nv_03` | Nghỉ bù giờ: cấp 8 giờ, duyệt 4 giờ, chờ 4 giờ (còn 0 giờ) | HTA84 Nghỉ bù (giờ): cap=8, dung=4, cho=4, con=0 giờ | HTA84 Nghỉ bù (giờ): cap=8, dung=4, cho=4, con=0 giờ | **KHỚP** |
| B-20 | `nv_03` | Lọc tên loại phép không phân biệt hoa/thường | HTA84 Phép năm (ngày): cap=8, dung=3, cho=2, con=3 ngày | HTA84 Phép năm (ngày): cap=8, dung=3, cho=2, con=3 ngày | **KHỚP** |
| B-21 | `nv_04` | Phân bổ 6 ngày đang chờ duyệt (chưa tính) | (trống) | (trống) | **KHỚP** |
| B-22 | `nv_04` | Phân bổ 6 ngày vừa duyệt, nộp 1 ngày chờ duyệt (còn 5) | HTA84 Phép chờ duyệt cấp: cap=6, dung=0, cho=1, con=5 ngày | HTA84 Phép chờ duyệt cấp: cap=6, dung=0, cho=1, con=5 ngày | **KHỚP** |
| B-23 | `nv_04` | Sau khi rút đơn 1 ngày chờ duyệt (hoàn lại đủ 6 ngày) | HTA84 Phép chờ duyệt cấp: cap=6, dung=0, cho=0, con=6 ngày | HTA84 Phép chờ duyệt cấp: cap=6, dung=0, cho=0, con=6 ngày | **KHỚP** |
| B-24 | `nv_04` | Phép nửa ngày cấp 3 ngày, 3 đơn nửa ngày đã duyệt (1.5 ngày) | HTA84 Phép nửa ngày: cap=3, dung=1.5, cho=0, con=1.5 ngày | HTA84 Phép nửa ngày: cap=3, dung=1.5, cho=0, con=1.5 ngày | **KHỚP** |
| B-25 | `nv_04` | Phân bổ 5 ngày hết hạn đúng hôm nay (vẫn còn hiệu lực) | HTA84 Phép có hạn: cap=5, dung=0, cho=0, con=5 ngày | HTA84 Phép có hạn: cap=5, dung=0, cho=0, con=5 ngày | **KHỚP** |
| B-26 | `nv_05` | Nhân viên chưa có phân bổ nào (danh sách rỗng) | (trống) | (trống) | **KHỚP** |
| B-27 | `nv_05` | Nghỉ vắt qua cuối tuần (5 ngày làm việc đã duyệt) | HTA84 Phép năm (ngày): cap=15, dung=5, cho=0, con=10 ngày | HTA84 Phép năm (ngày): cap=15, dung=5, cho=0, con=10 ngày | **KHỚP** |
| B-28 | `nv_05` | Đơn tạo qua trợ lý (assistant_origin=True) đang chờ duyệt | HTA84 Phép năm (ngày): cap=15, dung=5, cho=1, con=9 ngày | HTA84 Phép năm (ngày): cap=15, dung=5, cho=1, con=9 ngày | **KHỚP** |
| B-29 | `nv_06` | Phép năm cấp 12, duyệt 3 ngày, chờ duyệt 2 ngày (còn 7) | HTA84 Phép năm (ngày): cap=12, dung=3, cho=2, con=7 ngày | HTA84 Phép năm (ngày): cap=12, dung=3, cho=2, con=7 ngày | **KHỚP** |
| B-30 | `nv_06` | Gọi không lọc trả đủ 3 loại phép (ngày, nửa ngày, giờ) | HTA84 Phép năm (ngày): cap=12, dung=3, cho=2, con=7 ngày; HTA84 Phép nửa ngày: cap=4, dung=0.5, cho=0, con=3.5 ngày; HTA84 Nghỉ bù (giờ): cap=16, dung=0, cho=2, con=14 giờ | HTA84 Phép năm (ngày): cap=12, dung=3, cho=2, con=7 ngày; HTA84 Phép nửa ngày: cap=4, dung=0.5, cho=0, con=3.5 ngày; HTA84 Nghỉ bù (giờ): cap=16, dung=0, cho=2, con=14 giờ | **KHỚP** |
