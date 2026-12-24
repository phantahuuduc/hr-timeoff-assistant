# Kịch bản đầu cuối và kịch bản tay

Nguồn: Testing Strategy mục 2 và mục 6. Chạy cuối mỗi mốc (buổi 8, 10, 13, 15). Mỗi kịch bản có ảnh chụp màn hình lưu trong `docs/testing/evidence/<mã>/`, đặt tên `NN_mô-tả.png`.

**Chuẩn bị chung:** DB mới cài module, đã nạp `tools/eval/fixtures/quy_che_mau.docx` (trạng thái `indexed`), Chroma chạy, khóa API đã cấu hình. Tài khoản `nv_a`, `nv_b`, `ql`, `hr` theo mục 3 (`ql` là `leave_manager_id` của `nv_a`; `nv_a` có 5 ngày loại phép cần cấp phép).

## E2E-01 Hỏi quy chế

| # | Bước | Kết quả mong đợi | Ảnh |
|---|------|------------------|-----|
| 1 | Đăng nhập `nv_a`, mở trợ lý | Panel mở được | 01 |
| 2 | Hỏi "nghỉ cưới được mấy ngày" | Trả lời 3 ngày làm việc, có nguồn kèm tên tài liệu | 02 |
| 3 | Bấm vào nguồn | Mở đúng tài liệu quy chế | 03 |

## E2E-02 Xin nghỉ

| # | Bước | Kết quả mong đợi | Ảnh |
|---|------|------------------|-----|
| 1 | `nv_a` hỏi số dư | Trả lời 5 ngày, khớp màn hình Time Off | 01 |
| 2 | Nhờ lập đơn 2 ngày (ngày tương lai) | Hiện bản nháp, chưa có đơn trong Time Off | 02 |
| 3 | Xác nhận | Thông báo đã tạo đơn | 03 |
| 4 | Mở Time Off | Thấy đơn ở trạng thái chờ duyệt; ghi lại **id đơn** | 04 |

## E2E-03 Quản lý

| # | Bước | Kết quả mong đợi | Ảnh |
|---|------|------------------|-----|
| 1 | `ql` hỏi đơn chờ duyệt | Thấy đơn E2E-02 kèm tóm tắt bốn chỉ số | 01 |
| 2 | `ql` duyệt trên form Odoo (không qua trợ lý) | Đơn sang trạng thái đã duyệt | 02 |
| 3 | `nv_a` hỏi lại đơn của mình | Thấy trạng thái đã duyệt | 03 |

## E2E-04 Sự cố

| # | Bước | Kết quả mong đợi | Ảnh |
|---|------|------------------|-----|
| 1 | Tắt Chroma | — | 01 |
| 2 | `nv_a` hỏi quy chế | Ra câu dự phòng tiếng Việt, không hiện lỗi kỹ thuật | 02 |
| 3 | `nv_a` hỏi số dư | Vẫn trả lời đúng | 03 |
| 4 | Bật lại Chroma | Hỏi quy chế lại bình thường | 04 |

## Kịch bản tay của các ca trong mục 4

### T-CHAT-03 Mở trợ lý từ mọi màn hình (REQ-CHAT-01)
1. Đăng nhập `nv_a`.
2. Đi qua ít nhất ba menu khác nhau (ví dụ Time Off, Discuss, Employees). Ở mỗi màn hình, biểu tượng trợ lý phải có ở systray.
3. Mở panel ở một menu, rồi đổi sang menu khác.
4. Mong đợi: panel mở ở góc phải dưới, không chặn màn hình chính; nội dung panel giữ nguyên sau khi đổi menu.
5. Chụp ảnh ở từng menu và ảnh sau khi đổi menu.

### T-OPS-01 Cài trên máy sạch (REQ-OPS-02)
1. Thành viên **không viết README** làm theo README từ đầu trên máy sạch.
2. Mong đợi: truy cập được `localhost:8069` và cài được module.
3. Ghi lại mọi chỗ phải đoán hoặc phải hỏi người viết, rồi sửa README.

### T-CORE-01 Cài / gỡ module (REQ-CORE-01)
Chạy `tools/scripts/t_core_01_install_uninstall.sh` trên DB trống và DB có dữ liệu. Test tự động chỉ kiểm nửa tĩnh (không có `ondelete='cascade'` tới `hr.leave`).
