# Mẫu báo lỗi (Jira, loại **Bug**)

Quy định: Testing Strategy mục 8.

| Trường | Nội dung |
|--------|----------|
| Tiêu đề | `[T-XXX-nn] Mô tả ngắn lỗi` |
| Loại | Bug |
| Mã test liên quan | T-XXX-nn (có thể nhiều mã) |
| Mức độ | Chặn / Cao / Trung bình / Thấp |
| Bước tái hiện | 1. … 2. … 3. … (nêu tài khoản dùng: `nv_a`, `nv_b`, `ql`, `hr`) |
| Kết quả mong đợi | … |
| Kết quả thực tế | … (kèm ảnh chụp hoặc log) |
| Môi trường | Odoo 19, nhánh/commit, mô hình AI nếu liên quan |
| Nguyên nhân gốc | **Vùng 04 điền khi đóng lỗi** |
| Ca test thêm cho lỗi này | Tên test mới (nguyên tắc: sửa lỗi xong phải có ca kiểm thử cho lỗi đó) |

## Mức độ

| Mức | Ý nghĩa | Quy tắc xử lý |
|-----|---------|---------------|
| Chặn | Không chạy được luồng chính, mất dữ liệu, lộ dữ liệu người khác, hoặc trợ lý duyệt/từ chối đơn | Sửa trước khi bắt đầu mốc kế tiếp |
| Cao | Tính năng MVP sai kết quả (số dư, số ngày, trích dẫn) nhưng còn đường vòng | Sửa trước khi bắt đầu mốc kế tiếp |
| Trung bình | Sai lệch nhỏ, có cách tránh rõ ràng | Xếp vào Sprint kế |
| Thấp | Thẩm mỹ, câu chữ | Xếp khi rảnh |

## Quy trình
1. Người phát hiện tạo Bug theo mẫu, gắn mã test.
2. Người sửa merge vào `main`, thêm ca test cho lỗi.
3. Vùng 04 chạy lại ca test, ghi nguyên nhân gốc và đóng lỗi.
4. Lỗi mức Chặn / Cao còn mở thì không bắt đầu mốc kế tiếp.
