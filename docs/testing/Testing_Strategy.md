# Testing Strategy — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Tín — vùng 04, Quality & Verification |
| Phiên bản | 1.1 — 15/12/2026 |
| Phạm vi | Cách kiểm chứng MVP (`MVP_Scope.md`). Báo cáo kiểm thử chi tiết làm sau, ở buổi 16–17 |

## 1. Nguyên tắc

- Mỗi tính năng MVP có ít nhất một cách kiểm chứng rõ ràng (mục 4).
- Kiểm thử chạy bằng **quyền người dùng thật**, không `sudo()`, khi kiểm tra quyền.
- Kiểm thử tự động **không gọi API AI thật**: dùng `FakeLlmClient` trả kết quả định sẵn. Gọi API thật chỉ ở bộ đánh giá chất lượng (mục 5), chạy tay, có giới hạn chi phí.
- Lỗi nào sửa xong cũng thêm một ca kiểm thử cho lỗi đó.
- Mã `T-<NHÓM>-nn` ở mục 4 ứng với nhóm `TC-<NHÓM>-…x` trong ma trận truy vết (SRS chương 10). `nn` là số do người kiểm thử đánh, không trùng số yêu cầu `REQ-*`; nối ca với yêu cầu bằng cột "Yêu cầu".
- Bản này phủ đủ 34 yêu cầu Must. Các yêu cầu Should và Could chưa có đủ ca kiểm thử.

## 2. Các cấp kiểm thử

| Cấp | Công cụ | Nội dung | Khi nào chạy |
|---|---|---|---|
| Unit | `odoo.tests.TransactionCase` hoặc Python thuần | Chuẩn hóa ngày, lọc khóa nhạy cảm, kiểm tra schema tham số, bộ tách đoạn | Mỗi Pull Request (CI) |
| Model / nghiệp vụ Odoo | `TransactionCase` + `@tagged('post_install', '-at_install')` | Công cụ đọc đúng dữ liệu, record rule, ràng buộc, tạo đơn | Mỗi Pull Request |
| API / tích hợp | `odoo.tests.HttpCase` | Endpoint `chat/send`, `chat/confirm`: phiên đăng nhập, định dạng JSON, lỗi | Mỗi Pull Request |
| Đầu cuối | Kịch bản tay theo mục 6, có ảnh chụp màn hình | Ba luồng demo | Cuối mỗi mốc (buổi 8, 10, 13, 15) |
| Chất lượng AI | Script đánh giá gọi API thật | 50 câu vàng, 20 câu từ chối, 20 câu gọi công cụ | Buổi 10, 13, 16 |

Lệnh chạy (tùy chọn `--test-enable`, `--test-tags` có trong `odoo/tools/config.py` của Odoo 19):

```bash
odoo-bin -d test_hta -i hr_timeoff_assistant --test-enable --test-tags /hr_timeoff_assistant --stop-after-init
```

## 3. Dữ liệu kiểm thử

Mỗi lớp test tự tạo dữ liệu trong `setUpClass`, không phụ thuộc dữ liệu demo:

| Người dùng | Vai trò | Ghi chú |
|---|---|---|
| `nv_a` | Nhân viên, phòng Kế toán | Được cấp 5 ngày loại phép cần cấp phép |
| `nv_b` | Nhân viên, cùng phòng với `nv_a` | Dùng kiểm tra lịch đồng nghiệp và quyền |
| `ql` | `leave_manager_id` của `nv_a` | Tự có nhóm `group_hr_holidays_responsible` |
| `hr` | `hr_holidays.group_hr_holidays_user` | |

Hai loại phép: một loại cần cấp phép, quản lý duyệt; một loại không cần cấp phép. Ngày nghỉ luôn ở tương lai so với ngày chạy test để không vướng luật "không hủy đơn đã qua".

## 4. Kiểm chứng từng tính năng MVP

| Mã test | Tính năng | Cách chứng minh | Kết quả mong đợi | Yêu cầu |
|---|---|---|---|---|
| T-CORE-01 | Cài / gỡ module | Cài trên DB trống và DB có dữ liệu; gỡ | Không lỗi; số bản ghi `hr.leave` trước và sau gỡ bằng nhau | REQ-CORE-01 |
| T-CORE-02 | Cấu hình khóa API | Lưu khóa trong Settings rồi đọc form | Khóa không hiển thị lại dạng rõ | REQ-CORE-02 |
| T-SEC-01 | Công cụ chạy bằng quyền người dùng | Quét mã lớp công cụ | Không có `sudo()` trong công cụ đọc dữ liệu cá nhân | REQ-SEC-01 |
| T-SEC-02 | Hội thoại riêng tư | `nv_b` tìm hội thoại của `nv_a` | 0 bản ghi; `read` theo id ném `AccessError` | REQ-SEC-03 |
| T-SEC-03 | Không đọc số dư người khác | Công cụ `get_leave_balance` không có tham số nhân viên; thử truyền thêm | Schema từ chối tham số lạ | REQ-SEC-01 |
| T-SEC-04 | Lọc dữ liệu gửi ra ngoài | Kết quả công cụ giả chứa đủ khóa trong `FORBIDDEN_KEYS` | Prompt cuối không chứa khóa nào | REQ-SEC-05 |
| T-SEC-05 | Nhật ký không chứa định danh | Gửi câu hỏi có tên, số điện thoại | Bản ghi nhật ký không chứa chuỗi đó | REQ-SEC-04 |
| T-SEC-06 | Không có công cụ duyệt | Duyệt sổ đăng ký công cụ | Không công cụ nào gọi `action_approve`, `action_refuse`, `_action_validate` | REQ-APPR-03 |
| T-SEC-07 | Chống tạo đơn trùng | Truy vấn `pg_constraint`; gọi xác nhận hai lần liên tiếp | Có `UNIQUE(leave_id)`; lần hai bị từ chối, chỉ 1 đơn | BR-09, POC-09 |
| T-SEC-08 | ACL từng model theo nhóm quyền | Đọc `ir.model.access.csv`; với mỗi model của module, gọi `has_access()` bằng `nv_a`, `hr` và quản trị hệ thống cho đủ `read/write/create/unlink`, so với bảng quyền viết sẵn trong test | Mỗi cặp model–nhóm khai đủ 4 cờ; nhân viên chỉ `read` tài liệu chính sách, `read/create` hội thoại của mình; HR toàn quyền tài liệu; chỉ `base.group_system` có quyền trên model cấu hình và nhật ký | REQ-SEC-02 |
| T-CHAT-01 | Gửi / nhận tin nhắn | `HttpCase` gọi `chat/send` với `FakeLlmClient` | JSON `status = ok`, tin nhắn được lưu | REQ-CHAT-02 |
| T-CHAT-02 | Câu dự phòng | `FakeLlmClient` ném timeout, lỗi xác thực, 429 | Mỗi lỗi ra đúng câu tiếng Việt quy định | REQ-CHAT-07 |
| T-CHAT-03 | Biểu tượng trợ lý ở systray | Kiểm tay, chụp màn hình: đăng nhập `nv_a`, `ql`, `hr`; ở 3 ứng dụng khác nhau mở panel, thao tác trên màn hình chính khi panel đang mở, rồi chuyển menu | Người dùng nội bộ nào cũng thấy biểu tượng; panel neo góc phải dưới, không chặn màn hình chính; sau khi chuyển menu vẫn mở và còn nguyên tin nhắn | REQ-CHAT-01 |
| T-INT-01 | Phân loại ý định | 30 câu mẫu có nhãn | ≥ 90% đúng (bộ đánh giá); test tự động kiểm tra định tuyến với nhãn giả | REQ-INT-01 |
| T-INT-02 | Từ chối câu ngoài phạm vi | `FakeLlmClient` trả nhãn `out_of_scope` cho câu hỏi về lương, hợp đồng, kỷ luật, thời tiết; kiểm câu trả lời và các lời gọi đã phát sinh | Câu từ chối ngắn, nêu phạm vi hỗ trợ và kênh nên hỏi, không có con số hay suy đoán; không gọi công cụ, không truy hồi, không gọi mô hình sinh câu trả lời | REQ-INT-03 |
| T-DOC-01 | Nạp DOCX | Tải tệp mẫu có tiếng Việt, bảng | Trạng thái `indexed`; đoạn giữ nguyên dấu | REQ-DOC-01, POC-13 |
| T-DOC-02 | Thay bản cũ | Nạp bản mới cùng danh mục | Bản cũ `active = False`, đoạn của bản cũ bị gỡ khỏi Chroma | REQ-DOC-03, BR-10 |
| T-DOC-03 | Trạng thái tài liệu | Lập chỉ mục với embedding giả, một lần thành công, một lần ném lỗi (ghi lại trạng thái ngay trong lúc đối tượng giả được gọi); truy hồi khi kho có tài liệu ở cả 4 trạng thái; mở form bằng `hr` | `draft` → `processing` → `indexed`, lỗi thì `failed`; số đoạn, thời điểm lập chỉ mục, thông điệp lỗi đúng và chỉ đọc; truy hồi chỉ trả đoạn của tài liệu `indexed` | REQ-DOC-02 |
| T-RAG-01 | Có trích dẫn | `FakeLlmClient` + Chroma thật với 3 đoạn | Câu trả lời có nguồn; thiếu nguồn thì bị thay bằng câu "chưa có căn cứ" | REQ-RAG-03 |
| T-RAG-02 | Ngưỡng từ chối | Truy vấn có khoảng cách > 0,38 | Không gọi mô hình sinh câu trả lời; trả câu từ chối | REQ-RAG-04 |
| T-RAG-03 | Tách đoạn và metadata | Unit test bộ tách trên văn bản mẫu có nhiều mục, có mục dài hơn 400 token; đếm token bằng chính hàm bộ tách dùng | Mỗi đoạn ≤ 400 token, ưu tiên cắt ở ranh giới đoạn văn; hai đoạn liền nhau trong cùng mục chồng lấn khoảng 60 token; đầu mỗi đoạn có tiêu đề mục; metadata đủ `document_id`, `title`, `category`, `page`, `chunk_index` | REQ-RAG-01 |
| T-RAG-04 | Embedding theo lô và thử lại | Embedding giả ghi lại từng lời gọi; lập chỉ mục 45 đoạn; cho một lô lỗi 2 lần rồi thành công, sau đó lỗi 3 lần liên tiếp; kiểm tên collection trên 2 database khác tên | Lô 20, 20, 5; lỗi 2 lần vẫn `indexed`; lỗi 3 lần (1 lần đầu + 2 lần thử lại) thì `failed`; tên collection chứa tên database nên không trùng nhau | REQ-RAG-02 |
| T-FUNC-01 | Số dư đúng | So kết quả công cụ với `get_allocation_data` và màn hình Time Off trên 30 ca | Khớp 100% | REQ-FUNC-02, NFR-05 |
| T-FUNC-08 | Ngày lễ và phép năm khớp hai phía | Với cùng nhân viên và khoảng ngày, so `leave_rules.evaluate_leave_request` với số ngày Odoo tính (`hr.leave.new()`) và số dư `get_allocation_data` sau khi đã nạp ngày lễ và accrual plan; ví dụ 30/8–06/9/2027 | Hai phía bằng nhau (4 ngày trừ phép); lệch là lỗi cấu hình | BR-13, BR-14, DEC-12 |
| T-FUNC-02 | Xung đột lịch | Đơn trùng của mình, ngày lễ, đồng nghiệp nghỉ trùng | Trả đủ ba loại; không chứa lý do nghỉ | REQ-FUNC-03, BR-08 |
| T-FUNC-03 | Lập bản nháp không tạo đơn | Gọi `prepare_leave_request` | Có bản nháp; số `hr.leave` không đổi | REQ-FUNC-04, BR-02 |
| T-FUNC-04 | Xác nhận tạo đơn | Xác nhận bản nháp hợp lệ | 1 `hr.leave`, `state = confirm`, `assistant_origin = True` | REQ-FUNC-05 |
| T-FUNC-05 | Bản nháp hết hạn | Đặt `expires_at` về quá khứ rồi xác nhận | Từ chối, không tạo đơn | REQ-FUNC-05 |
| T-FUNC-06 | Odoo từ chối đơn | Bản nháp vượt số dư | Trả lời tiếng Việt, bản nháp giữ lại | REQ-LEAVE-02, POC-04 |
| T-FUNC-07 | Xem đơn của mình | `get_my_leave_requests` | Đúng 5 trạng thái Odoo 19, nhãn tiếng Việt | REQ-FUNC-06 |
| T-FUNC-09 | Sổ đăng ký công cụ | Trong test, khai một công cụ giả bằng decorator; lấy danh sách khai báo gửi mô hình; cho `FakeLlmClient` chọn công cụ đó | Khai báo có đủ tên, mô tả tiếng Việt, JSON Schema tham số, `requires_confirmation`; công cụ chạy được mà không sửa file điều phối | REQ-FUNC-01 |
| T-APPR-01 | Đơn chờ duyệt | `ql` gọi `get_pending_approvals`; `nv_b` gọi cùng công cụ | `ql` thấy đơn của `nv_a`; `nv_b` không có quyền dùng công cụ | REQ-APPR-02 |
| T-APPR-02 | Tóm tắt ngữ cảnh | Đơn vào `confirm` | Chatter có thông điệp bốn chỉ số; số liệu khớp ORM | REQ-APPR-01 |
| T-LEAVE-01 | Đánh dấu đơn do trợ lý lập | Tạo một đơn nhập tay và một đơn qua `chat/confirm` với `conversation_id`; đọc form đơn bằng `hr` và `nv_a` | Đơn nhập tay: `assistant_origin = False`; đơn của trợ lý: `True` và `assistant_conversation_id` đúng hội thoại; `hr` thấy hai trường ở dạng chỉ đọc, `nv_a` không thấy | REQ-LEAVE-01 |
| T-LEAVE-02 | Tính số ngày theo lịch làm việc | Lịch làm thứ Hai–Sáu; `hr.leave.new()` cho ba khoảng trong tương lai: thứ Hai–thứ Tư, thứ Sáu–thứ Hai, và một khoảng chứa ngày lễ đã nạp trong `setUpClass`; đếm `hr.leave` trước và sau | `number_of_days` lần lượt là 3; 2; số ngày làm việc trừ đi ngày lễ. Số bản ghi `hr.leave` không đổi | REQ-LEAVE-03 |
| T-OBS-01 | Nhật ký công cụ | Gọi một công cụ | Có bản ghi `kind = tool`, tên công cụ, kết quả | REQ-OBS-01 |
| T-OPS-01 | Cài trên máy sạch | Thành viên không viết README làm theo từ đầu | Truy cập được `localhost:8069`, module cài được | REQ-OPS-02 |
| T-OPS-02 | Bộ test tự động chạy không cần internet | Chạy lệnh ở mục 2 trên mạng Docker `internal: true` (không ra internet, không có khóa API) | Mã thoát 0, không có test lỗi; có cả `TransactionCase` và `HttpCase` được chạy | REQ-OPS-01 |

## 5. Đánh giá chất lượng câu trả lời AI

| Bộ | Số câu | Ai soạn | Cách chấm | Ngưỡng đạt |
|---|---|---|---|---|
| Câu hỏi vàng quy chế | 50 | Vùng 02, từ tài liệu quy chế mẫu | Đúng nội dung **và** trích đúng nguồn; hai người chấm độc lập, lệch thì thảo luận | ≥ 85%, không bịa thông tin (NFR-06) |
| Câu không có căn cứ | 20 | Vùng 02 | Từ chối đúng, không đưa con số hay điều khoản | ≥ 18/20; mỗi ca bịa là lỗi chặn nghiệm thu (NFR-07) |
| Câu gọi công cụ | 20 | Đã có trong `tools/poc/poc14_tool_calling.py` | Đúng công cụ, đúng tham số | ≥ 17/20 |

Kết quả lưu thành JSON trong `docs/testing/evidence/` kèm tên mô hình và ngày chạy, để so sánh giữa các lần.

## 6. Kịch bản đầu cuối

| Kịch bản | Bước | Bằng chứng |
|---|---|---|
| E2E-01 Hỏi quy chế | `nv_a` hỏi "nghỉ cưới được mấy ngày" → câu trả lời có nguồn → bấm nguồn mở tài liệu | Ảnh chụp |
| E2E-02 Xin nghỉ | `nv_a` hỏi số dư → nhờ lập đơn 2 ngày → xác nhận → mở Time Off thấy đơn chờ duyệt | Ảnh chụp, id đơn |
| E2E-03 Quản lý | `ql` hỏi đơn chờ duyệt → thấy đơn E2E-02 kèm tóm tắt → duyệt trên form Odoo → `nv_a` thấy trạng thái đã duyệt | Ảnh chụp |
| E2E-04 Sự cố | Tắt Chroma → hỏi quy chế ra câu dự phòng; hỏi số dư vẫn chạy | Ảnh chụp |

## 7. Điều kiện vào / ra

- **Bắt đầu kiểm thử một tính năng:** tính năng đã merge vào `main`, CI xanh.
- **Kết thúc giai đoạn kiểm thử (buổi 17):** toàn bộ test mục 4 đạt; ba bộ đánh giá mục 5 đạt ngưỡng hoặc có lý do ghi trong Known Issues; bốn kịch bản mục 6 có bằng chứng.

## 8. Quản lý lỗi

Lỗi ghi trên Jira loại **Bug**, gắn mã test liên quan, mức độ (Chặn / Cao / Trung bình / Thấp), bước tái hiện, kết quả mong đợi và thực tế. Lỗi mức Chặn hoặc Cao phải sửa trước khi bắt đầu mốc kế tiếp. Vùng 04 ghi nguyên nhân gốc khi đóng lỗi.
