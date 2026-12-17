# Project Brief — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 — Đức (trưởng nhóm), Khiêm, Đô, Tín, Hiếu |
| Chủ sở hữu | Khiêm — vùng 02, Business & Product |
| Phiên bản | 1.0 — 10/12/2026 |
| Module | `hr_timeoff_assistant` cho Odoo 19.0 Community |
| Kho mã | github.com/phantahuuduc/hr-timeoff-assistant |
| Tác giả | Khiêm (vùng 02) |
| Người đóng góp | Đức (vùng 01), Đô (vùng 03) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 13/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Liên kết tới SRS (REQ/NFR/BR), MVP Scope, Decision Log, SDS. Mỗi tính năng gắn mã yêu cầu |
| **Understandable** | ✔ | Tiếng Việt, ngắn gọn, bảng tóm tắt người dùng và phạm vi rõ ràng |
| **Actionable** | ✔ | Nêu rõ luồng MVP, ranh giới trong/ngoài phạm vi, ràng buộc cứng |
| **Verifiable** | ✔ | NFR có ngưỡng đo lường, mỗi yêu cầu có mã để kiểm tra trong Testing Strategy |
| **Maintainable** | ✔ | Có chủ sở hữu, phiên bản, cấu trúc mục rõ ràng, nằm trong repo có kiểm soát phiên bản |

## 1. Tổng quan

HR & Time Off Assistant là một module Odoo cài được từ menu Apps, thêm một trợ lý hội thoại tiếng Việt vào nghiệp vụ nghỉ phép có sẵn của Odoo (`hr_holidays`). Nhân viên hỏi quy chế và số ngày phép bằng câu nói thường, nhờ trợ lý lập đơn nghỉ rồi tự bấm xác nhận. Quản lý xem đơn chờ duyệt kèm bối cảnh. Mọi dữ liệu vẫn nằm trong bảng chuẩn của Odoo, mọi quyết định duyệt vẫn do con người làm.

## 2. Lĩnh vực và người dùng

Lĩnh vực: quản trị nhân sự, cụ thể là nghỉ phép trong doanh nghiệp vừa và nhỏ (50–300 nhân viên) đã dùng Odoo.

| Người dùng | Nhóm quyền Odoo 19 | Cần gì |
|---|---|---|
| Nhân viên | `base.group_user` | Biết quy định, biết còn bao nhiêu ngày phép, nộp đơn đúng ngay lần đầu |
| Quản lý trực tiếp | Được đặt làm `leave_manager_id`; Odoo tự cấp `hr_holidays.group_hr_holidays_responsible` | Duyệt nhanh nhưng đủ căn cứ, không bỏ sót đơn |
| Cán bộ nhân sự | `hr_holidays.group_hr_holidays_user` | Bớt trả lời câu hỏi lặp lại, quản lý tài liệu quy chế |
| Quản trị hệ thống | `base.group_system` | Cấu hình khóa API, giới hạn chi phí, theo dõi nhật ký |

Nhóm quyền đã đối chiếu với mã nguồn Odoo 19 (Odoo Technical Research mục 5.1).

## 3. Vấn đề và mục tiêu

| Vấn đề | Hệ quả | Mục tiêu đo được |
|---|---|---|
| Quy chế nằm rải rác trong file Word, email, quy định miệng | Nhân viên hỏi HR cùng một câu nhiều lần | Trợ lý trả lời đúng, có trích dẫn, ≥ 85% trên 50 câu hỏi mẫu do HR soạn (NFR-06) |
| Nhân viên không nhớ số dư, chọn sai loại phép | Đơn bị trả, phải làm lại | Số dư trợ lý báo khớp 100% với màn hình Time Off (NFR-05) |
| Quản lý duyệt thiếu bối cảnh | Duyệt cảm tính hoặc chậm | Tóm tắt bốn chỉ số trên mỗi đơn chờ duyệt (REQ-APPR-01) |

Lý do vấn đề đáng giải: ba vấn đề trên không có tính năng tương ứng trong Odoo Community. Odoo đã có đầy đủ phần ghi nhận và phê duyệt; cái thiếu là cách để người không quen phần mềm dùng được nó và một nơi tra quy chế đáng tin.

## 4. Trợ lý đóng góp gì

1. **Hỏi đáp quy chế có trích dẫn** — truy hồi đoạn tài liệu HR đã nạp, không có căn cứ thì nói không có.
2. **Thao tác bằng hội thoại** — tra số dư, kiểm tra trùng lịch, lập đơn, xem trạng thái đơn, rút đơn đang chờ. Công cụ chạy bằng quyền của chính người hỏi.
3. **Con người quyết định** — trợ lý chỉ lập bản nháp; đơn chỉ được tạo khi người dùng bấm xác nhận. Trợ lý không duyệt, không từ chối đơn.

## 5. Phạm vi

**Trong phạm vi MVP** (chi tiết ở `docs/planning/MVP_Scope.md`): widget hội thoại trong Odoo, phân loại ý định, kho tài liệu quy chế và hỏi đáp có trích dẫn, các công cụ tra số dư / lập đơn / xem đơn (rút đơn chờ duyệt thuộc mức Should), xác nhận hai bước, danh sách đơn chờ duyệt cho quản lý, phân quyền, nhật ký, cấu hình khóa API, kiểm thử tự động, chạy bằng Docker Compose.

**Ngoài phạm vi:** tự động duyệt hoặc từ chối đơn; hủy đơn đã duyệt qua trợ lý; chấm công, tính lương; ứng dụng di động riêng; tích hợp hệ thống nhân sự khác; giọng nói; huấn luyện mô hình riêng; tính năng của Odoo Enterprise.

**Kết quả mong đợi khi kết thúc khóa:** module cài được trên Odoo 19 Community bằng một lệnh `docker compose up`, demo trực tiếp ba luồng (hỏi quy chế, lập và xác nhận đơn, quản lý xem đơn chờ duyệt), kèm báo cáo và bộ kiểm thử chạy xanh.

## 6. Đối chiếu với yêu cầu chính thức (D3 slide 7)

| Yêu cầu chính thức | Cách dự án đáp ứng |
|---|---|
| AI Chatbot tích hợp trong module Odoo Community cài được | Module `hr_timeoff_assistant`, cài từ Apps |
| Python là ngôn ngữ chính | Toàn bộ backend Python; frontend OWL chỉ cho widget |
| Module hỗ trợ một quy trình nghiệp vụ đã chọn | Quy trình nghỉ phép của `hr_holidays` |
| Baseline Python 3.x, Odoo 19, OpenAI / Claude API | Python 3.12 (ảnh Docker) / 3.13 (POC), Odoo 19.0, nhà cung cấp chọn theo DEC-02 |
| Nhóm tự có khóa API, không commit khóa | Khóa ở `ir.config_parameter` hoặc biến môi trường; `.env` trong `.gitignore` |
| Demo trực tiếp, giải thích mã, báo cáo chi tiết | Buổi 19; mỗi thành viên giải trình phần mình |
