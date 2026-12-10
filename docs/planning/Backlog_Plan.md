# Development Backlog & Project Plan — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đức — vùng 01, Team Leader & Delivery |
| Phiên bản | 1.0 — 10/12/2026 |
| Công cụ theo dõi | Jira, dự án `HTA` (phantahuuduc.atlassian.net). Tệp `backlog.csv` cùng thư mục dùng để nhập vào Jira |
| Khung thời gian | Phát triển từ buổi 5 đến buổi 19 (15 buổi), theo lịch chính thức của môn |

Mốc gắn theo **số buổi học**, không theo ngày, vì ngày cụ thể theo lịch của môn. Cột "Vùng" là vùng chịu trách nhiệm chính: 01 Đức, 02 Khiêm, 03 Đô, 04 Tín, 05 Hiếu (xem `PhanCong_VaiTro_Hi5.md`); người làm có thể là bất kỳ thành viên nào được giao.

## 1. Giai đoạn và mốc

| Buổi | Giai đoạn | Mốc kiểm tra (review point) | Ứng với Sprint trong SRS |
|---|---|---|---|
| 1–4 | Chuẩn bị | Nộp bộ tài liệu trước 13/12; mentor quyết định Readiness Gate | Sprint 0 |
| 5–6 | Nền móng module | Module cài và gỡ được trên Odoo 19; bảng và ràng buộc tạo đúng; CI chạy | Sprint 1 |
| 7–8 | Khung hội thoại | Gõ câu hỏi trong widget, nhận câu trả lời từ mô hình hoặc câu dự phòng | Sprint 2 |
| 9–10 | Kho tri thức | Hỏi quy chế, nhận câu trả lời có trích dẫn từ tài liệu DOCX | Sprint 3 |
| 11–13 | Công cụ nghiệp vụ | **Luồng MVP chạy đầu cuối:** tra số dư → lập đơn → xác nhận → đơn ở Time Off | Sprint 4 |
| 14–15 | Hỗ trợ phê duyệt | Quản lý thấy đơn chờ kèm tóm tắt; bộ lọc dữ liệu nhạy cảm | Sprint 5 |
| 16–17 | Kiểm thử | Kiểm thử chéo tài khoản, đánh giá chất lượng, đường lỗi đều có kết quả | Sprint 5 |
| 18 | Đóng gói | Cài trên máy sạch theo README thành công | Release |
| 19 | Bảo vệ | Demo trực tiếp, báo cáo cuối, giải trình mã | Release |

Ưu tiên dựng module Odoo trước mọi phần AI: buổi 5–6 không có việc nào gọi mô hình.

## 2. Backlog

DoD chung cho mọi việc: mã qua review Pull Request, có test hoặc bằng chứng kiểm tra tay ghi trong PR, tài liệu liên quan được cập nhật, không có khóa API trong commit.

| ID | Việc | Kết quả mong đợi (DoD riêng) | Ưu tiên | Vùng | Phụ thuộc | Buổi | Liên kết |
|---|---|---|---|---|---|---|---|
| HTA-01 | Dựng môi trường bằng Docker Compose | `docker compose up` trên máy sạch: Odoo 19.0, PostgreSQL 16, Chroma 1.5.9 chạy; lệnh ghi trong README | Must | 05 | — | 5 | REQ-OPS-02, POC-15 |
| HTA-02 | Dockerfile kế thừa `odoo:19.0` | Ảnh cài `chromadb-client`, `python-docx`, SDK AI; import được trong `odoo shell` | Must | 05 | HTA-01 | 5 | DEC-03 |
| HTA-03 | Khung module `hr_timeoff_assistant` | Manifest `19.0.1.0.0`; cài và gỡ trên DB trống không lỗi; gỡ không xóa bản ghi `hr.leave` | Must | 05 | HTA-01 | 5 | REQ-CORE-01 |
| HTA-04 | Model hội thoại, tin nhắn, bản nháp, nhật ký | Bảng tạo đúng; `UNIQUE(leave_id)` có trong `pg_constraint` | Must | 03 | HTA-03 | 6 | REQ-SEC-03, DEC-05 |
| HTA-05 | ACL và record rule cho model mới | Mỗi model có dòng ACL; người khác không đọc được hội thoại (T-SEC-02) | Must | 03 | HTA-04 | 6 | REQ-SEC-02, 03 |
| HTA-06 | Trường `assistant_origin` trên `hr.leave` | Kế thừa thêm trường; không ghi đè `create`, `write`, `action_approve` | Must | 03 | HTA-03 | 6 | REQ-LEAVE-01, DEC-11 |
| HTA-07 | Trang cấu hình trong Settings | Nhập khóa API, mô hình, ngưỡng; lưu `ir.config_parameter`; khóa không hiển thị lại dạng rõ | Must | 05 | HTA-03 | 6 | REQ-CORE-02 |
| HTA-08 | Bộ test nền và CI | `TransactionCase` chạy bằng `--test-enable`; GitHub Actions chạy `ruff` và test | Must | 04 | HTA-03 | 6 | REQ-OPS-01, 04 |
| HTA-09 | `LlmClient` và `FakeLlmClient` | Giao diện `generate`, `classify`, `embed`; cài đặt theo DEC-02; bản giả cho test; timeout 20 giây | Must | 03 | HTA-07 | 7 | DEC-02 |
| HTA-10 | Controller `chat/send`, `chat/history` | `type='jsonrpc'`, `auth='user'`; trả JSON `status` + `data`/`error` | Must | 03 | HTA-04 | 7 | REQ-CHAT-02, 03 |
| HTA-11 | Widget OWL ở systray | Mở từ mọi màn hình; gửi và nhận tin nhắn; hiển thị lỗi thân thiện | Must | 03 | HTA-10 | 8 | REQ-CHAT-01 |
| HTA-12 | Phân loại ý định ba nhãn | Mô hình nhỏ trả JSON theo schema; 30 câu mẫu đúng ≥ 90% | Must | 03 | HTA-09 | 8 | REQ-INT-01, 03 |
| HTA-13 | Câu trả lời dự phòng | Mỗi lỗi ở AI Research mục 7.2 có câu tiếng Việt riêng; test bằng `FakeLlmClient` | Must | 04 | HTA-09 | 8 | REQ-CHAT-07 |
| HTA-14 | Tài liệu quy chế, nạp DOCX | Tải DOCX ≤ 20 MB; trạng thái `draft`/`processing`/`indexed`/`failed`; thay bản cũ | Must | 02 | HTA-04 | 9 | REQ-DOC-01→03, DEC-04 |
| HTA-15 | Tách đoạn và tạo embedding | Đoạn 400 token, chồng 60; tiêu đề mục ở đầu đoạn; nạp Chroma theo lô 20 | Must | 03 | HTA-14, HTA-02 | 9 | REQ-RAG-01, 02 |
| HTA-16 | Hỏi đáp có trích dẫn và ngưỡng | k = 5; `distance <= 0.38`; dưới ngưỡng thì từ chối; nguồn bấm mở được | Must | 03 | HTA-15 | 10 | REQ-RAG-03, 04 |
| HTA-17 | Bộ 50 câu hỏi vàng và 20 câu từ chối | Câu hỏi và đáp án soạn từ tài liệu quy chế mẫu | Must | 02 | HTA-14 | 10 | NFR-06, 07 |
| HTA-18 | Sổ đăng ký công cụ, vòng gọi công cụ | Tối đa 3 lượt gọi mô hình; kiểm tra JSON Schema; tắt gọi song song; ghi nhật ký | Must | 03 | HTA-09 | 11 | REQ-FUNC-01, REQ-OBS-01 |
| HTA-19 | `get_leave_balance` | Gọi `get_allocation_data` bằng `env` người dùng; khớp 100% màn hình Time Off trên 30 ca | Must | 03 | HTA-18 | 11 | REQ-FUNC-02, DEC-07 |
| HTA-20 | `check_leave_conflict` | Ngày lễ từ `resource.calendar.leaves`; đồng nghiệp trùng từ `hr.leave.report.calendar` | Must | 03 | HTA-18 | 11 | REQ-FUNC-03, DEC-08 |
| HTA-21 | `get_my_leave_requests` | Tối đa 10 đơn; trạng thái tiếng Việt cho 5 trạng thái Odoo 19 | Must | 03 | HTA-18 | 12 | REQ-FUNC-06 |
| HTA-22 | Chuẩn hóa ngày tương đối bằng Python | "thứ hai tuần sau", "mai", "21/12" ra ngày cụ thể theo múi giờ người dùng; 20 mẫu test | Must | 03 | HTA-18 | 12 | POC-14 |
| HTA-23 | Bản nháp và thẻ xác nhận | `prepare_leave_request` tạo bản nháp hết hạn 15 phút; thẻ hiện loại phép, ngày, số dư sau đơn, cảnh báo | Must | 03 | HTA-19, HTA-20 | 12 | REQ-FUNC-04, REQ-LEAVE-02 |
| HTA-24 | Xác nhận và tạo đơn | Bản nháp còn hạn, chưa dùng; tạo `hr.leave` bằng quyền người dùng; dịch `ValidationError` | Must | 03 | HTA-23 | 13 | REQ-FUNC-05, BR-09 |
| HTA-25 | Rút đơn đang chờ duyệt | Xác nhận hai bước; `unlink` đơn `confirm` của mình; đơn đã duyệt thì hướng dẫn vào Odoo | Should | 03 | HTA-24 | 13 | REQ-FUNC-07, DEC-09 |
| HTA-26 | `get_pending_approvals` | Đơn `confirm` của cấp dưới qua record rule `responsible`; không có công cụ duyệt | Must | 03 | HTA-18 | 14 | REQ-APPR-02, 03 |
| HTA-27 | Tóm tắt ngữ cảnh trên chatter | Bốn chỉ số tính bằng ORM; `message_post` khi đơn vào `confirm` | Must | 02 | HTA-26 | 14 | REQ-APPR-01 |
| HTA-28 | Lọc dữ liệu gửi ra ngoài | `sanitize()` với tên trường Odoo 19; test khẳng định prompt không chứa khóa nào | Must | 04 | HTA-18 | 14 | REQ-SEC-05, NFR-10 |
| HTA-29 | Nhật ký không chứa định danh | Lưu loại thao tác, thời gian, kết quả; không lưu nguyên văn câu hỏi | Must | 04 | HTA-18 | 15 | REQ-SEC-04, BR-11 |
| HTA-30 | Kiểm thử chéo tài khoản | 3 người dùng; mọi công cụ đọc dữ liệu người khác đều rỗng hoặc `AccessError` | Must | 04 | HTA-21, HTA-26 | 16 | NFR-08 |
| HTA-31 | Đánh giá chất lượng trả lời | Chạy 50 câu vàng, 20 câu từ chối; lưu kết quả ở `docs/testing/evidence/` | Must | 04 | HTA-16, HTA-17 | 16 | NFR-06, 07 |
| HTA-32 | Kiểm thử đường lỗi | Tắt Chroma, khóa sai, quá thời gian chờ; nhánh công cụ vẫn chạy | Must | 04 | HTA-13 | 17 | NFR-12 |
| HTA-33 | Dữ liệu demo | Nhân viên, quản lý, loại phép, tài liệu quy chế mẫu nạp bằng data XML | Should | 05 | HTA-24 | 18 | REQ-OPS-03 |
| HTA-34 | Cài trên máy sạch | README cập nhật; một thành viên khác làm theo từ đầu thành công | Must | 05 | HTA-33 | 18 | REQ-OPS-02 |
| HTA-35 | Báo cáo cuối và kịch bản demo | Báo cáo thiết kế, công nghệ, kết quả; kịch bản 3 luồng; video dự phòng | Must | 01 | HTA-34 | 19 | D3 slide 7 |

## 3. Việc trước buổi 5 (không thuộc backlog phát triển)

| Việc | Vùng | Hạn |
|---|---|---|
| Chạy POC-14 với khóa API thật, chốt DEC-02 | 03 | Trước buổi 5 |
| Điền tên thành viên vào bảng chủ sở hữu trong README | 01 | 13/12 |
| Nhập `backlog.csv` vào Jira, gán người | 01 | 13/12 |
| Đăng báo cáo lên nhóm Zalo: link repo, danh sách tài liệu, câu hỏi mở | 01 | 13/12 |

## 4. Rủi ro tiến độ

| Rủi ro | Dấu hiệu sớm | Phản ứng |
|---|---|---|
| Buổi 5–6 trễ vì Docker / Odoo 19 | HTA-01 chưa xong cuối buổi 5 | Cả nhóm dừng việc khác, hỗ trợ vùng 05 |
| Mô hình điền ngày sai | POC-14 dưới 17/20 | HTA-22 làm trước HTA-23; đưa câu sai vào test |
| Hỏi đáp quy chế kém chính xác | HTA-31 dưới 80% | Sửa tài liệu mẫu và cách tách đoạn trước khi đổi mô hình |
| Một thành viên vắng dài | Không có commit 2 buổi liên tiếp | Vùng 01 chia lại việc trong buổi kế tiếp |
