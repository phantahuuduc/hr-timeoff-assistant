# Business Analysis & Workflow — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Khiêm — vùng 02, Business & Product |
| Phiên bản | 1.0 — 10/12/2026 |
| Liên quan | Project Brief, SRS 1.1 (BR-01…BR-15), Rule ngày lễ và phép năm, Odoo Technical Research |
| Tác giả | Khiêm (vùng 02) |
| Người đóng góp | Đô (vùng 03), Đức (vùng 01) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 13/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Gắn mã BR-01→15 của SRS, mã POC khi nói về hành vi Odoo. Liên kết tới Rule ngày lễ |
| **Understandable** | ✔ | Mô tả quy trình hiện tại trước, rồi mới nói trợ lý thay đổi gì. Có bảng tác nhân và trách nhiệm |
| **Actionable** | ✔ | Luồng nghiệp vụ từng bước, bảng ngoại lệ có phản ứng cụ thể |
| **Verifiable** | ✔ | Mỗi quy tắc có mã POC kiểm chứng trên Odoo 19, ngoại lệ có cách xử lý rõ |
| **Maintainable** | ✔ | Chủ sở hữu rõ, phiên bản, cấu trúc mục, nằm trong repo |

Tài liệu mô tả quy trình nghỉ phép **đang diễn ra** trước, rồi mới nói trợ lý thay đổi điều gì. Phần luật của Odoo đã được kiểm chứng trên Odoo 19 (mã POC trong ngoặc).

## 1. Phạm vi nghiệp vụ

Quy trình từ lúc nhân viên có nhu cầu nghỉ đến lúc đơn được duyệt, từ chối, rút hoặc hủy. Không gồm cấp phép đầu năm (HR làm trên Odoo như hiện tại), chấm công, tính lương.

## 2. Tác nhân và trách nhiệm

| Tác nhân | Trách nhiệm trong quy trình | Không được làm |
|---|---|---|
| Nhân viên | Chọn loại phép, ngày nghỉ; nộp, rút đơn của mình | Xem đơn, số dư của người khác; tự duyệt |
| Quản lý trực tiếp (`leave_manager_id`) | Duyệt hoặc từ chối đơn của cấp dưới | Xem đơn của người không thuộc mình quản lý |
| Cán bộ nhân sự | Ban hành quy chế, cấp phép, duyệt cấp 2 với loại phép cần hai cấp, xử lý ngoại lệ | — |
| Odoo (`hr_holidays`) | Lưu đơn, tính số ngày, kiểm tra số dư và trùng lịch, áp quyền | — |
| Trợ lý (mới) | Trả lời quy chế, đọc dữ liệu trong phạm vi quyền người hỏi, lập bản nháp | Ghi dữ liệu khi chưa có xác nhận; duyệt, từ chối, hủy đơn đã duyệt |

## 3. Quy trình hiện tại (chưa có trợ lý)

Tác nhân → Kích hoạt → Các bước → Luật → Kết quả.

**Kích hoạt:** nhân viên có việc riêng, ốm, hoặc muốn dùng phép năm.

| # | Ai | Làm gì | Ở đâu | Điểm hay hỏng |
|---|---|---|---|---|
| 1 | Nhân viên | Tìm quy định: loại phép nào, mấy ngày, có phải báo trước | File Word trên ổ chung, hỏi đồng nghiệp, nhắn HR | Đọc bản cũ; mỗi người hiểu một kiểu |
| 2 | Cán bộ nhân sự | Trả lời câu hỏi qua chat, email | Ngoài Odoo | Câu hỏi lặp lại; trả lời chậm khi bận |
| 3 | Nhân viên | Mở Time Off, xem số dư | Odoo | Ít dùng Odoo nên không nhớ menu |
| 4 | Nhân viên | Tạo đơn: chọn loại phép, ngày | Odoo `hr.leave` | Chọn sai loại phép; không biết đồng nghiệp đã xin nghỉ trùng |
| 5 | Odoo | Tính số ngày theo lịch làm việc, kiểm tra số dư và trùng lịch; đơn vào trạng thái `confirm` | Odoo | Báo lỗi bằng tiếng Anh, nhân viên không hiểu (POC-04, POC-05) |
| 6 | Quản lý | Mở đơn, quyết định duyệt hay từ chối | Odoo | Không thấy ngay người này đã nghỉ bao nhiêu, phòng có ai nghỉ trùng |
| 7 | Cán bộ nhân sự | Duyệt cấp 2 nếu loại phép yêu cầu (`validation_type = both`) | Odoo | — |
| 8 | Odoo | Đơn thành `validate` hoặc `refuse`, trừ số dư, báo cho nhân viên | Odoo | — |

**Kết quả:** đơn được duyệt hoặc từ chối; số dư cập nhật (POC-07c).

## 4. Điểm nghẽn

| Điểm nghẽn | Bước | Gốc rễ |
|---|---|---|
| Tri thức phân mảnh | 1–2 | Quy chế không có một nguồn tra cứu duy nhất và đáng tin |
| HR là nút cổ chai | 2 | Câu hỏi thường gặp không có kênh tự phục vụ |
| Đơn sai, bị trả | 4–5 | Nhân viên không quen giao diện; lỗi Odoo khó hiểu |
| Duyệt thiếu bối cảnh | 6 | Thông tin nằm ở nhiều màn hình khác nhau |

## 5. Luật nghiệp vụ và dữ liệu chính

### 5.1. Luật do Odoo thực thi (đã kiểm chứng trên Odoo 19)

| Luật | Bằng chứng |
|---|---|
| Đơn mới luôn ở trạng thái `confirm` (chờ duyệt); Odoo 19 không có trạng thái nháp | POC-02 |
| Không vượt số dư với loại phép cần cấp phép | POC-04 |
| Không trùng ngày với đơn khác của chính mình | POC-05 |
| Nhân viên không tự duyệt | POC-03 |
| Chỉ thấy đơn của mình; quản lý thấy đơn của cấp dưới; HR thấy tất cả | POC-06, POC-07 |
| Rút đơn đang chờ = xóa; hủy đơn đã duyệt chỉ khi ngày nghỉ chưa tới | POC-11b, POC-11c |
| Lý do nghỉ của người khác bị ẩn | POC-10b |

### 5.2. Luật của dự án

Mười lăm luật BR-01 đến BR-15 trong SRS chương 8; ba luật mới về phép năm và ngày lễ Việt Nam (BR-13 đến BR-15) do Đô viết chi tiết ở `docs/business/rule-ngay-le-va-phep-nam.md`. Ba luật định hình quy trình mới: trợ lý không duyệt, từ chối, hủy đơn đã duyệt (BR-01); mọi thao tác ghi cần đúng một lần xác nhận (BR-02); quy chế phải có nguồn, không có thì từ chối (BR-04, BR-05).

### 5.3. Dữ liệu được tạo hoặc cập nhật

| Dữ liệu | Model | Tạo / cập nhật bởi |
|---|---|---|
| Đơn nghỉ | `hr.leave` | Odoo, sau khi người dùng xác nhận bản nháp |
| Đánh dấu đơn tạo từ trợ lý | `hr.leave.assistant_origin` | Module |
| Bản nháp chờ xác nhận | `hr.timeoff.assistant.draft` | Module, hết hạn sau 15 phút |
| Hội thoại, tin nhắn | `hr.timeoff.assistant.conversation`, `.message` | Module |
| Tài liệu quy chế, đoạn đã tách | `hr.timeoff.assistant.document`, `.chunk` | HR nạp, module tách |
| Nhật ký gọi công cụ và mô hình | `hr.timeoff.assistant.log` | Module |

## 6. Quy trình mới với trợ lý

Ba làn: Người dùng, Trợ lý, Odoo. Mỗi ô là một bước; chuyển làn là chỗ bàn giao.

### 6.1. Luồng A — Xin nghỉ phép qua hội thoại (UC-03)

| # | Người dùng | Trợ lý | Odoo |
|---|---|---|---|
| 1 | "Thứ hai tuần sau tôi nghỉ phép năm 2 ngày" | | |
| 2 | | Xếp ý định `data_action`; Python đổi "thứ hai tuần sau" thành ngày cụ thể; thiếu thông tin thì hỏi lại | |
| 3 | | Gọi `check_leave_conflict`, `get_leave_balance` bằng quyền người dùng | Trả số dư (`get_allocation_data`), ngày lễ, đơn trùng của chính mình, số đồng nghiệp cùng phòng nghỉ trùng |
| 4 | | Lập bản nháp, hiển thị thẻ xác nhận: loại phép, ngày, số dư sau khi nghỉ, cảnh báo | |
| 5 | Bấm **Xác nhận** hoặc **Hủy** | | |
| 6 | | Kiểm tra bản nháp còn hạn, chưa dùng | Tạo `hr.leave` bằng quyền người dùng; tự áp luật mục 5.1; đơn vào `confirm` |
| 7 | | "Đã gửi đơn nghỉ 21–22/12, đang chờ quản lý duyệt" + liên kết mở đơn | Gửi việc cần làm cho người duyệt |

**Kết quả nghiệp vụ:** đơn đúng loại, đúng số dư ngay lần đầu; người dùng không phải mở menu Time Off.

### 6.2. Luồng B — Hỏi quy chế (UC-01)

| # | Người dùng | Trợ lý | Odoo |
|---|---|---|---|
| 1 | "Nghỉ cưới được mấy ngày?" | | |
| 2 | | Xếp ý định `policy_query`; truy hồi tối đa 5 đoạn từ kho tài liệu | Đọc tài liệu đang hiệu lực |
| 3 | | Từ ngưỡng của mô hình embedding (xem SDS 5.3.3) trở lên: trả lời ngắn kèm tên tài liệu, mục, trang. Dưới ngưỡng: nói chưa có căn cứ, gợi ý hỏi HR | |

### 6.3. Luồng C — Quản lý xem đơn chờ duyệt (UC-05)

| # | Quản lý | Trợ lý | Odoo |
|---|---|---|---|
| 1 | "Có đơn nào chờ tôi duyệt không?" | | |
| 2 | | Gọi `get_pending_approvals` bằng quyền quản lý | Trả đơn `confirm` của cấp dưới (record rule `responsible`) |
| 3 | | Liệt kê đơn kèm bốn chỉ số của REQ-APPR-01: số dư sau đơn, số lần nghỉ trong 90 ngày, số người cùng phòng nghỉ trùng, cảnh báo báo trước nếu có. Các con số do ORM tính, không qua mô hình | Đọc số dư, lịch sử đơn của cấp dưới, `hr.leave.report.calendar` |
| 4 | Mở đơn trong Odoo, tự duyệt hoặc từ chối | Không có công cụ duyệt | `action_approve` / `action_refuse`, ghi dấu vết người duyệt |

## 7. Ngoại lệ

| Ngoại lệ | Xảy ra khi | Hệ thống phản ứng |
|---|---|---|
| Không có dữ liệu | Nhân viên chưa được cấp phép loại đó | Nói rõ chưa có phân bổ, đề nghị liên hệ HR; không đoán số |
| Không đủ quyền | Hỏi số phép, đơn của đồng nghiệp | Công cụ không nhận tham số người khác; trả lời chỉ tra được thông tin của chính mình |
| Người dùng hủy | Bấm Hủy ở thẻ xác nhận | Bản nháp chuyển `cancelled`, không tạo đơn |
| Bản nháp hết hạn | Quá 15 phút chưa xác nhận | Từ chối, đề nghị lập lại |
| Bấm xác nhận hai lần | Mạng gửi lại, bấm đúp | Ràng buộc `UNIQUE(leave_id)` + kiểm tra trạng thái bản nháp; chỉ một đơn được tạo |
| Không có căn cứ | Câu hỏi quy chế không có trong kho | Nói chưa tìm thấy quy định liên quan; không bịa |
| Dịch vụ AI lỗi | Hết hạn mức, sai khóa, quá 20 giây | Câu dự phòng tiếng Việt, hướng dẫn dùng menu Time Off |
| Odoo từ chối tạo đơn | Vượt số dư, trùng ngày, sai ràng buộc | Dịch `ValidationError` sang tiếng Việt, giữ bản nháp để sửa |
| Yêu cầu duyệt / hủy đơn đã duyệt | Người dùng nhờ trợ lý | Không làm; gửi liên kết mở đơn trên Odoo |
| Chưa có hồ sơ nhân viên | Tài khoản đăng nhập chưa gắn bản ghi `hr.employee` | Thông báo hồ sơ nhân sự chưa được thiết lập, đề nghị liên hệ HR |
| Thiếu thông tin tạo đơn | Nhân viên yêu cầu nghỉ nhưng không nêu rõ loại phép hoặc ngày nghỉ | Hỏi lại đúng thông tin còn thiếu; không tự chọn loại phép thay người dùng |
| Kho quy chế trống | Chưa có tài liệu nào ở trạng thái `indexed` | Thông báo kho quy chế chưa có tài liệu, đề nghị liên hệ HR, không gọi mô hình |
| Câu hỏi ngoài phạm vi | Hỏi về lương, thưởng, hợp đồng hoặc chủ đề ngoài nghỉ phép | Từ chối lịch sự, nêu phạm vi hỗ trợ và gợi ý liên hệ HR |
| Vượt hạn mức hỏi | Người dùng gửi quá 60 lượt/giờ | Báo đã đạt giới hạn tạm thời kèm thời điểm hỏi lại, không gọi API AI |

## 8. Thay đổi sau khi có giải pháp

| Trước | Sau |
|---|---|
| Hỏi HR, chờ trả lời | Hỏi trợ lý, có trích dẫn, HR chỉ xử lý câu không có căn cứ |
| Tự tìm menu, tự kiểm tra số dư | Trợ lý đọc số dư và cảnh báo trước khi lập đơn |
| Lỗi Odoo bằng tiếng Anh | Lỗi được diễn giải tiếng Việt kèm cách sửa |
| Quản lý mở nhiều màn hình | Bốn chỉ số hiển thị cùng danh sách đơn chờ |
| Duyệt trên Odoo | **Không đổi** — vẫn duyệt trên Odoo, có dấu vết người duyệt |
