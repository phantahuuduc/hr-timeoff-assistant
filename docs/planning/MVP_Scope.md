# MVP & Scope Definition — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Khiêm — vùng 02, Business & Product |
| Phiên bản | 1.0 — 10/12/2026 |
| Nguồn yêu cầu | SRS 1.1: 58 yêu cầu, gồm 34 Must, 18 Should, 6 Could (đã nâng `REQ-DOC-05` lên Should theo POC-13) |
| Tác giả | Khiêm (vùng 02) |
| Người đóng góp | Đức (vùng 01), Đô (vùng 03) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 13/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Mỗi nhóm yêu cầu gắn mã REQ của SRS. Phân loại MoSCoW rõ ràng. Ma trận giá trị/công sức |
| **Understandable** | ✔ | Luồng MVP mô tả bằng kịch bản cụ thể, bảng trong/ngoài phạm vi rõ ràng |
| **Actionable** | ✔ | Nêu rõ làm gì trước, làm gì sau, ranh giới ngoài phạm vi với lý do |
| **Verifiable** | ✔ | Luồng MVP là tiêu chí kiểm tra: chạy được đầu cuối thì đạt |
| **Maintainable** | ✔ | Thay đổi phạm vi ghi vào Decision Log và cập nhật SRS. Chủ sở hữu rõ |

Tài liệu này nêu giá trị cốt lõi và mức ưu tiên. Phạm vi chi tiết của từng tính năng (làm gì, giới hạn, ngoài phạm vi, điều kiện sẵn sàng demo) nằm ở SRS mục 1.2.1.

## 1. Luồng nhỏ nhất chứng minh sản phẩm chạy

Một nhân viên mở trợ lý trong Odoo, hỏi "còn mấy ngày phép năm", nhờ lập đơn 2 ngày, bấm xác nhận; đơn xuất hiện trong Time Off ở trạng thái chờ duyệt; quản lý của người đó thấy đơn khi hỏi trợ lý. Cùng lúc, nhân viên hỏi một câu quy chế và nhận câu trả lời có trích dẫn, hoặc câu "chưa có căn cứ".

Bỏ bất kỳ phần nào trong luồng này thì vi phạm yêu cầu chính thức "AI Chatbot tích hợp trong module Odoo, hỗ trợ một quy trình nghiệp vụ".

## 2. Must have — MVP

Yêu cầu bắt buộc từ đề bài luôn thuộc MVP bất kể công sức.

| Nhóm | Yêu cầu | Giá trị cốt lõi |
|---|---|---|
| Khung module, cấu hình | REQ-CORE-01, 02 | Cài được từ Apps; khai báo khóa API trong Settings |
| Phân quyền, an toàn dữ liệu | REQ-SEC-01 → 05 | Chỉ thấy dữ liệu của mình; không gửi dữ liệu nhạy cảm ra ngoài |
| Hội thoại | REQ-CHAT-01, 02, 07 | Mở từ mọi màn hình; câu dự phòng khi lỗi |
| Ý định | REQ-INT-01, 03 | Ba nhãn; từ chối lịch sự ngoài phạm vi |
| Tài liệu quy chế | REQ-DOC-01 (chỉ DOCX), 02, 03 | Nạp, theo dõi, thay bản cũ |
| Hỏi đáp có trích dẫn | REQ-RAG-01 → 04 | Có nguồn; dưới ngưỡng thì từ chối |
| Công cụ nghiệp vụ | REQ-FUNC-01 → 06 | Số dư, xung đột, lập đơn, xác nhận, xem đơn |
| Mở rộng nghỉ phép | REQ-LEAVE-01 → 03 | Đánh dấu đơn từ trợ lý; cảnh báo vượt số dư; tính ngày theo lịch |
| Phê duyệt | REQ-APPR-01 → 03 | Tóm tắt ngữ cảnh; danh sách đơn chờ; duyệt trên Odoo |
| Nhật ký | REQ-OBS-01 | Truy vết lời gọi công cụ |
| Vận hành | REQ-OPS-01, 02 | Kiểm thử tự động; `docker compose up` |

Tối thiểu về an ninh và lỗi trong MVP: công cụ chạy bằng quyền người dùng; ràng buộc `UNIQUE(leave_id)` bằng `models.Constraint`; thời gian chờ 20 giây; câu dự phòng cho từng loại lỗi ở AI Research mục 7.2.

## 3. Should / Could have

| Mức | Yêu cầu | Ghi chú |
|---|---|---|
| Should | REQ-CORE-03, 04, 05; REQ-CHAT-03, 04; REQ-INT-02; REQ-DOC-04, 06; REQ-RAG-05; REQ-FUNC-07 (rút đơn chờ duyệt), 08; REQ-LEAVE-04, 05; REQ-APPR-04; REQ-OBS-02; REQ-OPS-03, 04 | Làm sau khi luồng MVP chạy đầu cuối |
| Should (mới) | Nhận tệp PDF + REQ-DOC-05 xem trước đoạn | Nâng từ Could vì POC-13: PDF tiếng Việt có thể vỡ dấu, chỉ nhận PDF khi có bước xem trước |
| Could | REQ-CHAT-05, 06; REQ-INT-04; REQ-RAG-06; REQ-OBS-03, 04 | Chỉ làm nếu còn thời gian sau buổi 15 |

## 4. Ngoài phạm vi

| Hạng mục | Lý do loại |
|---|---|
| Duyệt, từ chối đơn qua trợ lý | Quyết định quản trị phải có dấu vết người thật (BR-01) |
| Hủy đơn **đã duyệt** qua trợ lý | Odoo cho phép (POC-11c) nhưng ảnh hưởng số dư và lịch đã chốt; giữ trên giao diện Odoo |
| Chấm công, tính lương | Ngoài quy trình nghỉ phép |
| Cấp phép (allocation) qua trợ lý | HR làm định kỳ trên Odoo; ít giá trị khi đưa vào hội thoại |
| Ứng dụng di động, giọng nói | Chi phí cao, không thuộc yêu cầu chính thức |
| Huấn luyện mô hình riêng | RAG đủ cho quy mô đồ án |
| Tính năng Odoo Enterprise | Baseline là Community |

## 5. Ma trận giá trị / công sức

| | Công sức thấp | Công sức cao |
|---|---|---|
| **Giá trị cao** | **Làm trước:** tra số dư (`get_allocation_data` có sẵn), xem đơn của mình, danh sách đơn chờ duyệt, câu dự phòng, phân quyền dựa trên record rule có sẵn | **Chia nhỏ:** hỏi đáp có trích dẫn (bản đầu chỉ DOCX, một danh mục); lập đơn qua hội thoại (bản đầu: ngày tuyệt đối, sau mới hiểu ngày tương đối); tóm tắt ngữ cảnh cho quản lý |
| **Giá trị thấp** | **Nếu còn thời gian:** câu hỏi gợi ý, nút đánh giá câu trả lời | **Loại:** báo cáo thống kê nâng cao, ngân sách token theo tháng |

## 6. Ai chốt, khi nào

Bản này được nhóm rà soát trước 13/12/2026 và nộp kèm bộ tài liệu. Mọi thay đổi phạm vi sau đó ghi vào `docs/design/Decision_Log.md` và cập nhật SRS.

Rà soát bởi Khiêm, 13/12/2026.
