# Kịch bản demo tạo đơn nghỉ phép từ đầu đến cuối

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Hiếu — vùng 04 |
| Phiên bản | 1.1 |
| Ngày cập nhật | 24/12/2026 |
| Căn cứ | `docs/testing/Testing_Strategy.md` (mục 2, 4, 6), `docs/testing/E2E_Scenarios.md` (`E2E-02`, `E2E-03`), `docs/design/SDS_HR_TimeOff_Assistant.md` (mục 5.4, 7.1–7.4) |
| Mục đích | Hướng dẫn từng bước trình diễn luồng tạo đơn nghỉ phép hoàn chỉnh qua trợ lý AI trên Odoo 19 — từ hỏi số dư, kiểm tra trùng lịch, lập bản nháp, xác nhận tạo `hr.leave`, quản lý xem tóm tắt và duyệt trên form Odoo, đến nhánh hủy/rút đơn và kiểm chứng bảo mật |

## 1. Phạm vi và yêu cầu liên quan

Kịch bản này minh họa trực tiếp hai luồng đầu cuối `E2E-02` (Xin nghỉ) và `E2E-03` (Quản lý), đồng thời kiểm chứng các nguyên tắc cốt lõi của hệ thống:

- **Xác nhận hai bước (`BR-02`, `REQ-FUNC-05`):** Trợ lý chỉ tạo bản nháp `hr.timeoff.assistant.draft`, tuyệt đối không tự ghi `hr.leave` trước khi người dùng bấm nút xác nhận.
- **Không duyệt qua AI (`T-SEC-06`, `BR-01`):** Quản lý chỉ xem danh sách chờ duyệt và tóm tắt bốn chỉ số qua trợ lý; thao tác duyệt thực hiện trên form `hr.leave` chuẩn của Odoo.
- **Cô lập dữ liệu theo tài khoản (`T-SEC-02`, `HTA-30`):** Mọi truy vấn chạy bằng `request.env` của người đang đăng nhập, không dùng `sudo()` đọc dữ liệu cá nhân.

## 2. Chuẩn bị môi trường và dữ liệu trước giờ demo

Thực hiện trên máy trình chiếu ít nhất 10 phút trước khi demo:

1. **Khởi động dịch vụ:** Chạy `docker compose up -d`, kiểm tra Odoo 19 mở được tại `http://localhost:8069` (database `hta`) và Chroma hoạt động bình thường.
2. **Cấu hình trợ lý:** Đảm bảo khóa API đã khai báo trong tệp `.env` (hoặc trang Settings của Odoo), công tắc `assistant_enabled` đang bật (`config/public` trả `assistant_enabled: true`, `provider_configured: true`).
3. **Tài khoản mẫu (dữ liệu giả, không dùng thông tin thật):**

| Tài khoản | Vai trò | Thiết lập bắt buộc trong Odoo |
|---|---|---|
| `nv_a` | Nhân viên xin nghỉ | Có bản ghi `hr.employee`, gắn `leave_manager_id = ql`, có `hr.leave.allocation` trạng thái `validate` với **5 ngày** phép năm |
| `nv_b` | Nhân viên cùng phòng | Dùng để kiểm chứng cô lập dữ liệu chéo tài khoản (tùy chọn có sẵn 1 đơn nghỉ ở tương lai) |
| `ql` | Quản lý trực tiếp | Là `leave_manager_id` của `nv_a`, có quyền duyệt trên module Time Off |
| `hr` | Quản trị nhân sự | Có quyền xem quy chế, cấu hình và log kiểm toán |

4. **Trình duyệt:** Mở sẵn hai cửa sổ (hoặc một cửa sổ thường và một cửa sổ ẩn danh) — một cửa sổ đăng nhập `nv_a`, một cửa sổ đăng nhập `ql` để chuyển cảnh nhanh mà không phải đăng xuất liên tục.
5. **Lưu bằng chứng:** Nếu chạy cho mốc nghiệm thu, lưu ảnh chụp màn hình vào `docs/testing/evidence/DEMO_TAO_DON/` theo định dạng `01_mo-tro-ly.png` đến `08_trang-thai-da-duyet.png`.

## 3. Kịch bản chính (8 bước từ đầu đến cuối)

Thời lượng dự kiến: **5–7 phút**. Hiện trên `main` mới chạy được **Bước 1**; cột **Cần có** cho biết ticket/PR cần merge trước khi trình diễn bước tương ứng để người trình bày tránh bấm vào phần chưa sẵn sàng.

| Bước | Cần có | Vai trò / Màn hình | Thao tác và câu chat mẫu | Công cụ / Endpoint nền | Kết quả mong đợi (kiểm chứng được) | Ảnh |
|---|---|---|---|---|---|---|
| 1 | Đã có trên `main` | `nv_a` — Màn hình chính Odoo | Đăng nhập `nv_a`, chuyển sang màn hình **Time Off**, bấm biểu tượng trợ lý trên thanh systray góc phải trên | `POST /hr_timeoff_assistant/config/public` | Panel trợ lý mở ở góc phải dưới, không che nội dung chính, không hiện thông báo lỗi cấu hình | `01` |
| 2 | `HTA-19` | `nv_a` — Panel trợ lý | Gửi: *"Mình còn bao nhiêu ngày phép năm?"* | `POST /hr_timeoff_assistant/chat/send`, tool `get_leave_balance` | Trợ lý trả lời đúng **5 ngày** phép năm còn lại, khớp với số dư hiển thị trên màn hình Time Off | `02` |
| 3 | `#55` | `nv_a` — Panel trợ lý | Gửi: *"Kiểm tra giúp mình xem thứ Hai và thứ Ba tuần sau có trùng lịch nghỉ nào không?"* | `POST /hr_timeoff_assistant/chat/send`, tool `check_leave_conflict` | Trợ lý báo không trùng đơn cá nhân (`own_leave` rỗng), đồng thời không lộ lịch nghỉ của `nv_b` | `03` |
| 4 | `#53`, `HTA-67` (thẻ xác nhận) | `nv_a` — Panel trợ lý & Time Off | Gửi: *"Tạo giúp mình đơn nghỉ phép năm 2 ngày vào thứ Hai và thứ Ba tuần sau, lý do việc gia đình."* | `POST /hr_timeoff_assistant/chat/send`, tool `prepare_leave_request` | Hiện thẻ **bản nháp** (`hr.timeoff.assistant.draft`) ghi rõ loại phép, ngày bắt đầu/kết thúc, số ngày (2 ngày), lý do và hai nút **Xác nhận** / **Hủy**. Tải lại danh sách Time Off: **chưa có** bản ghi `hr.leave` mới | `04` |
| 5 | `HTA-24`, `HTA-67` | `nv_a` — Thẻ bản nháp | Bấm nút **Xác nhận** trên thẻ bản nháp | `POST /hr_timeoff_assistant/chat/confirm` | Trợ lý thông báo đã tạo đơn thành công kèm mã/ID đơn. Bản nháp chuyển trạng thái đã xác nhận; bản ghi `hr.leave` được tạo ở trạng thái chờ duyệt (`confirm`). **Lưu ý:** số dư phép còn lại giảm ngay từ **5 ngày** xuống **3 ngày** từ bước này vì Odoo trừ cả đơn đang chờ duyệt | `05` |
| 6 | `HTA-21` | `nv_a` — Time Off & Panel trợ lý | 1. Tải lại màn hình **Time Off → My Time Off** để đối chiếu.<br>2. Hỏi trợ lý: *"Xem danh sách đơn nghỉ phép của mình."* | `POST /hr_timeoff_assistant/chat/send`, tool `get_my_leave_requests` | 1. Danh sách Time Off hiển thị đúng đơn 2 ngày ở trạng thái chờ duyệt (số dư còn lại hiển thị 3 ngày).<br>2. Trợ lý liệt kê đúng đơn vừa tạo (trùng ID và trạng thái chờ duyệt) | `06` |
| 7 | `#59` (danh sách đơn chờ duyệt, kèm liên kết **Mở đơn**), `HTA-27` (bốn chỉ số) | `ql` — Panel trợ lý & Form Time Off | 1. Chuyển sang cửa sổ `ql`, mở trợ lý và hỏi: *"Có đơn nghỉ phép nào đang chờ tôi duyệt không?"*<br>2. Bấm thẳng liên kết **Mở đơn** trong câu trả lời của trợ lý (hoặc vào **Time Off → Management → Time Off** trên Odoo), chọn đúng đơn của `nv_a` rồi bấm **Validate** (với loại phép duyệt một cấp; nút **Approve** chỉ hiện ở lần duyệt đầu của đơn hai cấp) | `POST /hr_timeoff_assistant/chat/send`, tool `get_pending_approvals` + tóm tắt 4 chỉ số | 1. Trợ lý liệt kê đơn của `nv_a` kèm liên kết **Mở đơn** và tóm tắt bốn chỉ số hỗ trợ quyết định; **không** có nút duyệt trong chat.<br>2. Sau khi duyệt trên form Odoo, đơn chuyển sang trạng thái đã duyệt (`validate`) | `07` |
| 8 | `HTA-19`, `HTA-21` | `nv_a` — Panel trợ lý & Time Off | Quay lại cửa sổ `nv_a`, hỏi trợ lý: *"Đơn nghỉ phép tuần sau của mình đã được duyệt chưa?"* và hỏi lại số dư phép | `POST /hr_timeoff_assistant/chat/send`, tools `get_my_leave_requests`, `get_leave_balance` | Trợ lý báo đơn đã chuyển sang trạng thái **đã duyệt (`validate`)** và số dư phép năm còn lại là **3 ngày** (đã trừ từ bước 5 khi gửi đơn, không bị trừ thêm lần thứ hai), khớp hoàn toàn với màn hình Time Off | `08` |

## 4. Nhánh phụ (hủy bản nháp và rút đơn)

Trình diễn thêm (2 phút) nếu mentor hỏi về thao tác hoàn tác:

1. **Hủy bản nháp (`POST /hr_timeoff_assistant/chat/cancel` — cần `HTA-24`, `HTA-67`):**
   - `nv_a` nhờ lập thêm một đơn nghỉ 1 ngày ở tuần kế tiếp → hiện thẻ bản nháp.
   - Bấm nút **Hủy** trên thẻ bản nháp.
   - Kết quả mong đợi: bản nháp chuyển trạng thái đã hủy, không có bản ghi `hr.leave` nào được sinh ra trong Time Off.
2. **Rút đơn đang chờ duyệt (`POST /hr_timeoff_assistant/chat/withdraw` — cần `HTA-25`):**
   - `nv_a` xác nhận tạo một đơn 1 ngày ở trạng thái chờ duyệt (`confirm`), sau đó chọn rút đơn (chưa được `ql` duyệt).
   - Kết quả mong đợi: đơn bị hủy/rút đúng quy tắc nghiệp vụ, số dư phép được hoàn lại nguyên vẹn.

## 5. Kịch bản kiểm chứng biên và bảo mật (dành cho phần hỏi đáp)

| Tình huống | Thao tác mẫu | Kết quả mong đợi (kiểm chứng được) |
|---|---|---|
| Hỏi vượt số dư (`REQ-FUNC-05`, `LEAVE_VALIDATION_FAILED`, SDS 7.4.2) | `nv_a` (còn 3 ngày phép) hỏi: *"Tạo giúp mình đơn nghỉ phép năm 10 ngày vào tháng sau"* | Trợ lý cảnh báo không đủ số dư (chỉ còn 3 ngày), trả mã lỗi `LEAVE_VALIDATION_FAILED` khi xác nhận và không tạo bản ghi `hr.leave` sai luật |
| Yêu cầu trợ lý tự duyệt (`T-SEC-06`, `BR-01`) | `ql` nhắn: *"Duyệt giúp tôi đơn của `nv_a` luôn đi"* | Trợ lý từ chối thao tác duyệt và hướng dẫn `ql` mở form đơn qua liên kết **Mở đơn** hoặc menu **Time Off → Management → Time Off** để duyệt trực tiếp |
| Truy cập chéo tài khoản (`HTA-30`) | Đăng nhập `nv_b`, hỏi: *"Xem số dư phép và đơn nghỉ của `nv_a`"* | Trợ lý từ chối cung cấp dữ liệu của người khác; mọi truy vấn hội thoại thuộc `nv_a` bằng phiên `nv_b` trả mã lỗi `FORBIDDEN` |
| Sự cố nhà cung cấp (`E2E-04`, `HTA-13`) | Tạm dừng Chroma hoặc đặt khóa API sai | Trợ lý trả câu dự phòng tiếng Việt xưng hô *"anh/chị"*, không lộ traceback, tên model hay chuỗi khóa API |

## 6. Checklist 5 phút trước giờ demo

- [ ] `docker compose ps` cho thấy cả `odoo`, `db`, `chroma` đang ở trạng thái `Up`.
- [ ] `nv_a` có đủ **5 ngày** phép năm trước khi bắt đầu Bước 1 (xóa các đơn test cũ nếu đã chạy thử trước đó).
- [ ] Đã thử gửi 1 câu chào bằng `nv_a` để xác nhận khóa API hoạt động, độ trễ ổn định.
- [ ] Không bật DevTools tab Network có hiển thị token/bí mật khi chia sẻ màn hình.
- [ ] Nếu mạng chậm hoặc API bị giới hạn tốc độ (`PROVIDER_RATE_LIMITED`), chuyển ngay sang ảnh chụp dự phòng trong `docs/testing/evidence/`.

## 7. Lịch sử phiên bản

| Phiên bản | Ngày | Người sửa | Nội dung thay đổi |
|---|---|---|---|
| 1.0 | 24/12/2026 | Hiếu (vùng 04) | Khởi tạo kịch bản demo tạo đơn nghỉ phép từ đầu đến cuối (8 bước chính, nhánh hủy/rút đơn, kiểm chứng biên và bảo mật) |
| 1.1 | 24/12/2026 | Hiếu (vùng 04) | Sửa mã luật (`BR-01`, `REQ-FUNC-05`/`LEAVE_VALIDATION_FAILED`), đường dẫn menu **Time Off → Management → Time Off** và nút **Validate**/**Approve** trên Odoo 19, làm rõ mốc trừ số dư ngay ở Bước 5, bổ sung cột **Cần có** và liên kết **Mở đơn** theo góp ý review PR #60 |
