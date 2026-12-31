---
title: "ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)"
---

# **TRỢ LÝ NGHỈ PHÉP & NHÂN SỰ TRÊN NỀN TẢNG ODOO COMMUNITY**

## **TÊN DỰ ÁN: HR & TIME OFF ASSISTANT — Nhóm Hi5**

Áp dụng chuẩn IEEE Std 830-1998 / ISO/IEC/IEEE 29148:2018

| **Thuộc tính tài liệu** | **Giá trị** |
|---|---|
| Mã tài liệu | SDLC-SRS-HI5-TIMEOFF-2026-V1.2 |
| Phiên bản hiện hành | 1.6 |
| Ngày ban hành | 10/12/2026 |
| Quy chuẩn áp dụng | IEEE Std 830-1998; ISO/IEC/IEEE 29148:2018; Scrum Guide |
| Tên module Odoo | `hr_timeoff_assistant` |
| Nền tảng | Odoo Community 19.0 |
| Kho mã nguồn | github.com/phantahuuduc/hr-timeoff-assistant |
| Đơn vị thực hiện | Nhóm Hi5 — Chuyên đề Python, Kiến Vua × ITC |
| Thành viên | Đức (trưởng nhóm, vùng 01) · Khiêm (02) · Đô (03) · Tín (05). Hiếu (04) tham gia tới 12/2026, Đức kiêm vùng 04 |
| Đối tượng sử dụng | Thành viên nhóm phát triển, Tester, Mentor hướng dẫn, Hội đồng nghiệm thu |
| Tác giả | Khiêm (vùng 02), Đô (vùng 03) |
| Người đóng góp | Đức (vùng 01), Hiếu (vùng 04), Tín (vùng 05) |
| Reviewer nội bộ | Đức (vùng 01), Khiêm (vùng 02) |
| Ngày cập nhật cuối | 31/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | 58 REQ có mã duy nhất, Ma trận truy vết (Chương 10) phủ 58/58 yêu cầu tới ca kiểm thử. Mỗi REQ gắn Epic, Sprint, Use Case |
| **Understandable** | ✔ | Chuẩn IEEE 830/29148, có bảng thuật ngữ, bảng tóm tắt mỗi chương, tiếng Việt rõ ràng |
| **Actionable** | ✔ | Product Backlog có Sprint, DoR/DoD, 8 Use Case chi tiết bước, luồng thay thế và ngoại lệ |
| **Verifiable** | ✔ | 20 NFR định lượng (thời gian phản hồi, độ chính xác, tải), mỗi REQ có cách kiểm thử trong Testing Strategy |
| **Maintainable** | ✔ | Change Log có phiên bản, ngày, nội dung thay đổi, người soạn. Cấu trúc mục theo chuẩn IEEE |

## **Lịch sử cập nhật tài liệu (Change Log)**

| **Phiên bản** | **Ngày** | **Nội dung thay đổi chính** | **Người soạn** |
|---|---|---|---|
| 0.1 | 25/11/2026 | Bản nháp đầu tiên: mô tả ý tưởng, 6 nhóm chức năng, 5 use case tóm tắt. | Nhóm Hi5 |
| 1.0 | 09/12/2026 | Cấu trúc lại toàn bộ theo ISO/IEC/IEEE 29148: 58 yêu cầu chức năng thuộc 11 EPIC; 8 use case chi tiết; 20 yêu cầu phi chức năng định lượng; Product Backlog ánh xạ 7 Sprint; Ma trận truy vết phủ 58/58 yêu cầu; bổ sung chương phân chia công việc, tiêu chí nghiệm thu và quản trị rủi ro. | Nhóm Hi5 |
| 1.1 | 10/12/2026 | Chuyển nền tảng sang Odoo 19.0 theo baseline môn học; sửa các điểm đã kiểm chứng sai trên Odoo 19 (vòng đời đơn không có `draft`, nhóm quyền của quản lý trực tiếp, nguồn số dư, rút đơn, lịch đồng nghiệp, `type='jsonrpc'`); nhà cung cấp AI theo DEC-02; MVP nhận DOCX; lộ trình theo buổi học 5–19; phân công theo 5 vùng trách nhiệm. Căn cứ: `docs/research/Odoo_Technical_Research.md` mục 7 và `Feasibility_POC.md`. | Nhóm Hi5 |
| 1.2 | 15/12/2026 | Thêm mục 1.2.1 Phạm vi theo tính năng theo góp ý mentor: Danh sách phạm vi (Scope List) theo nhóm chức năng với In/Out Scope, ưu tiên High/Medium/Low, MVP; gom 58 yêu cầu thành 14 tính năng; với từng tính năng ghi phần trong phạm vi (có giới hạn bằng con số), ngoài phạm vi, căn cứ POC, điều kiện sẵn sàng demo và rủi ro khi demo; thêm danh sách kiểm tra trước buổi demo và các điểm cần nhóm chốt. Không đổi nội dung Chương 5. | Đô (vùng 03), chờ Khiêm (vùng 02) duyệt |
| 1.3 | 20/12/2026 | Theo góp ý mentor: làm rõ chatbot chỉ đề xuất, không tự gửi hay xóa đơn. `submit_leave_request` không khai báo cho mô hình; `cancel_leave_request` chỉ trả thẻ xác nhận; thêm endpoint `chat/withdraw` cho bước rút đơn (UC-04 bước 6–7, Phụ lục A, bảng endpoint, RTM REQ-FUNC-07). | Đô (vùng 03) |
| 1.4 | 23/12/2026 | Đồng bộ 13 điểm lệch giữa SRS với SDS, `Testing_Strategy`, `AGENTS.md` và mã nguồn: sửa cột Mã Test Case sang mã `T-` thật; bỏ `write` kế thừa trên `hr.leave` (`REQ-APPR-04`); cập nhật hợp đồng 5 endpoint (`/chat/send`, `/chat/cancel`, `/chat/withdraw`, `/chat/feedback`, `/config/public`); sửa tên tệp (`prompt_builder.py`, `assistant_document.py`, `tools/approvals.py`), ghi chú `REQ-LEAVE-05` chờ SDS chốt, sửa `draft.compute_warnings()` thành trường `warnings`, và bổ sung model `hr.timeoff.assistant.admin.read.audit` (HTA-52). | Khiêm (vùng 02) |
| 1.5 | 27/12/2026 | Cập nhật mô tả ngưỡng tương đồng (F-06, REQ-RAG-04, UC-01 bước 6a) theo mô hình embedding trong SDS 5.3.3 thay vì ghi cứng 0,62 (HTA-16, DEC-18). | Khiêm (vùng 02) |
| 1.6 | 31/12/2026 | Đồng bộ ngưỡng NFR-06 (43/50) và NFR-07 (18/20) ở mọi chương (HTA-70, PR #95 của Khiêm). Nhóm còn bốn thành viên, Đức kiêm vùng 04. | Khiêm (vùng 02), Đức (vùng 01) |

## **Mục lục**

| **Chương** | **Nội dung** |
|---|---|
| Chương 1 | Giới thiệu tổng quan — mục đích, phạm vi sản phẩm, phạm vi theo 14 tính năng (1.2.1), ranh giới với Odoo, thuật ngữ, tài liệu tham khảo |
| Chương 2 | Mô tả tổng quan hệ thống — bối cảnh, người dùng, ràng buộc công nghệ, giả định |
| Chương 3 | Tác nhân hệ thống |
| Chương 4 | Product Backlog và lộ trình Sprint, Definition of Ready / Done |
| Chương 5 | Yêu cầu chức năng chi tiết — 58 yêu cầu thuộc 11 EPIC |
| Chương 6 | Đặc tả use case chi tiết — 8 use case |
| Chương 7 | Yêu cầu phi chức năng — 20 chỉ tiêu định lượng |
| Chương 8 | Quy tắc nghiệp vụ |
| Chương 9 | Yêu cầu giao diện — người dùng, hợp đồng API, hệ thống ngoài |
| Chương 10 | Ma trận truy vết yêu cầu (RTM) |
| Chương 11 | Phân chia công việc, chiến lược kiểm thử và tiêu chí nghiệm thu |
| Chương 12 | Quản trị rủi ro |
| Phụ lục | Danh mục công cụ nghiệp vụ, bộ câu hỏi kiểm thử mẫu, lịch sử phiên bản |

# **CHƯƠNG 1: GIỚI THIỆU TỔNG QUAN (INTRODUCTION)**

## **1.1. Mục đích tài liệu**

Tài liệu này đặc tả đầy đủ yêu cầu phần mềm của module `hr_timeoff_assistant` — một custom module cài đặt được trên Odoo Community 19, bổ sung lớp trợ lý hội thoại có hỗ trợ trí tuệ nhân tạo cho nghiệp vụ quản lý nghỉ phép. Tài liệu đóng vai trò baseline để nhóm Hi5 triển khai mã nguồn theo quy trình SDLC kết hợp Agile/Scrum, đồng thời là căn cứ để Tester thiết kế bộ kiểm thử và để Hội đồng nghiệm thu đánh giá sản phẩm cuối kỳ.

Khác với một bản mô tả ý tưởng, tài liệu này cung cấp: (1) Product Backlog ánh xạ trực tiếp từng yêu cầu vào Sprint cụ thể; (2) yêu cầu phi chức năng định lượng được, đo bằng công cụ chứ không bằng cảm tính; (3) đặc tả hợp đồng dữ liệu giữa lớp giao diện OWL và lớp controller Odoo theo nguyên tắc contract-first; (4) Ma trận truy vết yêu cầu phục vụ kiểm thử và nghiệm thu; (5) ranh giới rõ ràng giữa phần Odoo Community đã cung cấp sẵn và phần nhóm Hi5 phải tự xây dựng — đây là nội dung mà Hội đồng sẽ chất vấn trước tiên.

## **1.2. Phạm vi sản phẩm (Product Scope)**

`hr_timeoff_assistant` là một module Odoo (addon) cài đặt từ giao diện **Apps**, phụ thuộc các module chuẩn `base`, `hr`, `hr_holidays`, `mail` và `web`. Module không thay thế hay sao chép nghiệp vụ nghỉ phép của Odoo; nó bổ sung một lớp giao tiếp bằng ngôn ngữ tự nhiên tiếng Việt đặt phía trên nghiệp vụ sẵn có, cùng một số mở rộng phục vụ việc trả lời chính xác.

Bài toán cần giải: trong một doanh nghiệp vừa, quy chế nghỉ phép nằm rải rác ở file Word trên ổ chung, email thông báo và quy định miệng của từng phòng ban. Nhân viên muốn biết "nghỉ cưới được mấy ngày, có phải báo trước không, có bị trừ phép năm không" thì phải hỏi HR; HR trả lời lặp đi lặp lại cùng một câu hỏi. Khi cần nộp đơn, nhân viên phải tự mở menu Time Off của Odoo, chọn đúng loại phép, tự kiểm tra số dư và tự biết ngày mình chọn có trùng với đồng nghiệp hay không. Hệ quả là đơn sai loại phép, đơn vượt số dư, đơn trùng lịch nhóm — và HR trở thành điểm nghẽn.

Hệ thống giải quyết bài toán bằng ba khối chức năng: (1) **truy hồi tri thức (RAG)** trên kho tài liệu chính sách do HR nạp lên, trả lời kèm trích dẫn nguồn để người dùng kiểm chứng; (2) **gọi hàm nghiệp vụ (Function Calling)** cho phép trợ lý đọc số dư phép, kiểm tra xung đột lịch, chuẩn bị đơn nghỉ và tra cứu trạng thái đơn thông qua ORM của Odoo, luôn trong phạm vi quyền của chính người đang đăng nhập; (3) **cơ chế con người quyết định (Human-in-the-Loop)** — trợ lý chỉ lập bản nháp và trình bày để người dùng bấm xác nhận, mọi hành vi ghi dữ liệu và mọi quyết định phê duyệt đều do con người thực hiện trên giao diện Odoo chuẩn.

Phạm vi không bao gồm: chấm công và tính lương, tự động phê duyệt đơn, tích hợp hệ thống nhân sự bên thứ ba, ứng dụng di động riêng, và hỗ trợ ngôn ngữ ngoài tiếng Việt và tiếng Anh. Các nội dung này được liệt kê tại mục 1.7. Phạm vi chi tiết của từng tính năng — làm gì, giới hạn đến đâu, cái gì nằm ngoài và khi nào được đưa vào demo — trình bày ở mục 1.2.1.

### **1.2.1. Phạm vi theo tính năng**

Mục 1.2 mô tả phạm vi ở mức sản phẩm; `docs/planning/MVP_Scope.md` nêu giá trị cốt lõi và mức ưu tiên. Mục này đi sâu một bậc. Đầu tiên là **Danh sách phạm vi (Scope List)**: mỗi chức năng một dòng, có nhóm chức năng, mô tả, In/Out Scope, mức ưu tiên High/Medium/Low và MVP. Sau đó, với **từng tính năng**, ghi rõ tính năng làm được gì, giới hạn cụ thể đến đâu, cái gì nằm ngoài, căn cứ khả thi đã kiểm chứng trên Odoo 19, và **điều kiện để tính năng được đưa vào buổi demo**. Chi tiết tiêu chí chấp nhận của từng mã yêu cầu vẫn nằm ở Chương 5; mục này không thay thế Chương 5 mà gom các yêu cầu thành tính năng người dùng nhìn thấy.

**Nguyên tắc demo an toàn.** Một tính năng chỉ được trình diễn khi đạt đủ các ý trong phần "Sẵn sàng demo khi" của nó. Tính năng chưa đạt thì không đưa vào kịch bản, kể cả khi đã viết xong một phần. Ở mọi nhánh, khi dịch vụ ngoài hỏng, trợ lý phải trả câu dự phòng tiếng Việt (F-03) chứ không để lộ lỗi kỹ thuật, nên một sự cố mạng trong lúc demo vẫn là một kịch bản trình bày được chứ không phải một lần "chết" màn hình.

#### **Danh sách phạm vi (Scope List)**

Bảng dưới đây là danh sách phạm vi theo yêu cầu chuẩn bị buổi D6: mỗi dòng là một chức năng cụ thể, gắn với nhóm chức năng, có mô tả và kết quả mong đợi, phạm vi thực hiện, mức ưu tiên và việc có thuộc MVP hay không.

- **Phạm vi:** *In* = nhóm sẽ thực hiện và bàn giao; *Out* = ngoài phạm vi thực hiện.
- **Ưu tiên:** *High* = Must have, *Medium* = Should have, *Low* = Could have (thang MoSCoW ở Chương 5). Mọi chức năng *High* đều thuộc MVP; *Medium* làm sau khi luồng MVP chạy đầu cuối; *Low* chỉ làm nếu còn thời gian sau buổi 15 (`MVP_Scope.md` mục 3).
- **Mã YC:** truy vết sang Chương 5 và Ma trận truy vết Chương 10. 58 dòng *In* ứng đúng 58 yêu cầu; các dòng *Out* lấy từ mục 1.7, `MVP_Scope.md` mục 4 và phần "Ngoài phạm vi" của từng tính năng bên dưới.

| **Nhóm chức năng** | **Chức năng** | **Mô tả và kết quả mong đợi** | **Phạm vi** | **Ưu tiên** | **MVP** | **Mã YC** |
|---|---|---|---|---|---|---|
| F-01 Cài đặt và cấu hình | Cài, gỡ module từ Apps | Module `19.0.1.0.0` cài được trên DB trống và DB có dữ liệu nhân sự; gỡ không để bảng mồ côi, không xóa bản ghi `hr.leave` | In | High | Có | REQ-CORE-01 |
| F-01 Cài đặt và cấu hình | Cấu hình khóa API và mô hình | Trang Settings → Nhân sự → Trợ lý nghỉ phép: nhập khóa (không hiện lại), chọn mô hình, `temperature`, `max_output_tokens`; chưa có khóa thì widget mời liên hệ quản trị | In | High | Có | REQ-CORE-02 |
| F-01 Cài đặt và cấu hình | Kiểm tra kết nối mô hình | Nút bấm báo thành công kèm tên mô hình và thời gian phản hồi, hoặc nguyên nhân lỗi đã diễn giải | In | Medium | Không | REQ-CORE-03 |
| F-01 Cài đặt và cấu hình | Bật, tắt từng công cụ | Công cụ bị tắt không được gửi cho mô hình; tắt công cụ ghi dữ liệu thì trợ lý vẫn tra cứu và báo rõ chức năng đang tắt | In | Medium | Không | REQ-CORE-04 |
| F-01 Cài đặt và cấu hình | Hạn mức lượt hỏi | Mặc định 60 lượt/người/giờ; vượt thì báo thời điểm được hỏi lại, không gọi nhà cung cấp, ghi nhật ký `rate_limited` | In | Medium | Không | REQ-CORE-05 |
| F-01 Cài đặt và cấu hình | Cấu hình riêng theo công ty hoặc theo người dùng | Một cấu hình chung cho cả cơ sở dữ liệu | Out | — | — | — |
| F-02 Phân quyền và bảo vệ dữ liệu | Công cụ chạy bằng quyền người hỏi | Không dùng `sudo()`; hỏi dữ liệu người khác thì bị từ chối và nhật ký ghi một lần từ chối | In | High | Có | REQ-SEC-01 |
| F-02 Phân quyền và bảo vệ dữ liệu | ACL cho model mới | Đủ bốn cờ đọc/ghi/tạo/xóa cho từng cặp model–nhóm theo ma trận SDS mục 8.1 | In | High | Có | REQ-SEC-02 |
| F-02 Phân quyền và bảo vệ dữ liệu | Hội thoại riêng tư | Record rule theo `user_id`; gọi controller với hội thoại của người khác thì trả lỗi quyền | In | High | Có | REQ-SEC-03 |
| F-02 Phân quyền và bảo vệ dữ liệu | Nhật ký không chứa định danh | Che trường nhạy cảm, không lưu nguyên văn câu hỏi; khóa API không xuất hiện trong log | In | High | Có | REQ-SEC-04 |
| F-02 Phân quyền và bảo vệ dữ liệu | Lọc dữ liệu gửi ra ngoài | Prompt không chứa họ tên đầy đủ, mã nhân viên, email, số căn cước, lương; có kiểm thử đơn vị | In | High | Có | REQ-SEC-05 |
| F-02 Phân quyền và bảo vệ dữ liệu | Tra số dư, đơn của người khác qua trợ lý | Kể cả HR cũng dùng giao diện Time Off chuẩn, không qua trợ lý | Out | — | — | — |
| F-02 Phân quyền và bảo vệ dữ liệu | Tiết lộ lý do nghỉ của đồng nghiệp | Lịch nghỉ nhóm chỉ có họ tên và khoảng ngày (BR-08) | Out | — | — | — |
| F-03 Cửa sổ hội thoại | Mở trợ lý từ mọi màn hình | Biểu tượng ở systray; khung neo góc phải dưới, giữ trạng thái khi chuyển menu | In | High | Có | REQ-CHAT-01 |
| F-03 Cửa sổ hội thoại | Gửi câu hỏi, nhận câu trả lời | `chat/send` trả câu trả lời, trích dẫn, hành động chờ xác nhận; ô nhập khóa khi chờ; chặn tin rỗng | In | High | Có | REQ-CHAT-02 |
| F-03 Cửa sổ hội thoại | Lịch sử hội thoại | Tối đa 50 tin gần nhất; mở lại trong ngày thì khôi phục phiên gần nhất | In | Medium | Không | REQ-CHAT-03 |
| F-03 Cửa sổ hội thoại | Hiểu câu hỏi nối tiếp | Gửi kèm tối đa 6 lượt gần nhất; vượt thì tóm tắt lượt cũ | In | Medium | Không | REQ-CHAT-04 |
| F-03 Cửa sổ hội thoại | Câu hỏi gợi ý | Phiên mới có lời chào và bốn gợi ý, bấm vào thì điền sẵn ô nhập | In | Low | Không | REQ-CHAT-05 |
| F-03 Cửa sổ hội thoại | Đánh giá câu trả lời | Hai nút đánh giá, ô ghi chú khi chọn "chưa đúng"; HR xem tổng hợp theo tuần | In | Low | Không | REQ-CHAT-06 |
| F-03 Cửa sổ hội thoại | Câu trả lời dự phòng khi có sự cố | Lỗi nhà cung cấp, quá 20 giây, vượt hạn mức → câu tiếng Việt kèm hướng dẫn thao tác thủ công; mã lỗi chỉ ghi log | In | High | Có | REQ-CHAT-07 |
| F-03 Cửa sổ hội thoại | Ứng dụng di động riêng, nhập bằng giọng nói | Chạy trên giao diện web đáp ứng của Odoo | Out | — | — | — |
| F-03 Cửa sổ hội thoại | Gửi tệp trong khung hội thoại, hiển thị chảy chữ | Câu trả lời hiện khi đã xong; tệp tải ở form tài liệu (F-05) | Out | — | — | — |
| F-04 Hiểu câu hỏi và điều phối | Phân loại ba ý định | `policy_query`, `data_action`, `out_of_scope` ở dạng JSON; sai định dạng coi là `out_of_scope` | In | High | Có | REQ-INT-01 |
| F-04 Hiểu câu hỏi và điều phối | Câu hỏi hỗn hợp | Chạy nhánh dữ liệu rồi nhánh quy chế, ghép một câu trả lời tách rõ hai phần | In | Medium | Không | REQ-INT-02 |
| F-04 Hiểu câu hỏi và điều phối | Từ chối câu hỏi ngoài phạm vi | Từ chối ngắn gọn, nêu trợ lý làm được gì, gợi ý kênh phù hợp; không trả lời về lương, hợp đồng, kỷ luật | In | High | Có | REQ-INT-03 |
| F-04 Hiểu câu hỏi và điều phối | Thống kê ý định | Phân bố ba nhãn theo tuần; 20 câu gần nhất bị xếp ngoài phạm vi | In | Low | Không | REQ-INT-04 |
| F-04 Hiểu câu hỏi và điều phối | Sổ đăng ký công cụ | Công cụ khai báo tên, mô tả, JSON Schema, cờ cần xác nhận; tham số mô hình trả về được kiểm tra trước khi chạy | In | High | Có | REQ-FUNC-01 |
| F-04 Hiểu câu hỏi và điều phối | Mô hình tự sinh lệnh ORM, SQL hay mã | Trợ lý chỉ dùng 11 công cụ ở Phụ lục A | Out | — | — | — |
| F-05 Quản trị tài liệu quy chế | Tải tài liệu quy chế | DOCX tối đa 20 MB, kèm tiêu đề, danh mục, ngày hiệu lực; định dạng khác bị từ chối | In | High | Có (chỉ DOCX) | REQ-DOC-01 |
| F-05 Quản trị tài liệu quy chế | Trạng thái xử lý tài liệu | `draft` → `processing` → `indexed` / `failed`; hiện số đoạn, thời điểm, lỗi; chỉ `indexed` mới được dùng | In | High | Có | REQ-DOC-02 |
| F-05 Quản trị tài liệu quy chế | Thay bản quy chế cũ | Bản mới cùng danh mục được lập chỉ mục thì bản cũ bị vô hiệu hóa và gỡ khỏi kho vector | In | High | Có | REQ-DOC-03 |
| F-05 Quản trị tài liệu quy chế | Lập chỉ mục lại | Nút bấm xóa đoạn cũ rồi tách và sinh embedding lại, chạy nền | In | Medium | Không | REQ-DOC-04 |
| F-05 Quản trị tài liệu quy chế | Xem trước đoạn đã tách, nhận PDF | Tab liệt kê từng đoạn kèm số từ, trang nguồn; PDF chỉ nhận khi qua bước xem trước (POC-13) | In | Medium | Không | REQ-DOC-05 |
| F-05 Quản trị tài liệu quy chế | Lập chỉ mục định kỳ | Tác vụ 30 phút xử lý tối đa 5 tài liệu chờ; thất bại 3 lần thì báo HR | In | Medium | Không | REQ-DOC-06 |
| F-05 Quản trị tài liệu quy chế | PDF scan, ảnh chụp (OCR) | Chỉ nhận tài liệu có lớp văn bản | Out | — | — | — |
| F-05 Quản trị tài liệu quy chế | Đồng bộ từ Google Drive, SharePoint | HR tải tệp lên thủ công | Out | — | — | — |
| F-06 Hỏi đáp quy chế có trích dẫn | Tách đoạn tài liệu | Khoảng 400 token, chồng lấn 60; tiêu đề mục ở đầu đoạn; metadata đủ để trích dẫn | In | High | Có | REQ-RAG-01 |
| F-06 Hỏi đáp quy chế có trích dẫn | Sinh embedding và lưu kho vector | Theo lô 20 đoạn, thử lại tối đa 2 lần; ChromaDB, collection theo tên cơ sở dữ liệu | In | High | Có | REQ-RAG-02 |
| F-06 Hỏi đáp quy chế có trích dẫn | Trả lời kèm trích dẫn | Lấy 5 đoạn gần nhất; câu trả lời có tên tài liệu và số trang, bấm mở được tài liệu gốc | In | High | Có | REQ-RAG-03 |
| F-06 Hỏi đáp quy chế có trích dẫn | Từ chối khi không có căn cứ | Độ tương đồng dưới ngưỡng của mô hình embedding (xem SDS 5.3.3) thì nói chưa tìm thấy quy định, không đưa con số hay điều khoản | In | High | Có | REQ-RAG-04 |
| F-06 Hỏi đáp quy chế có trích dẫn | Câu trả lời ngắn gọn | Tối đa 150 từ, gạch đầu dòng khi liệt kê, chỉ dùng thông tin trong ngữ cảnh | In | Medium | Không | REQ-RAG-05 |
| F-06 Hỏi đáp quy chế có trích dẫn | Thống kê đoạn được trích dẫn | Xếp hạng 10 tài liệu và 10 đoạn được trích nhiều nhất | In | Low | Không | REQ-RAG-06 |
| F-06 Hỏi đáp quy chế có trích dẫn | Trả lời từ kiến thức chung hoặc luật khi tài liệu công ty không có; tư vấn pháp lý | Chỉ trả lời từ tài liệu đã nạp (BR-04) | Out | — | — | — |
| F-06 Hỏi đáp quy chế có trích dẫn | Huấn luyện mô hình riêng (fine-tuning) | Dùng mô hình thương mại qua API và RAG | Out | — | — | — |
| F-07 Tra số dư phép | Tra số dư phép | Theo từng loại phép: đã cấp, đã dùng, đang chờ duyệt, còn lại, đơn vị; lấy từ `get_allocation_data()`, khớp 100% dashboard Time Off | In | High | Có | REQ-FUNC-02 |
| F-07 Tra số dư phép | Dự báo số dư tương lai | Chỉ trả số dư hiện hành theo Odoo | Out | — | — | — |
| F-07 Tra số dư phép | Cấp hoặc điều chỉnh phân bổ phép qua trợ lý | HR làm định kỳ trên Odoo | Out | — | — | — |
| F-08 Kiểm tra khoảng ngày định nghỉ | Kiểm tra xung đột lịch | Hiểu ngày tiếng Việt ("thứ Hai tuần sau", "mai", "20/12"); trả số ngày làm việc, ngày lễ trong khoảng, đơn trùng của mình, số đồng nghiệp cùng phòng nghỉ | In | High | Có | REQ-FUNC-03 |
| F-08 Kiểm tra khoảng ngày định nghỉ | Tính số ngày theo lịch làm việc | Số ngày do Odoo tính bằng `hr.leave.new()`, không tạo bản ghi; không đếm cuối tuần và ngày lễ | In | High | Có | REQ-LEAVE-03 |
| F-08 Kiểm tra khoảng ngày định nghỉ | Đơn nửa ngày, đơn theo giờ | Đề xuất ngoài MVP, chờ nhóm chốt (xem "Điểm cần nhóm chốt") | Out | — | — | — |
| F-08 Kiểm tra khoảng ngày định nghỉ | Tự sinh lịch trực thay thế | Đề xuất mở rộng (mục 1.7) | Out | — | — | — |
| F-09 Lập đơn nghỉ có xác nhận | Lập bản nháp và thẻ xác nhận | Bản nháp nội bộ, chưa tạo `hr.leave`; thẻ hiện loại phép, ngày, số ngày, lý do, nút Xác nhận/Hủy; hết hạn sau 15 phút | In | High | Có | REQ-FUNC-04 |
| F-09 Lập đơn nghỉ có xác nhận | Xác nhận và tạo đơn | Tạo `hr.leave` ở trạng thái chờ duyệt bằng quyền người gọi; xác nhận lần hai không tạo đơn trùng; Odoo từ chối thì báo lý do tiếng Việt | In | High | Có | REQ-FUNC-05 |
| F-09 Lập đơn nghỉ có xác nhận | Đánh dấu đơn tạo từ trợ lý | Trường `assistant_origin`, `assistant_conversation_id` chỉ-đọc trên form đơn cho HR | In | High | Có | REQ-LEAVE-01 |
| F-09 Lập đơn nghỉ có xác nhận | Cảnh báo vượt số dư | Thẻ xác nhận nêu số dư và số ngày thiếu trước khi gửi | In | High | Có | REQ-LEAVE-02 |
| F-09 Lập đơn nghỉ có xác nhận | Nhắc số ngày báo trước | Loại phép có `min_notice_days`; nộp muộn thì cảnh báo kèm trích dẫn quy chế | In | Medium | Không | REQ-LEAVE-04 |
| F-09 Lập đơn nghỉ có xác nhận | Gửi đơn không qua bước xác nhận | Mọi thao tác ghi đều cần người dùng bấm xác nhận (BR-02) | Out | — | — | — |
| F-09 Lập đơn nghỉ có xác nhận | Lập đơn hộ người khác, sửa đơn đã gửi | Muốn đổi thì rút đơn chờ duyệt rồi lập lại | Out | — | — | — |
| F-09 Lập đơn nghỉ có xác nhận | Đính kèm giấy tờ qua hội thoại | Đính kèm trên form đơn của Odoo | Out | — | — | — |
| F-10 Theo dõi và rút đơn | Xem đơn của mình | Tối đa 10 đơn gần nhất: mã đơn, loại phép, khoảng ngày, số ngày, trạng thái tiếng Việt, người đang chờ duyệt | In | High | Có | REQ-FUNC-06 |
| F-10 Theo dõi và rút đơn | Rút đơn đang chờ duyệt | Đơn `confirm`/`validate1` của chính mình, xóa bằng quyền người gọi, có xác nhận hai bước | In | Medium | Không | REQ-FUNC-07 |
| F-10 Theo dõi và rút đơn | Thông báo kết quả duyệt | Đơn từ trợ lý được duyệt hoặc từ chối thì người nộp nhận thông báo; trợ lý nhắc ở lần mở kế tiếp | In | Medium | Không | REQ-APPR-04 |
| F-10 Theo dõi và rút đơn | Hủy đơn đã duyệt qua trợ lý | Người dùng tự hủy trên form đơn (BR-01, DEC-09) | Out | — | — | — |
| F-11 Ngày lễ và lịch nghỉ nhóm | Ngày lễ và đồng nghiệp đang nghỉ | Ngày lễ theo lịch công ty; đồng nghiệp cùng phòng đang hoặc sắp nghỉ, chỉ họ tên và khoảng ngày, không tính đơn bị từ chối | In | Medium | Không | REQ-FUNC-08 |
| F-11 Ngày lễ và lịch nghỉ nhóm | Cảnh báo nhiều người nghỉ cùng lúc | Vượt 30% quân số phòng ban thì gắn nhãn cảnh báo và báo quản lý; không chặn tạo đơn | In | Medium | Không | REQ-LEAVE-05 |
| F-11 Ngày lễ và lịch nghỉ nhóm | Thêm, sửa ngày lễ qua hội thoại | Ngày lễ do quản trị nạp vào lịch công ty | Out | — | — | — |
| F-12 Hỗ trợ người duyệt | Tóm tắt ngữ cảnh cho người duyệt | Chatter của đơn có bốn chỉ số: số dư sau đơn, số lần nghỉ 90 ngày, đồng nghiệp nghỉ trùng, cảnh báo báo trước; sinh bằng ORM, không qua mô hình | In | High | Có | REQ-APPR-01 |
| F-12 Hỗ trợ người duyệt | Danh sách đơn chờ tôi duyệt | Chỉ cho quản lý nghỉ phép: tên nhân viên, loại phép, khoảng ngày, số ngày, số ngày đã chờ | In | High | Có | REQ-APPR-02 |
| F-12 Hỗ trợ người duyệt | Phê duyệt trên giao diện Odoo chuẩn | Hỏi trợ lý duyệt thì nhận liên kết mở đơn; không có đường mã nào gọi hàm duyệt từ lớp công cụ | In | High | Có | REQ-APPR-03 |
| F-12 Hỗ trợ người duyệt | Duyệt, từ chối hoặc tự động phê duyệt qua trợ lý | Quyết định phê duyệt thuộc về con người (BR-01) | Out | — | — | — |
| F-13 Nhật ký, chi phí, thống kê | Nhật ký gọi công cụ | Người dùng, công cụ, tham số đã lọc, kết quả, mã lỗi, thời lượng, phiên; lọc được; không ai xóa tay | In | High | Có | REQ-OBS-01 |
| F-13 Nhật ký, chi phí, thống kê | Theo dõi token và chi phí | Token vào/ra từng lượt; tổng và chi phí quy đổi theo ngày, theo loại tác vụ | In | Medium | Không | REQ-OBS-02 |
| F-13 Nhật ký, chi phí, thống kê | Ngân sách token theo tháng | Báo ở 80%; đạt 100% thì chỉ còn tra cứu bằng công cụ | In | Low | Không | REQ-OBS-03 |
| F-13 Nhật ký, chi phí, thống kê | Báo cáo sử dụng | Theo tuần: lượt hỏi, người dùng, ý định, tỷ lệ có nguồn, số đơn qua trợ lý, đánh giá; xuất bảng tính | In | Low | Không | REQ-OBS-04 |
| F-13 Nhật ký, chi phí, thống kê | Tích hợp công cụ giám sát ngoài | Dùng nhật ký và logger chuẩn của Odoo | Out | — | — | — |
| F-14 Kiểm thử, đóng gói, triển khai | Bộ kiểm thử tự động | `TransactionCase`, `HttpCase`; thay mô hình bằng `FakeLlmClient`; chạy xanh không cần internet | In | High | Có | REQ-OPS-01 |
| F-14 Kiểm thử, đóng gói, triển khai | Dựng môi trường một lệnh | `docker compose up`: Odoo 19.0, PostgreSQL 16, ChromaDB 1.5.9; `.env.example` không chứa giá trị thật | In | High | Có | REQ-OPS-02 |
| F-14 Kiểm thử, đóng gói, triển khai | Dữ liệu demo | 8 nhân viên, 2 phòng ban, phân bổ phép, 3 tài liệu quy chế, đơn ở nhiều trạng thái; chỉ nạp ở chế độ demo | In | Medium | Không | REQ-OPS-03 |
| F-14 Kiểm thử, đóng gói, triển khai | Kiểm tra tự động trên GitHub | GitHub Actions chạy `ruff` và bộ test; PR đỏ không được merge; `main` cần một lượt review | In | Medium | Không | REQ-OPS-04 |
| F-14 Kiểm thử, đóng gói, triển khai | Triển khai lên máy chủ công khai, đám mây | Bàn giao chạy cục bộ bằng Docker Compose | Out | — | — | — |
| F-14 Kiểm thử, đóng gói, triển khai | Odoo Enterprise, Odoo khác 19.0 | Baseline là Odoo 19.0 Community (DEC-01) | Out | — | — | — |
| Ngoài sản phẩm | Chấm công và tính lương | `hr_attendance`, `hr_payroll` không thuộc quy trình nghỉ phép | Out | — | — | — |
| Ngoài sản phẩm | Tích hợp hệ thống nhân sự bên thứ ba | SAP SuccessFactors, Workday, Base.vn | Out | — | — | — |
| Ngoài sản phẩm | Ngôn ngữ ngoài tiếng Việt và tiếng Anh | Giao diện và câu trả lời tiếng Việt | Out | — | — | — |

Tổng hợp: 58 chức năng *In* (34 High thuộc MVP, 18 Medium, 6 Low) và các chức năng *Out* liệt kê ở trên.

#### **Bảng tổng hợp**

58 yêu cầu của Chương 5 được gom thành 14 tính năng. Cột "Demo bảo vệ" đánh dấu tính năng thuộc bốn kịch bản bắt buộc ở mục 11.3.

| **Mã** | **Tính năng** | **Người dùng** | **Yêu cầu** | **M / S / C** | **Use case** | **Căn cứ khả thi** | **Demo bảo vệ** |
|---|---|---|---|---|---|---|---|
| F-01 | Cài đặt và cấu hình trợ lý | Quản trị hệ thống | REQ-CORE-01→05 | 2 / 3 / 0 | UC-07 | Khung module dựng thử 15/12 trên Odoo 19: cài, gỡ, test xanh | Có (mở đầu) |
| F-02 | Phân quyền và bảo vệ dữ liệu | Mọi vai trò | REQ-SEC-01→05 | 5 / 0 / 0 | UC-02 | POC-03, POC-06, POC-10 | Có (lồng trong F-07) |
| F-03 | Cửa sổ hội thoại và câu dự phòng | Nhân viên | REQ-CHAT-01→07 | 3 / 2 / 2 | UC-01→04, UC-08 | `FakeLlmClient` mô phỏng lỗi (HTA-9) | Có (kịch bản lỗi) |
| F-04 | Hiểu câu hỏi và điều phối | Hệ thống | REQ-INT-01→04, REQ-FUNC-01 | 3 / 1 / 1 | UC-08 | POC-14 **chưa thử** (chờ khóa API) | Có |
| F-05 | Quản trị tài liệu quy chế | Cán bộ nhân sự | REQ-DOC-01→06 | 3 / 3 / 0 | UC-06 | POC-12, POC-13 (DOCX đạt, PDF không đạt) | Chuẩn bị trước |
| F-06 | Hỏi đáp quy chế có trích dẫn | Nhân viên | REQ-RAG-01→06 | 4 / 1 / 1 | UC-01 | POC-12 | Có |
| F-07 | Tra số dư phép | Nhân viên | REQ-FUNC-02 | 1 / 0 / 0 | UC-02 | POC-01, POC-17 | Có |
| F-08 | Kiểm tra khoảng ngày định nghỉ | Nhân viên | REQ-FUNC-03, REQ-LEAVE-03 | 2 / 0 / 0 | UC-03 | POC-08, POC-16; bộ chuẩn hóa ngày (HTA-22) | Có (trong F-09) |
| F-09 | Lập đơn nghỉ qua hội thoại có xác nhận | Nhân viên | REQ-FUNC-04, 05, REQ-LEAVE-01, 02, 04 | 4 / 1 / 0 | UC-03 | POC-02, POC-04, POC-05, POC-09, POC-16 | Có |
| F-10 | Theo dõi và rút đơn | Nhân viên | REQ-FUNC-06, 07, REQ-APPR-04 | 1 / 2 / 0 | UC-04 | POC-11, POC-11b | Nếu kịp |
| F-11 | Ngày lễ và lịch nghỉ của nhóm | Nhân viên, Quản lý | REQ-FUNC-08, REQ-LEAVE-05 | 0 / 2 / 0 | UC-03, UC-05 | POC-08, POC-10 | Nếu kịp |
| F-12 | Hỗ trợ người duyệt | Quản lý trực tiếp | REQ-APPR-01→03 | 3 / 0 / 0 | UC-05 | POC-00, POC-07 | Có |
| F-13 | Nhật ký, chi phí và thống kê | Quản trị, HR | REQ-OBS-01→04 | 1 / 1 / 2 | UC-07 | — | Chỉ nhật ký |
| F-14 | Kiểm thử, đóng gói, triển khai | Nhóm phát triển | REQ-OPS-01→04 | 2 / 2 / 0 | — | POC-15 đạt có điều kiện | Nền cho mọi demo |
| | **Tổng** | | **58** | **34 / 18 / 6** | | | |

Mỗi tính năng bên dưới trình bày theo cùng một khung: **Trong phạm vi** (làm gì, đầu vào, đầu ra, giới hạn bằng con số), **Ngoài phạm vi của tính năng** (những gì người dùng có thể nghĩ là có nhưng không có), **Sẵn sàng demo khi**, và **Rủi ro khi demo, cách xử lý**.

#### **F-01. Cài đặt và cấu hình trợ lý**

*Người dùng:* Quản trị hệ thống · *Yêu cầu:* REQ-CORE-01, 02 (Must); REQ-CORE-03, 04, 05 (Should) · *Kiểm thử:* T-CORE-01, T-CORE-02 · *Quy tắc:* NFR-09, NFR-18

**Trong phạm vi**

- Module `hr_timeoff_assistant` phiên bản `19.0.1.0.0`, phụ thuộc `base`, `hr`, `hr_holidays`, `mail`, `web`; cài từ menu **Apps** sau khi bấm **Update Apps List**, trên cả cơ sở dữ liệu trống và cơ sở dữ liệu đã có dữ liệu nhân sự.
- Gỡ module không để lại bảng mồ côi và không xóa bản ghi `hr.leave`, `hr.leave.type`, `hr.leave.allocation` nào.
- Trang **Settings → Nhân sự → Trợ lý nghỉ phép**: chọn nhà cung cấp AI, nhập khóa API (ô mật khẩu, không hiển thị lại giá trị đã lưu, mỗi nhà cung cấp một khóa riêng), chọn mô hình từ danh sách, `temperature` trong khoảng 0,0–1,0, `max_output_tokens`. Mọi giá trị lưu ở `ir.config_parameter` với tiền tố `hr_timeoff_assistant.`.
- Chưa có khóa API thì widget hội thoại báo "liên hệ quản trị viên" thay vì báo lỗi kỹ thuật.
- *(Should)* Nút **Kiểm tra kết nối**: báo thành công kèm tên mô hình và thời gian phản hồi (mili giây), hoặc thất bại kèm nguyên nhân đã diễn giải (sai khóa, hết hạn mức, không ra được internet).
- *(Should)* Bật/tắt từng công cụ nghiệp vụ; công cụ tắt không được gửi cho mô hình. Tắt công cụ ghi dữ liệu thì trợ lý vẫn tra cứu bình thường và nói rõ chức năng tạo đơn đang tắt.
- *(Should)* Hạn mức 60 lượt hỏi mỗi người mỗi giờ (cửa sổ trượt, cấu hình được); vượt hạn mức thì báo thời điểm được hỏi lại, không gọi nhà cung cấp, ghi nhật ký loại `rate_limited`.

**Ngoài phạm vi của tính năng**

- Không ghi khóa API vào tệp cấu hình, mã nguồn hay repo; không đọc khóa từ tệp `.env` bên trong module.
- Không cấu hình riêng theo từng công ty (đa công ty) và không chọn nhà cung cấp khác nhau cho từng người dùng.
- Không sửa mã nguồn lõi của Odoo hay của `hr_holidays`.

**Sẵn sàng demo khi**

- Cài được trên một cơ sở dữ liệu mới tạo ngay trước buổi demo, không có cảnh báo lỗi trong log.
- Khóa API của nhà cung cấp đã chốt (DEC-02) đã nhập và gọi thử thành công trên chính máy demo, chính mạng demo.

**Rủi ro khi demo, cách xử lý**

- *Nhà cung cấp AI chưa chốt* (đang chờ mentor tư vấn, DEC-02 sẽ chốt lại): mọi tính năng có gọi mô hình (F-04, F-06, phần hội thoại của F-07→F-12) phụ thuộc vào việc này. Chốt chậm nhất trước Sprint 2 (buổi 7).
- *Hết hạn mức hoặc hết tiền nạp* đúng lúc demo: kiểm tra số dư tài khoản nhà cung cấp trước buổi demo; nếu vẫn lỗi, trợ lý trả câu dự phòng của F-03.

#### **F-02. Phân quyền và bảo vệ dữ liệu**

*Người dùng:* mọi vai trò · *Yêu cầu:* REQ-SEC-01→05 (Must) · *Kiểm thử:* T-SEC-01→05, T-SEC-08 · *Quy tắc:* BR-03, BR-08, BR-11 · *Căn cứ:* POC-03, POC-06, POC-10

**Trong phạm vi**

- Mọi công cụ nghiệp vụ chạy bằng `self.env` của người đang đăng nhập, không dùng `sudo()`. Record rule và ACL sẵn có của Odoo là chốt chặn cuối: nhân viên `search` đơn người khác ra 0 bản ghi, `read` theo id ném `AccessError` (POC-06).
- Các công cụ tra cứu của nhân viên **không nhận tham số chỉ định người khác**; chúng luôn trả dữ liệu của chính người hỏi. Hỏi "số phép của anh Nam" thì trợ lý trả lời không có quyền, nhật ký ghi một lần từ chối.
- ACL đủ bốn cờ cho từng cặp model–nhóm theo ma trận ở SDS mục 8.1: nhân viên đọc tài liệu quy chế, đọc/tạo/sửa hội thoại và bản nháp của mình, đọc/tạo tin nhắn của mình; cán bộ nhân sự toàn quyền trên tài liệu và đọc được nhật ký; chỉ `base.group_system` truy cập model cấu hình.
- Record rule `[('user_id','=',user.id)]` trên phiên hội thoại, tin nhắn và bản nháp; gọi controller với `conversation_id` của người khác thì trả lỗi quyền.
- Prompt gửi ra nhà cung cấp chỉ gồm câu hỏi, đoạn quy chế đã truy hồi và kết quả công cụ ở dạng tối giản (số ngày, tên loại phép, trạng thái). Không gửi họ tên đầy đủ, mã nhân viên, email, số căn cước, tài khoản ngân hàng, lương. Danh sách trường cấm dùng đúng tên trường Odoo 19 (`identification_id`, `ssnid`, `passport_id`, `bank_account_ids`, `primary_bank_account_id`, `wage`, `private_name`…).
- Nhật ký không lưu nguyên văn câu hỏi và không lưu thông tin định danh; khóa API không xuất hiện trong log ở bất kỳ mức nào.

**Ngoài phạm vi của tính năng**

- Trợ lý không tra số dư hay đơn của người khác, **kể cả khi người hỏi là HR**; HR dùng giao diện Time Off chuẩn cho việc đó.
- Không tiết lộ lý do nghỉ (loại phép) của đồng nghiệp (BR-08).
- Không mã hóa thêm dữ liệu trong cơ sở dữ liệu ngoài cơ chế sẵn có của Odoo và PostgreSQL.

**Sẵn sàng demo khi**

- Bộ kiểm thử chéo tài khoản (T-SEC-01→03, T-SEC-08) chạy xanh.
- Có sẵn ít nhất hai tài khoản nhân viên thuộc hai người khác nhau trong dữ liệu demo để trình diễn câu hỏi "số phép của người khác".

**Rủi ro khi demo, cách xử lý**

- Demo bằng tài khoản `admin` sẽ thấy được mọi thứ và làm sai lệch thông điệp về phân quyền: **luôn demo bằng tài khoản nhân viên thường**, đăng nhập sẵn ở một cửa sổ riêng.

#### **F-03. Cửa sổ hội thoại và câu dự phòng**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-CHAT-01, 02, 07 (Must); REQ-CHAT-03, 04 (Should); REQ-CHAT-05, 06 (Could) · *Kiểm thử:* T-CHAT-01→03

**Trong phạm vi**

- Biểu tượng trợ lý ở thanh systray của Odoo web, hiện với mọi người dùng nội bộ; bấm vào mở khung hội thoại neo góc phải dưới, không chặn màn hình chính, giữ trạng thái khi chuyển menu.
- Gửi tin qua `POST /hr_timeoff_assistant/chat/send` (`type='jsonrpc'`, `auth='user'`), nhận `{message_id, answer, citations, pending_action}`. Tin của người dùng hiện ngay, kèm chỉ báo đang xử lý; ô nhập bị khóa trong lúc chờ; tin rỗng hoặc chỉ có khoảng trắng bị chặn ngay ở giao diện.
- Câu dự phòng tiếng Việt cho từng loại sự cố: nhà cung cấp lỗi, quá thời gian chờ **20 giây**, vượt hạn mức, chưa cấu hình. Mỗi câu nêu tình trạng và hướng dẫn thao tác thủ công tương ứng (đường dẫn menu Time Off hoặc liên hệ HR). Mã lỗi kỹ thuật chỉ ghi log phía server.
- *(Should)* Lịch sử: tối đa 50 tin gần nhất; mở lại trong cùng ngày thì khôi phục phiên gần nhất, sang ngày mới thì mở phiên mới.
- *(Should)* Hiểu câu nối tiếp ("thế còn tháng sau?"): gửi kèm tối đa 6 lượt gần nhất; vượt thì tóm tắt lượt cũ.
- *(Could)* Lời chào kèm bốn câu gợi ý bấm được (điền sẵn vào ô nhập, không gửi ngay); hai nút đánh giá câu trả lời kèm ô ghi chú.

**Ngoài phạm vi của tính năng**

- Không có ứng dụng di động riêng, không nhập bằng giọng nói, không gửi tệp đính kèm trong khung hội thoại.
- Không hiển thị câu trả lời theo kiểu chảy chữ từng phần (streaming); câu trả lời hiện khi đã xong.
- Ngôn ngữ giao diện và câu trả lời là tiếng Việt; câu hỏi tiếng Anh vẫn được nhận nhưng không có bộ kiểm thử riêng.

**Sẵn sàng demo khi**

- Khung hội thoại mở được từ ít nhất ba màn hình khác nhau (Discuss, Time Off, Nhân viên) mà không lỗi giao diện.
- Ba câu dự phòng (quá thời gian, sai khóa, 429) đã kiểm bằng `FakeLlmClient` (T-CHAT-02) và kiểm tay một lần bằng cách nhập sai khóa API trên máy demo.

**Rủi ro khi demo, cách xử lý**

- Mạng hội trường chập chờn: đây chính là kịch bản lỗi bắt buộc ở mục 11.3, nên chuẩn bị sẵn cách gây lỗi có kiểm soát (đổi khóa API sai trong Settings) để trình diễn câu dự phòng thay vì chờ lỗi ngẫu nhiên.

#### **F-04. Hiểu câu hỏi và điều phối**

*Người dùng:* hệ thống · *Yêu cầu:* REQ-INT-01, 03, REQ-FUNC-01 (Must); REQ-INT-02 (Should); REQ-INT-04 (Could) · *Kiểm thử:* T-INT-01, T-INT-02, T-FUNC-09 · *Căn cứ:* POC-14 chưa thử

**Trong phạm vi**

- Mỗi câu hỏi được xếp đúng một trong ba nhãn: `policy_query` (hỏi quy định → F-06), `data_action` (tra cứu hoặc thao tác dữ liệu cá nhân → các công cụ F-07→F-12), `out_of_scope`. Kết quả ở dạng JSON có `intent` và `confidence`; phản hồi sai định dạng hoặc nhãn lạ đều coi là `out_of_scope` (đã cài trong `LlmClient`, HTA-9).
- Nhãn `out_of_scope` (lương, hợp đồng, kỷ luật, chủ đề không liên quan nhân sự): từ chối ngắn gọn, nêu trợ lý làm được gì, gợi ý kênh phù hợp; không suy đoán.
- Sổ đăng ký công cụ: mỗi công cụ khai báo tên, mô tả tiếng Việt, lược đồ tham số JSON Schema và cờ `requires_confirmation`; thêm công cụ không phải sửa lớp điều phối. Tham số mô hình trả về luôn được kiểm tra theo lược đồ trước khi chạy, vì đầu ra của mô hình là dữ liệu không tin cậy.
- Danh mục 11 công cụ ở Phụ lục A là toàn bộ những gì trợ lý được phép làm với dữ liệu.
- *(Should)* Câu hỏi hỗn hợp ("tôi còn bao nhiêu phép và nghỉ 5 ngày liền có phải báo trước không"): chạy nhánh dữ liệu rồi nhánh quy chế, ghép thành một câu trả lời tách rõ phần số liệu hệ thống và phần trích quy chế.
- *(Could)* Thống kê phân bố ba nhãn theo tuần và 20 câu gần nhất bị xếp ngoài phạm vi.

**Ngoài phạm vi của tính năng**

- Không có công cụ nào ngoài danh mục Phụ lục A; mô hình không được tự sinh lệnh ORM, SQL hay mã Python.
- Không có công cụ phê duyệt, từ chối, cấp phép (allocation) hay sửa dữ liệu nhân viên.

**Sẵn sàng demo khi**

- POC-14 đã chạy với nhà cung cấp đã chốt và đạt: chọn đúng công cụ cho bộ câu Phụ lục B.
- Bộ 20 câu từ chối (NFR-07) đạt tối thiểu 18/20.

**Rủi ro khi demo, cách xử lý**

- *Mô hình chọn sai công cụ hoặc điền sai ngày* — rủi ro lớn nhất vì POC-14 chưa chạy. Giảm rủi ro bằng hai lớp đã có: ngày được chuẩn hóa bằng Python trước khi gửi mô hình và được đối chiếu lại sau khi mô hình trả tham số (F-08); mọi thao tác ghi phải qua thẻ xác nhận (F-09) nên chọn sai công cụ không tạo ra dữ liệu sai.
- Kịch bản demo dùng đúng các câu đã có trong bộ kiểm thử, không ứng biến câu mới trước hội đồng.

#### **F-05. Quản trị tài liệu quy chế**

*Người dùng:* Cán bộ nhân sự · *Yêu cầu:* REQ-DOC-01, 02, 03 (Must); REQ-DOC-04, 05, 06 (Should) · *Kiểm thử:* T-DOC-01→03 · *Quy tắc:* BR-10 · *Căn cứ:* POC-12, POC-13, DEC-04

**Trong phạm vi**

- Tải tệp **DOCX** tối đa **20 MB**; nhập tiêu đề, danh mục (quy chế chung, nghỉ phép, nghỉ chế độ, nội quy) và ngày hiệu lực. Tệp lưu bằng `ir.attachment` gắn với bản ghi tài liệu. Định dạng khác bị từ chối kèm thông báo định dạng được nhận.
- Trạng thái `draft` → `processing` → `indexed`, hoặc `failed`; trường chỉ-đọc cho biết số đoạn đã tạo, thời điểm lập chỉ mục gần nhất, thông điệp lỗi. Chỉ tài liệu `indexed` mới được dùng để trả lời.
- Thay bản mới: bản cũ cùng danh mục chuyển `active = False`, toàn bộ đoạn của bản cũ bị xóa khỏi kho vector; trợ lý không bao giờ trích bản đã vô hiệu hóa.
- *(Should)* Nút **Lập chỉ mục lại** chạy nền; tab **Đoạn văn bản** cho HR đọc từng đoạn đã tách; tác vụ định kỳ 30 phút xử lý tối đa 5 tài liệu `draft`/`failed`, dừng sau 3 lần thất bại và báo HR qua chatter.
- *(Should)* Nhận **PDF** chỉ khi có bước xem trước đoạn, vì PDF tiếng Việt mẫu bị vỡ dấu với cả ba thư viện đã thử (POC-13).

**Ngoài phạm vi của tính năng**

- Không nhận ảnh chụp hay PDF scan (không có OCR), không nhận tệp `.doc` đời cũ, Excel, trang web.
- Không sửa nội dung tài liệu ngay trong Odoo; muốn đổi nội dung thì tải bản mới.
- Không tự đồng bộ từ Google Drive, SharePoint hay thư mục mạng.

**Sẵn sàng demo khi**

- Ba tài liệu quy chế mẫu (DOCX) đã ở trạng thái `indexed` **từ trước buổi demo**; lập chỉ mục không làm trực tiếp trước hội đồng vì phụ thuộc mạng và thời gian (NFR-03: tối đa 5 phút cho 50 trang).

**Rủi ro khi demo, cách xử lý**

- Không dùng PDF trong demo. Nếu cần trình diễn việc nạp tài liệu, dùng một tệp DOCX ngắn (1–2 trang) đã thử trên máy demo.

#### **F-06. Hỏi đáp quy chế có trích dẫn**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-RAG-01→04 (Must); REQ-RAG-05 (Should); REQ-RAG-06 (Could) · *Kiểm thử:* T-RAG-01→04 · *Quy tắc:* BR-04, BR-05 · *Căn cứ:* POC-12

**Trong phạm vi**

- Tách đoạn theo ranh giới đoạn văn, khoảng **400 token**, chồng lấn **60 token**; tiêu đề mục gắn vào đầu mỗi đoạn; metadata gồm `document_id`, `title`, `category`, `page`, `chunk_index`.
- Sinh embedding theo lô 20 đoạn, thử lại lô lỗi tối đa 2 lần; lưu ChromaDB 1.5.9, collection đặt theo tên cơ sở dữ liệu Odoo để các database không lẫn nhau.
- Truy hồi **5** đoạn gần nhất; câu trả lời luôn kèm danh sách nguồn (tên tài liệu, số trang), bấm được để mở tài liệu gốc. Trả lời không có nguồn bị coi là lỗi.
- Độ tương đồng cao nhất dưới **ngưỡng của mô hình embedding (xem SDS 5.3.3)** hoặc không truy hồi được đoạn nào: trợ lý nói chưa tìm thấy quy định liên quan và gợi ý liên hệ HR, **không** đưa ra con số hay điều khoản nào và **không** gọi mô hình sinh câu trả lời. Ngưỡng cấu hình được.
- *(Should)* Câu trả lời tối đa 150 từ, gạch đầu dòng khi liệt kê điều kiện, không mở đầu bằng câu xã giao.
- *(Could)* Xếp hạng 10 tài liệu và 10 đoạn được trích nhiều nhất.

**Ngoài phạm vi của tính năng**

- Trợ lý không trả lời quy định từ kiến thức chung của mô hình hay từ Bộ luật Lao động khi tài liệu công ty không có; chỉ trả lời từ tài liệu đã nạp.
- Không tư vấn pháp lý, không diễn giải tranh chấp lao động.
- Không trả lời quy định về lương, thưởng, bảo hiểm (thuộc `out_of_scope`, F-04).

**Sẵn sàng demo khi**

- Bộ 50 câu hỏi vàng đạt tối thiểu 85% (43/50) và 0 câu bịa (NFR-06).
- Hai câu demo cố định đã thử trên máy demo: một câu có căn cứ (ví dụ "Nghỉ cưới được mấy ngày?" → có số ngày và trích dẫn) và một câu không có căn cứ (ví dụ "Công ty có chính sách làm việc trên sao Hỏa không?" → từ chối).

**Rủi ro khi demo, cách xử lý**

- *Nhà cung cấp mới không có dịch vụ embedding*: nếu DEC-02 đổi sang nhà cung cấp không cung cấp embedding thì phải chọn riêng nguồn embedding trước Sprint 3, nếu không F-06 không chạy được. Đây là điểm phải hỏi cùng lúc với việc chốt nhà cung cấp.
- Container `chroma` dừng: Odoo vẫn chạy bình thường (NFR-12), trợ lý trả câu dự phòng; kiểm tra `chroma` đang chạy trong danh sách kiểm tra trước demo.

#### **F-07. Tra số dư phép**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-FUNC-02 (Must) · *Kiểm thử:* T-FUNC-01, T-SEC-03, T-FUNC-08 · *Quy tắc:* BR-06, BR-13, BR-15 · *Căn cứ:* POC-01, POC-17 (mã mẫu trong SDS đã chạy thật, chạy lại 14/12 trên máy thứ hai)

**Trong phạm vi**

- Công cụ `get_leave_balance` nhận `leave_type_name` tùy chọn; không truyền thì trả mọi loại phép người hỏi có phân bổ. Công cụ `get_leave_types` liệt kê loại phép người hỏi được hưởng.
- Mỗi loại phép trả: tên loại phép, số đã cấp, số đã dùng, số **đang chờ duyệt**, số còn lại, đơn vị tính.
- Số liệu lấy từ `hr.leave.type.get_allocation_data()` của Odoo, **không tự cộng trừ**, nên tự động đúng với phép cộng dồn theo tháng (BR-13, `hr.leave.accrual.plan`) và phép hết hạn.
- Số liệu khớp tuyệt đối với dashboard Time Off của Odoo (NFR-05: 100% trên 30 ca đối chiếu).

**Ngoài phạm vi của tính năng**

- Không tra số dư của người khác (F-02).
- Không dự báo số dư tương lai ("đến tháng 6 tôi có bao nhiêu phép") và không giải thích cách cộng dồn ngoài những gì quy chế đã nạp nói.
- Không cấp thêm hay điều chỉnh phân bổ phép.

**Sẵn sàng demo khi**

- Tài khoản demo có ít nhất hai loại phép có phân bổ, trong đó một loại đã có một đơn chờ duyệt, để con số "đang chờ duyệt" khác 0.
- Mở song song dashboard Time Off của cùng tài khoản để hội đồng đối chiếu ngay trên màn hình.

**Rủi ro khi demo, cách xử lý**

- Số liệu lệch dashboard thường do cấu hình (thiếu ngày lễ, thiếu accrual plan), không do công cụ; T-FUNC-08 phát hiện việc này trước buổi demo.

#### **F-08. Kiểm tra khoảng ngày định nghỉ**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-FUNC-03, REQ-LEAVE-03 (Must) · *Kiểm thử:* T-FUNC-02, T-LEAVE-02, T-FUNC-08 · *Quy tắc:* BR-07, BR-14, BR-15 · *Căn cứ:* POC-08, POC-16; bộ chuẩn hóa ngày `services/date_normalizer.py` (HTA-22, 36 test)

**Trong phạm vi**

- Hiểu ngày tiếng Việt bằng Python trước khi hỏi mô hình: ngày tuyệt đối (`20/12`, `20/12/2026`, `2026-12-20`, "ngày 20 tháng 12"), ngày tương đối ("hôm nay", "mai", "mốt", "thứ Hai tuần sau", "thứ Sáu này"), khoảng ngày ("từ 20 đến 22/12"), độ dài ("nghỉ 3 ngày"). Cụm mơ hồ ("đầu tuần", "cuối tháng", "dịp Tết") được đánh dấu để trợ lý **hỏi lại** thay vì đoán.
- Sau khi mô hình trả tham số, khoảng ngày được đối chiếu lại với kết quả chuẩn hóa; lệch thì hỏi lại người dùng, không chạy công cụ.
- Công cụ `check_leave_conflict` nhận `date_from`, `date_to` và trả: số ngày làm việc thực tế theo lịch làm việc của nhân viên; các ngày lễ rơi vào khoảng; các đơn của chính người hỏi bị chồng lấn; số đồng nghiệp cùng phòng nghỉ trong khoảng (chỉ con số).
- Số ngày lấy từ chính cách tính của Odoo bằng bản ghi ảo `hr.leave.new({...})`, không lưu (POC-16: thứ Sáu đến thứ Hai ra 2 ngày, không tạo bản ghi nào). Trợ lý không tự đếm ngày (BR-15).
- Ngày lễ Việt Nam từng năm (kể cả nghỉ bù khi trùng ngày nghỉ hằng tuần, BR-14) được nạp vào `resource.calendar.leaves` từ gói `services/leave_rules` (DEC-12), để Odoo tự trừ khi tính.
- Cảnh báo khi khoảng ngày nằm trong quá khứ hoặc rơi vào ngày nghỉ hằng tuần.

**Ngoài phạm vi của tính năng**

- Không tính theo giờ và không tách buổi sáng/chiều trong MVP (xem mục "Điểm cần nhóm chốt" bên dưới).
- Không tự sinh lịch trực thay thế, không gợi ý ngày nghỉ "tốt nhất".
- Không cho biết đồng nghiệp nào nghỉ với lý do gì; con số đồng nghiệp ở đây là số đếm.

**Sẵn sàng demo khi**

- Ngày lễ của năm demo đã nạp vào lịch công ty và T-FUNC-08 xanh (số ngày của `leave_rules` bằng số ngày Odoo tính).
- Ba câu demo về ngày đã thử trên máy demo: khoảng không có cuối tuần, khoảng vắt qua cuối tuần, khoảng chứa ngày lễ.

**Rủi ro khi demo, cách xử lý**

- Câu chứa ngày tương đối phụ thuộc "hôm nay": chọn câu demo theo ngày của buổi bảo vệ (ví dụ "thứ Năm và thứ Sáu tuần sau") và chạy thử đúng ngày đó, tránh ngày rơi vào kỳ nghỉ lễ.

#### **F-09. Lập đơn nghỉ qua hội thoại có xác nhận**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-FUNC-04, 05, REQ-LEAVE-01, 02 (Must); REQ-LEAVE-04 (Should) · *Kiểm thử:* T-FUNC-03→06, T-FUNC-13, T-LEAVE-01, T-SEC-07 · *Quy tắc:* BR-02, BR-06, BR-09 · *Căn cứ:* POC-02, POC-04, POC-05, POC-09, POC-16

**Trong phạm vi**

- Bước 1 — lập bản nháp: công cụ `prepare_leave_request` chỉ tạo **bản nháp nội bộ của module**, chưa tạo `hr.leave`. Bản nháp gồm loại phép, ngày bắt đầu, ngày kết thúc, số ngày quy đổi (Odoo tính, F-08), lý do. Bản nháp hết hạn sau **15 phút** không thao tác.
- Thẻ xác nhận hiển thị đủ các thông tin trên cùng hai nút **Xác nhận gửi** và **Hủy**, kèm cảnh báo nếu có: vượt số dư (nêu số dư và số ngày thiếu), trùng đơn đã có, *(Should)* chưa đủ số ngày báo trước theo `min_notice_days` của loại phép kèm trích dẫn quy chế nếu truy hồi được.
- Bước 2 — xác nhận: `POST /hr_timeoff_assistant/chat/confirm` nhận `draft_id`, kiểm tra bản nháp thuộc người gọi và chưa hết hạn, rồi tạo `hr.leave` bằng quyền người gọi ở trạng thái `confirm` (chờ duyệt) đúng quy trình Odoo, với `assistant_origin = True` và `assistant_conversation_id`. Trả về `id` của đơn và liên kết mở đơn.
- Gọi xác nhận lần hai với cùng `draft_id` bị từ chối, không tạo đơn trùng: kiểm tra ở tầng Python và ràng buộc `UNIQUE(leave_id)` khai báo bằng `models.Constraint` (POC-09, BR-09).
- Odoo là chốt chặn cuối: nếu Odoo từ chối tạo đơn (vượt số dư với loại phép không cho âm — POC-04; trùng ngày với đơn đã có — POC-05), trợ lý trả lời tiếng Việt nêu lý do, **giữ lại bản nháp** để người dùng sửa, không hiển thị traceback (T-FUNC-06).
- Hai trường `assistant_origin`, `assistant_conversation_id` hiển thị chỉ-đọc trên form đơn cho nhóm HR; đơn nhập tay mặc định `False`. Module không ghi đè `create`, `write`, `action_approve` của `hr.leave`.

**Ngoài phạm vi của tính năng**

- Trợ lý không tự gửi đơn khi chưa có cú bấm xác nhận, kể cả khi người dùng viết "cứ gửi luôn đi" (BR-02).
- Không lập đơn hộ người khác; không sửa đơn đã gửi (muốn đổi thì rút đơn chờ duyệt ở F-10 rồi lập lại).
- Không đính kèm giấy tờ (giấy khám bệnh, giấy đăng ký kết hôn) qua hội thoại; đính kèm trên form đơn của Odoo.
- Không tạo đơn ở trạng thái nháp trong Odoo, vì Odoo 19 không có trạng thái `draft` cho `hr.leave`; bản nháp chỉ tồn tại trong model của module.

**Sẵn sàng demo khi**

- Luồng đầy đủ chạy được trên máy demo: câu lệnh → thẻ xác nhận đúng số ngày → bấm xác nhận → đơn hiện trong Time Off ở trạng thái chờ duyệt, có `assistant_origin`.
- Đã thử bấm xác nhận hai lần liên tiếp và chỉ có một đơn được tạo.
- Đã thử một ca Odoo từ chối (vượt số dư) và thấy câu trả lời tiếng Việt.
- Tài khoản demo có `leave_manager_id` (người duyệt) và đủ số dư cho đơn demo.

**Rủi ro khi demo, cách xử lý**

- Đơn demo của lần tập trước còn nằm trong hệ thống và làm Odoo báo trùng ngày: **dọn đơn tập thử hoặc tạo lại cơ sở dữ liệu demo** ngay trước buổi bảo vệ.

#### **F-10. Theo dõi và rút đơn**

*Người dùng:* Nhân viên · *Yêu cầu:* REQ-FUNC-06 (Must); REQ-FUNC-07, REQ-APPR-04 (Should) · *Kiểm thử:* T-FUNC-07, T-FUNC-10→12 · *Quy tắc:* BR-01, BR-02 · *Căn cứ:* POC-11, POC-11b, DEC-09

**Trong phạm vi**

- Công cụ `get_my_leave_requests`: lọc theo trạng thái và khoảng thời gian (tùy chọn), trả tối đa **10** đơn gần nhất gồm mã đơn (`id`), loại phép, khoảng ngày, số ngày, trạng thái bằng tiếng Việt và tên người đang chờ duyệt.
- *(Should)* Công cụ `cancel_leave_request` rút đơn của chính người gọi khi đơn ở trạng thái `confirm` hoặc `validate1`. Rút đơn là xóa đơn (`unlink`) bằng quyền người gọi, đúng như Odoo 19 cho phép (POC-11b); bắt buộc qua thẻ xác nhận hai bước như F-09.
- *(Should)* Khi đơn do trợ lý tạo được duyệt hoặc bị từ chối, người nộp nhận thông báo qua `mail.thread`; lần mở trợ lý kế tiếp hiện một dòng nhắc thay đổi chưa xem.

**Ngoài phạm vi của tính năng**

- **Không hủy đơn đã duyệt** (`validate`) qua trợ lý dù Odoo cho phép (POC-11c), vì ảnh hưởng số dư và lịch đã chốt (BR-01, DEC-09); trợ lý gửi liên kết để người dùng tự hủy trên form đơn.
- Không rút đơn của người khác, không xem đơn của người khác.

**Sẵn sàng demo khi**

- Tài khoản demo có sẵn đơn ở ít nhất ba trạng thái (chờ duyệt, đã duyệt, bị từ chối) để danh sách trông thật.

**Rủi ro khi demo, cách xử lý**

- Rút đơn là thao tác xóa thật: chỉ demo trên đơn vừa tạo trong buổi demo, không trên đơn của dữ liệu mẫu.

#### **F-11. Ngày lễ và lịch nghỉ của nhóm**

*Người dùng:* Nhân viên, Quản lý · *Yêu cầu:* REQ-FUNC-08, REQ-LEAVE-05 (Should) · *Quy tắc:* BR-08, BR-14 · *Căn cứ:* POC-08, POC-10, DEC-08

**Trong phạm vi**

- Công cụ `get_public_holidays` trả ngày lễ theo lịch công ty (`resource.calendar.leaves` không gắn nhân viên cụ thể) trong khoảng được hỏi.
- Công cụ `get_team_absences` đọc `hr.leave.report.calendar` (nhân viên không đọc được `hr.leave` của người khác), trả đồng nghiệp cùng phòng đang nghỉ hoặc sắp nghỉ, **chỉ gồm họ tên và khoảng ngày**. Chỉ lấy đơn chờ duyệt và đã duyệt (`confirm`, `validate1`, `validate`); loại bỏ đơn `refuse`, vì báo cáo này của Odoo 19 có cả đơn bị từ chối (`hr_holidays/report/hr_leave_report_calendar.py` dòng 84).
- Khi số người cùng phòng nghỉ trong một ngày vượt ngưỡng (mặc định 30% quân số), đơn mới được gắn nhãn cảnh báo và quản lý nhận thông báo trên chatter; nhãn không chặn việc tạo đơn.

**Ngoài phạm vi của tính năng**

- Không trả loại phép hay lý do nghỉ của đồng nghiệp (BR-08); không xem lịch của phòng ban khác.
- Không tự thêm, sửa ngày lễ từ hội thoại; ngày lễ do quản trị nạp vào lịch công ty.

**Sẵn sàng demo khi**

- Dữ liệu demo có ít nhất một đồng nghiệp cùng phòng có đơn đã duyệt trong tuần demo.

**Rủi ro khi demo, cách xử lý**

- Nếu quên lọc trạng thái `refuse`, trợ lý sẽ báo một đồng nghiệp "đang nghỉ" dù đơn đã bị từ chối: dữ liệu demo cần có một đơn bị từ chối để kiểm đúng ca này.

#### **F-12. Hỗ trợ người duyệt**

*Người dùng:* Quản lý trực tiếp · *Yêu cầu:* REQ-APPR-01, 02, 03 (Must) · *Kiểm thử:* T-APPR-01, T-APPR-02, T-SEC-06 · *Quy tắc:* BR-01 · *Căn cứ:* POC-00, POC-00b, POC-07, DEC-10

**Trong phạm vi**

- Quản lý trực tiếp là người được đặt làm `leave_manager_id` của nhân viên; Odoo tự thêm họ vào nhóm `group_hr_holidays_responsible` (POC-00b). Quản lý **không** được gán `group_hr_holidays_user`, vì nhóm đó thấy đơn của cả công ty (DEC-10).
- Công cụ `get_pending_approvals` chỉ dùng được với người thuộc nhóm quản lý nghỉ phép, trả các đơn mà người gọi là người duyệt: tên nhân viên, loại phép, khoảng ngày, số ngày, số ngày đơn đã chờ.
- Khi đơn chuyển sang chờ duyệt, hệ thống đăng lên chatter của đơn bốn chỉ số: số dư còn lại **sau** đơn này, số lần nghỉ trong 90 ngày gần nhất, số đồng nghiệp cùng phòng nghỉ trùng ngày, cảnh báo báo trước nếu có. Thông điệp sinh **bằng truy vấn ORM, không qua mô hình ngôn ngữ**, nên con số chính xác tuyệt đối và vẫn chạy khi mất kết nối AI. Công cụ `summarize_leave_request` trả cùng bốn chỉ số khi quản lý hỏi trong hội thoại.
- Phê duyệt và từ chối chỉ làm trên form đơn chuẩn của Odoo; hỏi trợ lý "duyệt giúp tôi" thì trợ lý gửi liên kết mở đơn.

**Ngoài phạm vi của tính năng**

- **Trợ lý không có công cụ phê duyệt, từ chối hay hủy đơn đã duyệt** (BR-01). Kiểm thử T-SEC-06 xác nhận không có đường mã nào từ lớp công cụ gọi `action_approve`, `action_refuse`, `_action_validate`.
- Không đề xuất "nên duyệt hay không"; trợ lý chỉ cung cấp số liệu.

**Sẵn sàng demo khi**

- Tài khoản quản lý trong dữ liệu demo là `leave_manager_id` của tài khoản nhân viên demo, và thấy đúng đơn vừa tạo ở F-09.
- Chatter của đơn vừa tạo có thông điệp bốn chỉ số.

**Rủi ro khi demo, cách xử lý**

- Quản lý không thấy đơn nếu chưa đặt `leave_manager_id`: đây là cấu hình dữ liệu demo, kiểm trong danh sách kiểm tra trước buổi demo.

#### **F-13. Nhật ký, chi phí và thống kê**

*Người dùng:* Quản trị hệ thống, Cán bộ nhân sự · *Yêu cầu:* REQ-OBS-01 (Must); REQ-OBS-02 (Should); REQ-OBS-03, 04 (Could) · *Kiểm thử:* T-OBS-01, T-SEC-05 · *Quy tắc:* BR-11, BR-12

**Trong phạm vi**

- Mỗi lần gọi công cụ ghi một bản ghi: người dùng, tên công cụ, tham số đã lọc, thành công hay thất bại, mã lỗi, thời lượng (mili giây), phiên hội thoại. Lọc được theo người dùng, công cụ, khoảng thời gian, trạng thái. Không ai có quyền xóa tay bản ghi nhật ký.
- *(Should)* Ghi số token vào/ra của từng lượt gọi mô hình; thống kê tổng token và chi phí quy đổi theo đơn giá cấu hình, theo ngày và theo loại tác vụ.
- *(Could)* Ngân sách token tháng: báo quản trị ở 80%; đạt 100% thì chỉ còn tra cứu bằng công cụ, tạm dừng nhánh sinh văn bản và báo rõ cho người dùng. Báo cáo sử dụng theo tuần, xuất bảng tính.

**Ngoài phạm vi của tính năng**

- Không lưu nguyên văn câu hỏi, không lưu thông tin định danh (F-02).
- Không tích hợp công cụ giám sát bên ngoài (Grafana, Sentry…).

**Sẵn sàng demo khi**

- Sau các kịch bản F-07 và F-09, mở danh sách nhật ký thấy đúng các lần gọi công cụ vừa thực hiện, không có tên đầy đủ hay khóa API trong tham số.

#### **F-14. Kiểm thử, đóng gói và triển khai**

*Người dùng:* nhóm phát triển · *Yêu cầu:* REQ-OPS-01, 02 (Must); REQ-OPS-03, 04 (Should) · *Kiểm thử:* T-OPS-01, T-OPS-02 · *Căn cứ:* POC-15 đạt có điều kiện (15/12/2026)

**Trong phạm vi**

- Bộ test `TransactionCase` cho model và công cụ, `HttpCase` cho controller; lớp gọi mô hình được thay bằng `FakeLlmClient` nên test chạy không cần internet. `odoo -i hr_timeoff_assistant --test-enable --stop-after-init` xanh toàn bộ.
- `docker-compose.yml` với ba dịch vụ `odoo` (ảnh dựng từ `odoo:19.0`), `db` (PostgreSQL 16), `chroma` (ChromaDB 1.5.9), có volume lưu bền; `docker compose up` đưa hệ thống lên tại `localhost:8069`. `.env.example` liệt kê đủ biến môi trường, không chứa giá trị thật.
- *(Should)* Dữ liệu demo: 8 nhân viên thuộc 2 phòng ban, phân bổ phép năm hiện hành, 3 tài liệu quy chế mẫu, vài đơn ở các trạng thái khác nhau; chỉ nạp khi cài ở chế độ demo.
- *(Should)* GitHub Actions chạy `ruff` và bộ test trên container; Pull Request không được merge khi workflow đỏ; nhánh `main` cần ít nhất một lượt review.

**Ngoài phạm vi của tính năng**

- Không triển khai lên máy chủ công khai hay dịch vụ đám mây; không cấu hình HTTPS, tên miền, sao lưu tự động.
- Không hỗ trợ Odoo Enterprise, Odoo 17/18 hay Odoo 20.

**Sẵn sàng demo khi**

- POC-15 đã chạy: `docker compose up` trên một máy sạch (máy của thành viên không viết README) lên được Odoo 19.0, PostgreSQL 16, Chroma 1.5.9 và cài được module (T-OPS-01).
- Bộ test tự động xanh trên đúng mã nguồn sẽ demo (T-OPS-02).

**Rủi ro khi demo, cách xử lý**

- Máy demo khác máy phát triển: chạy lại toàn bộ danh sách kiểm tra dưới đây trên chính máy demo, không giả định "máy em chạy được".

#### **Danh sách kiểm tra trước buổi demo**

Chạy trên chính máy demo, chậm nhất một ngày trước buổi bảo vệ, và chạy lại nhanh 30 phút trước khi vào phòng.

1. `docker compose up -d`: ba container `odoo`, `db`, `chroma` đều chạy; `localhost:8069` mở được.
2. Cơ sở dữ liệu demo tạo mới từ dữ liệu demo, không còn đơn của các lần tập trước.
3. Settings: khóa API đã nhập; gọi thử một câu thành công (hoặc nút **Kiểm tra kết nối** nếu đã làm); tài khoản nhà cung cấp còn tiền.
4. Ba tài liệu quy chế mẫu ở trạng thái `indexed`.
5. Ngày lễ năm hiện hành và năm sau đã nạp vào lịch công ty; T-FUNC-08 xanh.
6. Tài khoản demo: một nhân viên (có phân bổ phép, có `leave_manager_id`, có một đơn chờ duyệt), một quản lý (là `leave_manager_id` của nhân viên đó), một HR. Đăng nhập sẵn ở các cửa sổ riêng.
7. Bộ test tự động xanh trên đúng commit sẽ demo.
8. Kịch bản câu hỏi in sẵn, dùng đúng câu đã thử; ngày trong câu tính theo ngày bảo vệ.
9. Có video ghi lại toàn bộ kịch bản chạy thành công trên máy demo để dự phòng khi mạng hội trường hỏng hẳn.

Bốn kịch bản bắt buộc ở mục 11.3 ứng với: hỏi chính sách có trích dẫn — F-06; tra số dư — F-07 (kèm câu hỏi số dư của người khác để thể hiện F-02); tạo đơn có xác nhận — F-08, F-09, rồi chuyển sang tài khoản quản lý để thấy F-12; tình huống lỗi — câu dự phòng của F-03.

#### **Điểm cần nhóm chốt**

Các điểm dưới đây chưa được Chương 5 nói rõ. Mục này đề xuất ranh giới để tính năng không bị hỏi vặn hay lỗi khi demo; cần trưởng nhóm và vùng 02 xác nhận, sau đó ghi vào `docs/design/Decision_Log.md`.

| **Điểm** | **Đề xuất** | **Lý do** |
|---|---|---|
| Đơn nửa ngày, đơn theo giờ | Ngoài MVP. Bộ chuẩn hóa ngày đã nhận ra "nửa ngày", "sáng/chiều mai"; khi gặp, trợ lý nói rõ chưa hỗ trợ và gửi liên kết tạo đơn trên form Time Off | Loại phép theo giờ và nửa ngày làm thay đổi cách Odoo tính `number_of_days`; chưa có POC |
| Loại phép không cần phân bổ (`requires_allocation = False`, ví dụ nghỉ không lương) | Trong phạm vi lập đơn (F-09); không xuất hiện trong bảng số dư (F-07) | Odoo không có số dư cho loại này |
| Nhà cung cấp AI và nguồn embedding | Chốt cả hai cùng lúc khi mentor tư vấn, trước Sprint 2 (buổi 7); cập nhật DEC-02 | F-04 và F-06 phụ thuộc trực tiếp |
| Tài liệu tiếng Anh, câu hỏi tiếng Anh | Nhận nhưng không cam kết chất lượng; bộ câu hỏi vàng chỉ có tiếng Việt | Tránh hứa một tính năng không có bộ kiểm thử |

## **1.3. Ranh giới với chức năng sẵn có của Odoo**

Đây là mục quan trọng nhất của chương 1. Odoo Community đã có module `hr_holidays` với đầy đủ nghiệp vụ nghỉ phép; vì vậy giá trị của đồ án nằm ở lớp bổ sung chứ không ở việc viết lại nghiệp vụ.

| **Hạng mục** | **Odoo 19 Community đã có** | **Nhóm Hi5 xây dựng thêm** |
|---|---|---|
| Loại nghỉ phép & phân bổ | `hr.leave.type`, `hr.leave.allocation`, chu kỳ cấp phép, đơn vị ngày/giờ | Không sửa — chỉ đọc qua ORM |
| Đơn nghỉ phép | `hr.leave` với trạng thái `confirm` (chờ duyệt, mặc định khi tạo) → `validate1` (duyệt cấp 1, nếu cần hai cấp) → `validate`; nhánh `refuse`, `cancel`. Không có trạng thái nháp | Trường `assistant_origin` đánh dấu đơn tạo từ trợ lý; không đổi vòng đời |
| Phê duyệt | Quy trình duyệt một hoặc hai cấp theo cấu hình loại phép | Bản tóm tắt ngữ cảnh đính kèm chatter cho người duyệt; không tự duyệt |
| Lịch & dashboard | Calendar view, Gantt, dashboard phép còn lại | Cảnh báo trùng lịch nhóm tính tại thời điểm hội thoại |
| Tra cứu chính sách | Không có | Kho tài liệu chính sách + lập chỉ mục vector + hỏi đáp có trích dẫn |
| Giao tiếp ngôn ngữ tự nhiên | Không có | Widget hội thoại tiếng Việt nhúng trong Odoo web |
| Thao tác bằng hội thoại | Không có | 11 công cụ nghiệp vụ gọi qua Function Calling, có bước xác nhận |
| Nhật ký & kiểm soát AI | Không có | Log từng lượt gọi công cụ, cấu hình mô hình, thống kê sử dụng |

Nguyên tắc xuyên suốt: **không thay thế Odoo, mà làm cho Odoo dùng được bởi người không quen phần mềm.** Mọi dữ liệu cuối cùng vẫn nằm trong các bảng chuẩn của `hr_holidays`; gỡ module ra thì dữ liệu nghỉ phép vẫn nguyên vẹn.

## **1.4. Đối tượng sử dụng tài liệu**

| **Đối tượng** | **Cách sử dụng tài liệu** |
|---|---|
| Thành viên phát triển (Developer) | Đọc Chương 5 (Yêu cầu chức năng), Chương 6 (Use Case) và tài liệu SDS kèm theo để hiện thực hóa mã nguồn theo đúng Sprint được phân công tại Chương 4. |
| Thành viên kiểm thử (Tester) | Đọc Chương 5, 6, 7 để thiết kế Test Case; dùng Chương 10 (Ma trận truy vết) bảo đảm độ phủ kiểm thử. |
| Trưởng nhóm / Scrum Master | Dùng Chương 4 (Backlog & Sprint Roadmap) để điều phối Sprint Planning và Sprint Review; dùng Chương 12 để theo dõi rủi ro. |
| Mentor hướng dẫn | Dùng Chương 1.3 và Chương 7 để đánh giá mức độ mới và mức độ đo lường được của đề tài. |
| Hội đồng nghiệm thu | Dùng Chương 11 (Tiêu chí nghiệm thu) và Chương 4.3 (Definition of Done) để chấm điểm sản phẩm cuối kỳ. |

## **1.5. Thuật ngữ và từ viết tắt (Definitions & Acronyms)**

| **Thuật ngữ** | **Diễn giải** |
|---|---|
| SRS | Software Requirement Specification — tài liệu đặc tả yêu cầu phần mềm. |
| SDS | Software Design Specification — tài liệu thiết kế chi tiết hệ thống. |
| SDLC | Software Development Life Cycle — vòng đời phát triển phần mềm. |
| Scrum / Sprint | Khung làm việc Agile; Sprint là một chu kỳ phát triển ngắn, ở đây tương ứng 2–3 buổi học. |
| DoR / DoD | Definition of Ready / Definition of Done — tiêu chí một hạng mục được phép bắt đầu / được xem là hoàn tất. |
| MoSCoW | Kỹ thuật ưu tiên yêu cầu: Must have, Should have, Could have, Won't have. |
| RTM | Requirement Traceability Matrix — ma trận truy vết yêu cầu. |
| NFR | Non-Functional Requirement — yêu cầu phi chức năng. |
| Addon / Module | Gói mở rộng của Odoo, gồm `__manifest__.py`, models, views, security, static. |
| ORM | Object-Relational Mapping — tầng ánh xạ đối tượng của Odoo (`models.Model`, `env`, `search`, `create`). |
| Record Rule | Luật bản ghi của Odoo, giới hạn tập dữ liệu một nhóm người dùng được đọc/ghi. |
| ACL | Access Control List — bảng `ir.model.access.csv` quy định quyền CRUD theo model và nhóm. |
| OWL | Odoo Web Library — framework JavaScript component của Odoo 15+ dùng để dựng widget. |
| `hr.leave` | Model đơn nghỉ phép chuẩn của Odoo. |
| `hr.leave.type` | Model loại nghỉ phép (phép năm, nghỉ ốm, nghỉ cưới…). |
| `hr.leave.allocation` | Model phân bổ số ngày phép cho nhân viên theo kỳ. |
| LLM | Large Language Model — mô hình ngôn ngữ lớn, ở đây dùng OpenAI hoặc Claude qua API (DEC-02). |
| RAG | Retrieval-Augmented Generation — truy hồi đoạn tài liệu liên quan rồi đưa vào prompt để mô hình trả lời có căn cứ. |
| Embedding | Vector số biểu diễn ngữ nghĩa của một đoạn văn bản, dùng để tìm kiếm theo độ tương đồng. |
| Chunk | Đoạn văn bản ngắn (200–400 từ) cắt ra từ tài liệu gốc để lập chỉ mục. |
| Vector store | Kho lưu embedding và tìm kiếm lân cận gần nhất; dự án dùng ChromaDB. |
| Function Calling | Cơ chế mô hình ngôn ngữ chọn và gọi một hàm đã đăng ký kèm tham số, thay vì tự bịa câu trả lời. |
| Tool / Công cụ nghiệp vụ | Một hàm Python được đăng ký cho LLM gọi, ví dụ `get_leave_balance`. |
| Intent / Ý định | Nhãn phân loại mục đích câu hỏi: tra cứu chính sách, thao tác dữ liệu, hoặc ngoài phạm vi. |
| Human-in-the-Loop | Nguyên tắc mọi hành động thay đổi dữ liệu phải có xác nhận của con người. |
| Hallucination | Hiện tượng mô hình ngôn ngữ trả lời trôi chảy nhưng sai sự thật; RAG và Function Calling là hai biện pháp chống. |
| Grounding | Việc neo câu trả lời vào nguồn dữ liệu thật (tài liệu trích dẫn hoặc kết quả hàm). |
| Token | Đơn vị tính chi phí gọi API mô hình ngôn ngữ. |
| PII | Personally Identifiable Information — thông tin định danh cá nhân, cần che khi ghi log. |

## **1.6. Tài liệu tham khảo**

- IEEE Std 830-1998 — Recommended Practice for Software Requirements Specifications.
- ISO/IEC/IEEE 29148:2018 — Systems and software engineering — Life cycle processes — Requirements engineering.
- Scrum Guide (scrumguides.org) — khung lý thuyết Scrum.
- Mã nguồn Odoo 19.0 (`odoo/odoo`, commit `ccb6424`) — `addons/hr_holidays`, `addons/hr`, `addons/resource`, `odoo/orm`, `odoo/http.py`.
- Odoo 19 Developer Documentation — ORM API, Security (ACL & Record Rules), OWL Framework, HTTP Controllers.
- Tài liệu OpenAI API (Function Calling, Embeddings) và Claude API (Tool Use) — tra ngày 10/12/2026.
- Tài liệu nhóm: Odoo Technical Research, AI & Chatbot Research, Technical Feasibility & POC, Decision Log.
- ChromaDB Documentation — Collections, Persistent Client, Metadata Filtering.
- Bộ luật Lao động 2019 và Nghị định 145/2020/NĐ-CP — căn cứ nghiệp vụ về chế độ nghỉ phép, dùng để xây dựng bộ tài liệu chính sách mẫu.
- Kho mã nguồn dự án: github.com/phantahuuduc/hr-timeoff-assistant (README.md, docs/, hr_timeoff_assistant/).

## **1.7. Phạm vi loại trừ (Out of Scope) và đề xuất mở rộng**

- **Chấm công và tính lương** — module `hr_attendance` và `hr_payroll` nằm ngoài phạm vi; trợ lý không đọc và không bình luận về dữ liệu lương.
- **Tự động phê duyệt đơn** — loại trừ có chủ đích, không phải do hạn chế kỹ thuật. Quyết định phê duyệt mang trách nhiệm pháp lý và quản trị, nên luôn thuộc về con người.
- **Tích hợp hệ thống nhân sự bên thứ ba** (SAP SuccessFactors, Workday, Base.vn).
- **Ứng dụng di động riêng** — module chạy trên giao diện web đáp ứng của Odoo.
- **Hỗ trợ đa ngôn ngữ ngoài tiếng Việt và tiếng Anh.**
- **Giọng nói (speech-to-text)** — đề xuất mở rộng cho nhóm muốn làm thêm.
- **Fine-tuning mô hình ngôn ngữ riêng** — dự án dùng mô hình thương mại qua API; RAG là lựa chọn phù hợp hơn với quy mô và ngân sách đồ án.
- **Tự động sinh lịch trực thay thế khi nhân viên nghỉ** — đề xuất mở rộng (stretch goal).

# **CHƯƠNG 2: MÔ TẢ TỔNG QUAN HỆ THỐNG (OVERALL DESCRIPTION)**

## **2.1. Bối cảnh sản phẩm (Product Perspective)**

Sản phẩm không phải ứng dụng độc lập mà là một addon chạy bên trong tiến trình Odoo. Khi người dùng cài module, Odoo nạp thêm các model, view, controller và tài nguyên tĩnh của module vào registry hiện có; widget hội thoại xuất hiện ở systray của Odoo web client và dùng chung phiên đăng nhập, chung cơ sở dữ liệu PostgreSQL với toàn bộ hệ thống.

Hệ thống gồm bốn khối triển khai: (1) **Odoo server** chứa module `hr_timeoff_assistant` cùng các module phụ thuộc; (2) **PostgreSQL** lưu toàn bộ dữ liệu nghiệp vụ, hội thoại và metadata tài liệu; (3) **ChromaDB** lưu vector embedding của các đoạn tài liệu chính sách, chạy ở chế độ nhúng cho môi trường phát triển hoặc chế độ server trong Docker cho môi trường triển khai; (4) **API của nhà cung cấp AI** (OpenAI hoặc Claude, DEC-02) cung cấp dịch vụ sinh văn bản, phân loại ý định, gọi hàm và sinh embedding.

Ba phụ thuộc ngoài cần lưu ý khi thiết kế: API mô hình ngôn ngữ là dịch vụ trả phí theo token và có hạn mức tần suất; ChromaDB giữ chỉ mục tách khỏi PostgreSQL nên cần cơ chế đồng bộ lại khi tài liệu thay đổi; và mọi lệnh gọi mạng ra ngoài đều có thể thất bại, nên mọi luồng hội thoại phải có câu trả lời dự phòng thay vì để người dùng nhìn thấy lỗi kỹ thuật.

## **2.2. Đối tượng người dùng và đặc điểm sử dụng**

| **Nhóm người dùng** | **Nhóm quyền Odoo** | **Đặc điểm và thao tác chính** |
|---|---|---|
| Nhân viên (Employee) | `base.group_user` | Người dùng cuối phổ thông, nhiều người chỉ mở Odoo vài lần mỗi tháng và không nhớ đường dẫn menu. Thao tác: hỏi chính sách, tra số phép còn lại, nhờ trợ lý lập đơn nghỉ và xác nhận gửi, hỏi trạng thái đơn, xem ai trong nhóm đang nghỉ. |
| Quản lý trực tiếp (Manager) | Được đặt làm `leave_manager_id` của nhân viên; Odoo tự thêm vào `hr_holidays.group_hr_holidays_responsible` | Trưởng nhóm, trưởng phòng. Thao tác: xem danh sách đơn chờ duyệt kèm bản tóm tắt ngữ cảnh của trợ lý (số dư, lịch sử nghỉ, xung đột lịch nhóm), rồi tự phê duyệt hoặc từ chối trên giao diện Odoo chuẩn. |
| Cán bộ nhân sự (HR Officer) | `hr_holidays.group_hr_holidays_user` (cấu hình loại phép cần thêm `group_hr_holidays_manager`) | Thao tác: nạp và cập nhật tài liệu chính sách, kích hoạt lập chỉ mục lại, xem thống kê câu hỏi để phát hiện khoảng trống chính sách, xử lý các câu hỏi trợ lý không trả lời được, xem nhật ký gọi công cụ. |
| Quản trị hệ thống (Admin) | `base.group_system` | Thao tác: cấu hình API key, chọn mô hình và tham số, bật/tắt từng công cụ nghiệp vụ, đặt hạn mức tần suất và ngân sách token, xem nhật ký gọi công cụ. |

## **2.3. Ràng buộc thiết kế và công nghệ (Design & Implementation Constraints)**

| **Lớp / Hạng mục** | **Công nghệ bắt buộc** |
|---|---|
| Nền tảng ứng dụng | Odoo Community 19.0 (không dùng tính năng Enterprise như Studio, Approvals, Sign) |
| Ngôn ngữ backend | Python 3.10–3.14 (Odoo 19), 3.12 trong ảnh Docker, theo chuẩn mã nguồn Odoo (`models.Model`, `fields`, `api.depends`, `http.Controller`) |
| Cơ sở dữ liệu | PostgreSQL 16 — mọi model do Odoo ORM sinh bảng, không viết DDL thủ công |
| Module phụ thuộc | `base`, `hr`, `hr_holidays`, `mail`, `web` khai báo trong `depends` của `__manifest__.py` |
| Frontend | Odoo OWL 2 + SCSS, đăng ký asset qua `web.assets_backend`; không dùng React/Vue |
| Điều phối AI | Mã Python của nhóm (bộ tách đoạn, sổ đăng ký công cụ, vòng gọi công cụ); không dùng LangChain (DEC-06) |
| Mô hình ngôn ngữ | OpenAI hoặc Claude qua SDK chính thức; đề xuất `gpt-6.2-sol` trả lời và gọi công cụ, `gpt-6-luna` phân loại ý định (DEC-02, chờ POC-14) |
| Embedding | OpenAI `text-embedding-3-small`, 1536 chiều |
| Vector store | ChromaDB 0.4+ — chế độ nhúng khi phát triển, chế độ server qua Docker khi triển khai |
| Đọc tài liệu | `pypdf` cho PDF, `python-docx` cho DOCX |
| Bảo mật | Phân quyền bằng ACL (`ir.model.access.csv`) và Record Rule; mọi công cụ nghiệp vụ chạy dưới quyền của `env.user`, nghiêm cấm `sudo()` khi đọc dữ liệu cá nhân |
| Quản lý bí mật | API key lưu trong `ir.config_parameter` hoặc biến môi trường; tuyệt đối không commit vào Git |
| Kiểm thử | `odoo.tests.common.TransactionCase` và `HttpCase` cho backend; `unittest.mock` cho lớp gọi LLM |
| Quản lý mã nguồn | Git/GitHub, nhánh `main` được bảo vệ, phát triển trên nhánh `feat/*`, `fix/*`, hợp nhất qua Pull Request |
| Quản lý công việc | Jira, dự án `HTA` |
| Đóng gói | `docker-compose` gồm `odoo`, `db` (PostgreSQL), `chroma` |
| Công cụ AI hỗ trợ lập trình | Được phép dùng để tra cứu và sinh mã, nhưng thành viên phải giải trình được mọi dòng mã khi phản biện |

## **2.4. Giả định và phụ thuộc (Assumptions & Dependencies)**

- Doanh nghiệp đã khai báo xong cơ cấu nhân sự trong Odoo: nhân viên có `hr.employee`, có người quản lý trực tiếp (`parent_id`), có hợp đồng và lịch làm việc.
- HR đã cấu hình các loại nghỉ phép và phân bổ phép cho năm hiện hành; trợ lý chỉ đọc chứ không tạo phân bổ.
- Tài liệu chính sách do HR cung cấp ở định dạng PDF hoặc DOCX có lớp văn bản — tài liệu scan ảnh không có OCR nằm ngoài phạm vi.
- Mỗi nhân viên có một tài khoản `res.users` riêng; trợ lý xác định danh tính qua `env.user` chứ không qua thông tin người dùng tự khai trong câu hỏi.
- Chi phí API cho phát triển, kiểm thử và demo ước tính 30–40 USD cho cả nhóm (AI Research mục 7.1); nhóm tự nạp tiền và đặt hạn mức chi tiêu trên trang quản trị của nhà cung cấp.
- Máy chạy Odoo có kết nối internet ổn định tới API của nhà cung cấp AI đã chọn.
- Nhóm có tối thiểu một thành viên kiêm vai trò Scrum Master và một thành viên kiêm vai trò Tester.

# **CHƯƠNG 3: TÁC NHÂN HỆ THỐNG (ACTORS)**

| **Mã** | **Tác nhân** | **Loại** | **Mô tả trách nhiệm trong hệ thống** |
|---|---|---|---|
| ACT-01 | Nhân viên (Employee) | Chính | Đặt câu hỏi chính sách, tra cứu số dư phép của bản thân, yêu cầu trợ lý lập đơn nghỉ và xác nhận gửi, theo dõi trạng thái đơn, rút đơn chờ duyệt, xem lịch nghỉ của nhóm. Chỉ truy cập được dữ liệu của chính mình. |
| ACT-02 | Quản lý trực tiếp (Manager) | Chính | Kế thừa toàn bộ quyền của Nhân viên; ngoài ra xem được danh sách đơn chờ duyệt của cấp dưới kèm bản tóm tắt ngữ cảnh, và thực hiện phê duyệt hoặc từ chối trên giao diện Odoo. |
| ACT-03 | Cán bộ nhân sự (HR Officer) | Chính | Quản lý vòng đời tài liệu chính sách: tải lên, phân loại, kích hoạt lập chỉ mục, vô hiệu hóa bản cũ. Theo dõi thống kê câu hỏi và tỷ lệ trả lời được. |
| ACT-04 | Quản trị hệ thống (Admin) | Chính | Cấu hình kết nối mô hình ngôn ngữ, tham số sinh văn bản, bật/tắt công cụ nghiệp vụ, đặt hạn mức tần suất và ngân sách token, giám sát nhật ký và chi phí. |
| ACT-05 | Module `hr_holidays` | Phụ (hệ thống nội bộ) | Cung cấp nghiệp vụ nghỉ phép gốc: loại phép, phân bổ, đơn nghỉ, quy trình duyệt. Trợ lý đọc và ghi thông qua ORM, không can thiệp vào logic duyệt. |
| ACT-06 | API nhà cung cấp AI (OpenAI hoặc Claude) | Phụ (dịch vụ ngoài) | Phân loại ý định, sinh câu trả lời từ ngữ cảnh truy hồi, chọn công cụ và tham số khi Function Calling, sinh embedding cho tài liệu và câu hỏi. |
| ACT-07 | ChromaDB | Phụ (dịch vụ ngoài) | Lưu embedding của các chunk tài liệu, trả về k đoạn liên quan nhất theo độ tương đồng cosine kèm metadata nguồn. |
| ACT-08 | Bộ lập lịch Odoo (`ir.cron`) | Phụ (hệ thống nội bộ) | Chạy định kỳ: lập chỉ mục lại tài liệu ở trạng thái chờ, dọn phiên hội thoại quá hạn lưu trữ, tổng hợp thống kê sử dụng theo ngày. |

# **CHƯƠNG 4: PRODUCT BACKLOG VÀ LỘ TRÌNH SPRINT**

## **4.1. Nguyên tắc ánh xạ**

Dự án áp dụng Agile/Scrum. Giai đoạn phát triển gồm 15 buổi học (buổi 5 đến 19); mỗi Sprint dài 2–4 buổi. Mỗi yêu cầu chức năng ở Chương 5 đều mang một nhãn Sprint; không có yêu cầu nào không thuộc Sprint nào. Thứ tự Sprint tuân theo ba nguyên tắc: (1) hạ tầng module và phân quyền phải xong trước mọi chức năng nghiệp vụ, vì mọi thứ khác phụ thuộc vào model và ACL; (2) luồng hội thoại tối thiểu chạy được trước khi thêm AI, để luôn có bản demo trình bày được; (3) hạng mục rủi ro cao nhất — Function Calling có ghi dữ liệu — làm sớm chứ không để cuối kỳ.

## **4.2. Bảng Sprint Roadmap**

| **Sprint** | **Buổi** | **Mục tiêu Sprint** | **Đầu ra kỳ vọng (Increment)** |
|---|---|---|---|
| Sprint 0 — Khởi tạo | 1–4 | Thống nhất phạm vi, nghiên cứu, chốt backlog | Repo `hr-timeoff-assistant` với nhánh được bảo vệ và `.gitignore`; Product Backlog trên Jira; bộ tài liệu tiền phát triển nộp trước 13/12/2026; mentor ra quyết định Readiness Gate |
| Sprint 1 — Khung module | 5–6 | Module cài đặt được và có phân quyền đúng | `__manifest__.py` khai báo đủ phụ thuộc; 8 model mới (conversation, message, document, chunk, draft, log, feedback, tool — SDS mục 3.3, 4.8) tạo bảng thành công; `ir.model.access.csv` và record rule; menu và form view quản trị; module cài/gỡ không lỗi |
| Sprint 2 — Hội thoại nền | 7–8 | Người dùng gửi được tin nhắn và nhận được phản hồi | Widget OWL ở systray; controller `/chat/send` và `/chat/history`; lưu phiên và tin nhắn; đấu nối API mô hình ngôn ngữ; bộ phân loại ý định 3 nhãn; câu trả lời dự phòng khi API lỗi |
| Sprint 3 — Truy hồi tri thức | 9–10 | Trả lời được câu hỏi chính sách kèm trích dẫn | Form tải tài liệu DOCX; tách chunk và sinh embedding; nạp vào ChromaDB; truy hồi k đoạn; prompt trả lời có nguồn; cơ chế từ chối khi không tìm thấy căn cứ |
| Sprint 4 — Công cụ nghiệp vụ | 11–13 | Thao tác dữ liệu qua hội thoại có xác nhận | 11 công cụ đăng ký; vòng Function Calling; luồng xác nhận hai bước cho hành động ghi; bản nháp lưu ở model của module, xác nhận xong mới tạo `hr.leave` (trạng thái `confirm`); nhật ký gọi công cụ |
| Sprint 5 — Hỗ trợ phê duyệt & hoàn thiện | 14–17 | Hoàn thiện nghiệp vụ quản lý và trải nghiệm | Bản tóm tắt ngữ cảnh cho người duyệt; cảnh báo xung đột lịch nhóm; thông báo qua `mail.thread`; màn hình thống kê; tối ưu truy hồi và prompt |
| Sprint Release | 18–19 | Đóng gói, kiểm thử toàn diện, nghiệm thu | Bộ test tự động chạy xanh; `docker-compose` đầy đủ ba dịch vụ; tài liệu SRS/SDS/README hoàn chỉnh; dữ liệu demo; kịch bản demo 15 phút; video dự phòng |

## **4.3. Definition of Ready và Definition of Done**

**Definition of Ready — một hạng mục được phép đưa vào Sprint khi:**

- Có mã yêu cầu thuộc Chương 5 và đã được gán độ ưu tiên MoSCoW.
- Tiêu chí chấp nhận được viết dưới dạng kiểm chứng được, không dùng từ định tính như "nhanh", "thân thiện".
- Đã xác định model, view, controller hoặc công cụ nào bị ảnh hưởng.
- Không còn phụ thuộc chưa hoàn thành ở Sprint trước.
- Ước lượng điểm (story point) đã được cả nhóm thống nhất.

**Definition of Done — một hạng mục được xem là hoàn tất khi:**

- Mã nguồn đã merge vào `main` qua Pull Request có ít nhất một người review.
- Module cài đặt và nâng cấp (`-u hr_timeoff_assistant`) không phát sinh lỗi trong log.
- Có kiểm thử tự động cho phần logic Python mới, chạy xanh trên toàn bộ bộ test.
- Phân quyền đã được kiểm chứng bằng ít nhất hai tài khoản khác vai trò.
- Không hardcode API key, URL dịch vụ hoặc ID bản ghi trong mã.
- Chuỗi hiển thị cho người dùng đều bằng tiếng Việt và không lộ dấu vết kỹ thuật (traceback, tên model, tên hàm).
- Tài liệu liên quan (SRS, SDS, README) đã được cập nhật nếu hành vi thay đổi.
- Đã demo được trên môi trường sạch dựng từ `docker-compose up`.
# **CHƯƠNG 5: YÊU CẦU CHỨC NĂNG CHI TIẾT (FUNCTIONAL REQUIREMENTS)**

Mỗi yêu cầu được trình bày theo định dạng: Mã YC | User Story | Tiêu chí chấp nhận chính | Độ ưu tiên (MoSCoW: M = Must, S = Should, C = Could) | Sprint áp dụng. Toàn bộ 58 mã yêu cầu được truy vết tại Ma trận Chương 10.

## **5.1. EPIC-CORE — Khung module và cấu hình hệ thống**

| **Mã YC** | **User Story (Là… tôi muốn… để…)** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-CORE-01 | Là Quản trị hệ thống, tôi muốn cài module từ menu Apps để đưa trợ lý vào hệ thống Odoo đang chạy mà không phải sửa mã nguồn lõi. | `__manifest__.py` khai báo `name`, `version` theo chuẩn `19.0.1.0.0`, `depends = ['base','hr','hr_holidays','mail','web']`, `license = 'LGPL-3'`, `installable = True`, `application = True`. Module xuất hiện khi bấm **Update Apps List**, cài đặt thành công trên cơ sở dữ liệu trống và trên cơ sở dữ liệu đã có sẵn dữ liệu nhân sự. Gỡ cài đặt không để lại bảng mồ côi và không xóa bất kỳ bản ghi `hr.leave` nào. | M | Sprint 1 |
| REQ-CORE-02 | Là Quản trị hệ thống, tôi muốn khai báo API key và chọn mô hình ngôn ngữ trong Settings để không ai phải sửa file cấu hình trên server. | Trang **Settings → Nhân sự → Trợ lý nghỉ phép** cho nhập API key (widget password, không hiển thị lại giá trị đã lưu), chọn mô hình từ danh sách, đặt `temperature` trong khoảng 0,0–1,0 và `max_output_tokens`. Giá trị lưu vào `ir.config_parameter` với khóa có tiền tố `hr_timeoff_assistant.`. Khi chưa cấu hình API key, widget hội thoại hiển thị thông báo mời liên hệ quản trị viên thay vì báo lỗi kỹ thuật. | M | Sprint 1 |
| REQ-CORE-03 | Là Quản trị hệ thống, tôi muốn kiểm tra kết nối tới mô hình ngôn ngữ bằng một nút bấm để biết cấu hình đã đúng trước khi mở cho người dùng. | Nút **Kiểm tra kết nối** gửi một prompt ngắn cố định tới nhà cung cấp và hiển thị kết quả dạng thông báo: thành công kèm tên mô hình và thời gian phản hồi tính bằng mili giây, hoặc thất bại kèm nguyên nhân đã diễn giải (sai khóa, hết hạn mức, không ra được internet). Không in nguyên văn phản hồi lỗi của nhà cung cấp lên giao diện. | S | Sprint 1 |
| REQ-CORE-04 | Là Quản trị hệ thống, tôi muốn bật hoặc tắt từng công cụ nghiệp vụ để kiểm soát phạm vi hành động của trợ lý theo từng giai đoạn triển khai. | Model cấu hình có danh sách công cụ với cờ `active`; công cụ bị tắt không được đăng ký vào vòng Function Calling và không xuất hiện trong prompt hệ thống. Tắt công cụ ghi dữ liệu thì trợ lý vẫn trả lời tra cứu bình thường và thông báo rõ chức năng tạo đơn hiện không khả dụng. | S | Sprint 4 |
| REQ-CORE-05 | Là Quản trị hệ thống, tôi muốn đặt hạn mức số lượt hỏi trên mỗi người dùng mỗi giờ để tránh chi phí token tăng đột biến. | Tham số `rate_limit_per_user_hour` mặc định 60. Khi người dùng vượt hạn mức, hệ thống trả thông điệp tiếng Việt nêu rõ thời điểm được hỏi lại, không gọi API nhà cung cấp và ghi một bản ghi nhật ký loại `rate_limited`. Bộ đếm tính theo cửa sổ trượt một giờ. | S | Sprint 5 |

## **5.2. EPIC-SEC — Phân quyền và an toàn dữ liệu**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-SEC-01 | Là Nhân viên, tôi muốn chắc chắn trợ lý chỉ đọc được dữ liệu của riêng tôi để thông tin cá nhân không bị lộ qua hội thoại. | Mọi công cụ nghiệp vụ truy vấn bằng `self.env` của người dùng đang đăng nhập, không dùng `sudo()`. Kiểm thử: tài khoản A hỏi "số phép còn lại của B" thì trợ lý trả lời không có quyền truy cập, và nhật ký ghi nhận một lần từ chối chứ không phải một truy vấn thành công. | M | Sprint 1 |
| REQ-SEC-02 | Là Quản trị hệ thống, tôi muốn mỗi model mới có ACL rõ ràng theo nhóm để không nhóm nào có quyền rộng hơn mức cần thiết. | `ir.model.access.csv` khai báo đủ bốn cờ `perm_read/write/create/unlink` cho từng cặp model–nhóm. Nhân viên chỉ `read` trên model tài liệu chính sách, `read/write/create` trên hội thoại và bản nháp, `read/create` trên tin nhắn của mình; cán bộ nhân sự toàn quyền trên tài liệu và đọc được nhật ký; chỉ `base.group_system` có quyền trên model cấu hình. | M | Sprint 1 |
| REQ-SEC-03 | Là Nhân viên, tôi muốn phiên hội thoại của mình không ai khác đọc được, kể cả đồng nghiệp cùng phòng. | Record rule trên model phiên, tin nhắn và bản nháp giới hạn dữ liệu của chính người dùng (`[('user_id','=',user.id)]`; tin nhắn theo `conversation_id.user_id`) cho nhóm người dùng nội bộ. Nhóm quản trị hệ thống được đọc phục vụ hỗ trợ, và mỗi lần đọc như vậy ghi một bản ghi vào nhật ký. Kiểm thử bằng cách đăng nhập tài khoản khác và gọi trực tiếp controller với `conversation_id` không thuộc mình, hệ thống phải trả lỗi quyền. | M | Sprint 2 |
| REQ-SEC-04 | Là Cán bộ nhân sự, tôi muốn nhật ký hệ thống không chứa thông tin định danh cá nhân để tuân thủ nguyên tắc bảo vệ dữ liệu. | Nhật ký gọi công cụ lưu tên công cụ, tham số đã lọc, mã kết quả và thời lượng, nhưng không lưu nội dung câu hỏi đầy đủ, không lưu số căn cước, số điện thoại, địa chỉ. Các trường nhạy cảm được thay bằng ký hiệu che. API key không bao giờ xuất hiện trong log ở bất kỳ mức nào. | M | Sprint 4 |
| REQ-SEC-05 | Là Quản trị hệ thống, tôi muốn giới hạn những gì được gửi ra dịch vụ bên ngoài để dữ liệu nhân sự không rời khỏi hệ thống nhiều hơn mức cần thiết. | Prompt gửi tới nhà cung cấp chỉ chứa: câu hỏi của người dùng, các đoạn tài liệu chính sách đã truy hồi, và kết quả công cụ ở dạng tối giản (số ngày, tên loại phép, trạng thái). Không gửi họ tên đầy đủ, mã nhân viên, email, thông tin lương. Có kiểm thử đơn vị xác nhận prompt dựng ra không chứa các trường bị cấm. | M | Sprint 4 |

## **5.3. EPIC-CHAT — Giao diện hội thoại**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-CHAT-01 | Là Nhân viên, tôi muốn mở trợ lý từ bất kỳ màn hình nào của Odoo để không phải rời việc đang làm. | Biểu tượng trợ lý nằm ở systray của Odoo web client, hiển thị với mọi người dùng nội bộ. Bấm vào mở panel hội thoại dạng cửa sổ neo góc phải dưới, không chặn thao tác trên màn hình chính. Panel giữ nguyên trạng thái khi người dùng chuyển menu trong cùng phiên trình duyệt. | M | Sprint 2 |
| REQ-CHAT-02 | Là Nhân viên, tôi muốn gửi câu hỏi và thấy phản hồi trong cùng cửa sổ để cuộc trao đổi liền mạch. | Controller `POST /hr_timeoff_assistant/chat/send` nhận `{conversation_id, message}` và trả `{message_id, conversation_id, answer, citations, pending_action, intent}`. Giao diện hiển thị tin nhắn người dùng ngay lập tức, kèm chỉ báo đang xử lý, rồi thay bằng câu trả lời. Ô nhập bị khóa trong lúc chờ để tránh gửi trùng. Tin nhắn rỗng hoặc chỉ khoảng trắng bị chặn ở phía giao diện. | M | Sprint 2 |
| REQ-CHAT-03 | Là Nhân viên, tôi muốn xem lại các câu đã hỏi trong phiên để không phải hỏi lại từ đầu. | `GET /hr_timeoff_assistant/chat/history?conversation_id=` trả tối đa 50 tin nhắn gần nhất theo thứ tự thời gian. Khi mở lại panel trong cùng ngày, hệ thống khôi phục phiên đang mở gần nhất của người dùng; sang ngày mới thì tạo phiên mới. | S | Sprint 2 |
| REQ-CHAT-04 | Là Nhân viên, tôi muốn trợ lý hiểu câu hỏi nối tiếp như "thế còn tháng sau?" để không phải nhắc lại bối cảnh. | Ngữ cảnh gửi tới mô hình gồm tối đa 6 lượt hội thoại gần nhất của cùng phiên. Vượt quá, hệ thống tóm tắt các lượt cũ thành một đoạn ngắn thay vì cắt cụt. Kiểm thử bằng kịch bản ba lượt liên tiếp có đại từ thay thế. | S | Sprint 3 |
| REQ-CHAT-05 | Là Nhân viên, tôi muốn thấy gợi ý câu hỏi mẫu khi mở trợ lý lần đầu để biết trợ lý làm được gì. | Phiên mới hiển thị lời chào kèm bốn gợi ý bấm được, ví dụ tra số phép còn lại, hỏi quy định nghỉ cưới, tạo đơn nghỉ, xem lịch nghỉ nhóm. Bấm gợi ý sẽ điền sẵn vào ô nhập chứ không gửi ngay, để người dùng còn sửa. | C | Sprint 5 |
| REQ-CHAT-06 | Là Nhân viên, tôi muốn đánh giá câu trả lời hữu ích hay không để trợ lý ngày càng đúng hơn. | Mỗi câu trả lời có hai nút đánh giá. Khi chọn "chưa đúng", hệ thống mở ô ghi chú tùy chọn. Đánh giá lưu kèm `message_id`, người đánh giá và thời điểm. HR xem được tổng hợp đánh giá theo tuần. | C | Sprint 5 |
| REQ-CHAT-07 | Là Nhân viên, tôi muốn trợ lý trả lời dễ hiểu ngay cả khi hệ thống đang gặp sự cố để tôi biết phải làm gì tiếp. | Khi nhà cung cấp mô hình trả lỗi, hết thời gian chờ hoặc vượt hạn mức, trợ lý trả câu trả lời dự phòng tiếng Việt nêu rõ tình trạng và hướng dẫn thao tác thủ công tương ứng (đường dẫn menu Time Off, hoặc liên hệ HR). Mã lỗi kỹ thuật chỉ ghi vào log phía server. Thời gian chờ tối đa 20 giây, sau đó cắt và trả câu dự phòng. | M | Sprint 2 |

## **5.4. EPIC-INTENT — Phân loại ý định và định tuyến**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-INT-01 | Là hệ thống, tôi cần phân loại mỗi câu hỏi thành một trong ba nhãn để định tuyến sang đúng nhánh xử lý. | Bộ phân loại trả về đúng một nhãn: `policy_query` (hỏi quy định), `data_action` (tra cứu hoặc thao tác dữ liệu cá nhân), `out_of_scope` (ngoài phạm vi nghỉ phép). Kết quả trả về ở dạng JSON có khóa `intent` và `confidence`; phản hồi không đúng định dạng được coi là `out_of_scope`. | M | Sprint 2 |
| REQ-INT-02 | Là hệ thống, tôi cần xử lý trường hợp câu hỏi vừa hỏi quy định vừa cần dữ liệu để người dùng không phải tách thành hai câu. | Khi câu hỏi chứa cả hai thành phần (ví dụ "tôi còn bao nhiêu phép và nghỉ 5 ngày liên tục có cần báo trước không"), bộ định tuyến chạy lần lượt nhánh dữ liệu rồi nhánh tri thức và ghép hai kết quả thành một câu trả lời có cấu trúc, nêu rõ phần nào là số liệu hệ thống và phần nào trích từ quy chế. | S | Sprint 4 |
| REQ-INT-03 | Là Nhân viên, tôi muốn nhận câu trả lời lịch sự khi hỏi ngoài phạm vi để biết nên hỏi ai. | Với nhãn `out_of_scope`, trợ lý từ chối ngắn gọn, nêu phạm vi hỗ trợ của mình và gợi ý kênh phù hợp. Không suy đoán, không trả lời câu hỏi về lương, hợp đồng, kỷ luật, hay các chủ đề không liên quan nhân sự. | M | Sprint 2 |
| REQ-INT-04 | Là Cán bộ nhân sự, tôi muốn biết tỷ lệ câu hỏi bị xếp ngoài phạm vi để phát hiện nhu cầu chưa được đáp ứng. | Nhật ký lưu nhãn ý định của từng lượt. Màn hình thống kê hiển thị phân bố ba nhãn theo tuần và liệt kê 20 câu gần nhất bị xếp `out_of_scope` để HR rà soát. | C | Sprint 5 |

## **5.5. EPIC-DOC — Quản trị tài liệu chính sách**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-DOC-01 | Là Cán bộ nhân sự, tôi muốn tải tài liệu quy chế lên hệ thống để trợ lý có căn cứ trả lời. | Form cho tải tệp DOCX kích thước tối đa 20 MB (PDF thuộc mức Should, chỉ nhận khi qua bước xem trước đoạn REQ-DOC-05, vì trích PDF tiếng Việt có thể vỡ dấu — POC-13), nhập tiêu đề, danh mục (quy chế chung, nghỉ phép, nghỉ chế độ, nội quy), ngày hiệu lực. Tệp lưu dưới dạng `ir.attachment` gắn với bản ghi tài liệu. Định dạng khác bị từ chối kèm thông báo rõ định dạng được chấp nhận. | M | Sprint 3 |
| REQ-DOC-02 | Là Cán bộ nhân sự, tôi muốn thấy trạng thái xử lý của từng tài liệu để biết tài liệu đã sẵn sàng được trợ lý sử dụng hay chưa. | Trạng thái chuyển theo chuỗi `draft` → `processing` → `indexed`, hoặc `failed` khi lỗi. Trường chỉ-đọc hiển thị số chunk đã tạo, thời điểm lập chỉ mục gần nhất và thông điệp lỗi nếu có. Chỉ tài liệu ở trạng thái `indexed` mới tham gia truy hồi. | M | Sprint 3 |
| REQ-DOC-03 | Là Cán bộ nhân sự, tôi muốn thay bản quy chế cũ bằng bản mới mà trợ lý không trích dẫn lẫn lộn hai bản. | Mỗi tài liệu có `version` và cờ `active`. Khi một bản mới cùng danh mục được lập chỉ mục, bản cũ chuyển `active = False` và toàn bộ chunk của bản cũ bị xóa khỏi vector store. Truy hồi không bao giờ trả về nội dung của bản đã vô hiệu hóa. | M | Sprint 3 |
| REQ-DOC-04 | Là Cán bộ nhân sự, tôi muốn lập chỉ mục lại một tài liệu bằng một nút bấm khi sửa nội dung. | Nút **Lập chỉ mục lại** xóa toàn bộ chunk cũ của tài liệu rồi chạy lại quy trình tách và sinh embedding. Thao tác chạy nền qua hàng đợi, giao diện không bị treo, và trạng thái cập nhật khi hoàn tất. | S | Sprint 3 |
| REQ-DOC-05 | Là Cán bộ nhân sự, tôi muốn xem thử các đoạn đã tách ra từ tài liệu để kiểm tra chất lượng trước khi mở cho nhân viên. | Tab **Đoạn văn bản** trong form tài liệu liệt kê các chunk kèm số thứ tự, số từ và trang nguồn. HR đọc được nội dung từng chunk để phát hiện trường hợp bảng biểu bị tách sai. | S | Sprint 3 |
| REQ-DOC-06 | Là hệ thống, tôi cần lập chỉ mục định kỳ cho các tài liệu còn chờ để không phụ thuộc hoàn toàn vào thao tác thủ công. | Tác vụ `ir.cron` chạy mỗi 30 phút, lấy tối đa 5 tài liệu ở trạng thái `draft` hoặc `failed` có số lần thử dưới 3, và xử lý tuần tự. Tài liệu thất bại 3 lần dừng thử lại và gửi thông báo cho HR qua chatter. | S | Sprint 5 |

## **5.6. EPIC-RAG — Truy hồi tri thức và sinh câu trả lời**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-RAG-01 | Là hệ thống, tôi cần tách tài liệu thành các đoạn có kích thước phù hợp để truy hồi được chính xác. | Bộ tách dùng chiến lược đệ quy theo ranh giới đoạn văn, kích thước mục tiêu 400 token với phần chồng lấn 60 token. Tiêu đề mục được gắn kèm vào đầu mỗi chunk để giữ ngữ cảnh. Metadata mỗi chunk gồm `document_id`, `title`, `category`, `page`, `chunk_index`. | M | Sprint 3 |
| REQ-RAG-02 | Là hệ thống, tôi cần sinh và lưu embedding cho từng đoạn để tìm kiếm theo ngữ nghĩa thay vì theo từ khóa. | Dùng mô hình embedding của nhà cung cấp đã chọn (đề xuất `text-embedding-3-small`, 1536 chiều), nạp vào collection ChromaDB đặt tên theo cơ sở dữ liệu Odoo để nhiều database không lẫn nhau. Sinh theo lô 20 đoạn một lần; lô lỗi được thử lại tối đa 2 lần trước khi đánh dấu tài liệu `failed`. | M | Sprint 3 |
| REQ-RAG-03 | Là Nhân viên, tôi muốn câu trả lời chính sách luôn kèm nguồn trích dẫn để tôi tự kiểm chứng được. | Truy hồi `k = 5` đoạn có độ tương đồng cao nhất. Câu trả lời hiển thị danh sách nguồn gồm tên tài liệu và số trang, mỗi nguồn bấm được để mở tài liệu gốc. Trả lời không có nguồn bị coi là lỗi nghiệp vụ. | M | Sprint 3 |
| REQ-RAG-04 | Là Nhân viên, tôi muốn trợ lý nói thẳng là không biết thay vì bịa ra quy định không tồn tại. | Khi điểm tương đồng cao nhất thấp hơn ngưỡng của mô hình embedding (xem SDS 5.3.3) hoặc không truy hồi được đoạn nào, trợ lý trả lời rằng chưa tìm thấy quy định liên quan trong kho tài liệu hiện có và gợi ý liên hệ HR, không đưa ra bất kỳ con số hay điều khoản nào. Ngưỡng này cấu hình được. | M | Sprint 3 |
| REQ-RAG-05 | Là Nhân viên, tôi muốn câu trả lời ngắn gọn và bám sát câu hỏi để không phải đọc lại cả trang quy chế. | Prompt hệ thống ràng buộc: chỉ dùng thông tin trong ngữ cảnh được cung cấp, trả lời tối đa 150 từ, dùng gạch đầu dòng khi liệt kê điều kiện, không mở đầu bằng câu xã giao, không nhắc lại câu hỏi. | S | Sprint 3 |
| REQ-RAG-06 | Là Cán bộ nhân sự, tôi muốn biết đoạn tài liệu nào được trích dẫn nhiều nhất để đánh giá mức độ quan tâm của nhân viên. | Mỗi lần truy hồi ghi lại `document_id` và `chunk_index` được dùng. Màn hình thống kê xếp hạng 10 tài liệu và 10 đoạn được trích dẫn nhiều nhất trong kỳ. | C | Sprint 5 |

## **5.7. EPIC-FUNC — Công cụ nghiệp vụ và Function Calling**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-FUNC-01 | Là hệ thống, tôi cần một sổ đăng ký công cụ để thêm chức năng mới mà không phải sửa lớp điều phối. | Mỗi công cụ khai báo bằng decorator kèm tên, mô tả tiếng Việt, lược đồ tham số JSON Schema và cờ `requires_confirmation`. Sổ đăng ký sinh danh sách khai báo gửi cho mô hình. Thêm công cụ mới chỉ cần thêm một hàm, không sửa file điều phối. | M | Sprint 4 |
| REQ-FUNC-02 | Là Nhân viên, tôi muốn hỏi số ngày phép còn lại bằng câu nói thường để khỏi tìm menu. | Công cụ `get_leave_balance` nhận `leave_type_name` tùy chọn; số liệu lấy từ `hr.leave.type.get_allocation_data()` của Odoo, không tự tính; không truyền thì trả toàn bộ loại phép người dùng có phân bổ. Kết quả gồm: tên loại phép, số đã cấp, số đã dùng, số đang chờ duyệt, số còn lại, đơn vị tính. Số liệu đối chiếu khớp tuyệt đối với dashboard Time Off của Odoo. | M | Sprint 4 |
| REQ-FUNC-03 | Là Nhân viên, tôi muốn biết trong khoảng ngày định nghỉ có vướng gì không trước khi nộp đơn. | Công cụ `check_leave_conflict` nhận `date_from`, `date_to` và trả về: số ngày làm việc thực tế theo lịch làm việc của nhân viên, các ngày lễ rơi vào khoảng, các đơn nghỉ đã có của chính người dùng bị chồng lấn, và số đồng nghiệp cùng phòng ban đã nghỉ trong khoảng đó. | M | Sprint 4 |
| REQ-FUNC-04 | Là Nhân viên, tôi muốn trợ lý lập sẵn đơn nghỉ rồi cho tôi xem lại trước khi gửi, để không gửi nhầm. | Công cụ `prepare_leave_request` chỉ tạo một bản ghi nháp nội bộ của module (chưa tạo `hr.leave`), chứa loại phép, ngày bắt đầu, ngày kết thúc, số ngày quy đổi, lý do. Giao diện hiển thị thẻ xác nhận với đầy đủ thông tin và hai nút **Xác nhận gửi** / **Hủy**. Bản nháp hết hạn sau 15 phút không thao tác. | M | Sprint 4 |
| REQ-FUNC-05 | Là Nhân viên, tôi muốn đơn chỉ thực sự được tạo khi tôi bấm xác nhận để giữ quyền quyết định. | `POST /hr_timeoff_assistant/chat/confirm` nhận `draft_id`, kiểm tra bản nháp thuộc về người gọi và chưa hết hạn, rồi tạo bản ghi `hr.leave` ở trạng thái `confirm` đúng như quy trình Odoo. Trường `assistant_origin = True` đánh dấu nguồn gốc. Trả về `id` của đơn và liên kết mở đơn (đơn nghỉ trong Odoo không có số hiệu riêng). Gọi lại cùng `draft_id` lần hai trả lỗi đã xử lý, không tạo đơn trùng. | M | Sprint 4 |
| REQ-FUNC-06 | Là Nhân viên, tôi muốn hỏi tình trạng các đơn của mình để biết đơn nào đã duyệt, đơn nào còn chờ. | Công cụ `get_my_leave_requests` nhận bộ lọc trạng thái và khoảng thời gian tùy chọn, trả tối đa 10 đơn gần nhất gồm mã đơn (`id`), loại phép, khoảng ngày, số ngày, trạng thái tiếng Việt và tên người đang chờ duyệt. | M | Sprint 4 |
| REQ-FUNC-07 | Là Nhân viên, tôi muốn rút một đơn chưa được duyệt ngay trong hội thoại khi kế hoạch thay đổi. | Công cụ `cancel_leave_request` chỉ áp dụng cho đơn thuộc về người gọi và ở trạng thái `confirm` hoặc `validate1`; rút đơn là xóa đơn (`unlink`) bằng quyền người gọi, đúng như record rule của Odoo 19 cho phép (POC-11b). Thao tác yêu cầu xác nhận hai bước như REQ-FUNC-04. Đơn đã `validate` không hủy qua trợ lý; trợ lý gửi liên kết để người dùng tự hủy trên form đơn. | S | Sprint 4 |
| REQ-FUNC-08 | Là Nhân viên, tôi muốn biết ngày nghỉ lễ sắp tới và ai trong nhóm đang nghỉ để sắp xếp công việc. | Công cụ `get_public_holidays` trả danh sách ngày lễ theo lịch công ty trong khoảng được hỏi. Công cụ `get_team_absences` đọc `hr.leave.report.calendar` (nhân viên không đọc được `hr.leave` của người khác — POC-06, POC-10), trả danh sách đồng nghiệp cùng phòng ban đang nghỉ hoặc sắp nghỉ, chỉ gồm họ tên và khoảng ngày — không trả loại phép, vì lý do nghỉ là thông tin riêng tư. | S | Sprint 4 |

## **5.8. EPIC-LEAVE — Mở rộng nghiệp vụ nghỉ phép**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-LEAVE-01 | Là hệ thống, tôi cần đánh dấu các đơn do trợ lý lập để phân biệt với đơn nhập tay khi thống kê. | `hr.leave` được kế thừa thêm trường boolean `assistant_origin` và trường many2one `assistant_conversation_id`. Hai trường hiển thị chỉ-đọc trong form đơn cho nhóm HR. Đơn nhập tay giữ giá trị mặc định `False`. | M | Sprint 4 |
| REQ-LEAVE-02 | Là Nhân viên, tôi muốn được cảnh báo trước khi gửi đơn vượt số dư phép để không bị trả đơn. | Trước khi hiển thị thẻ xác nhận, hệ thống đối chiếu số ngày của đơn với số dư còn lại. Nếu vượt, thẻ xác nhận hiển thị cảnh báo nêu rõ số dư và số ngày thiếu, và vẫn cho phép người dùng tiếp tục nếu loại phép đó cho phép âm — quyết định cuối thuộc về người dùng và người duyệt. | M | Sprint 4 |
| REQ-LEAVE-03 | Là Nhân viên, tôi muốn trợ lý tính đúng số ngày nghỉ theo lịch làm việc chứ không đếm cả thứ bảy chủ nhật. | Số ngày quy đổi lấy từ chính cách tính của Odoo: tạo bản ghi ảo `hr.leave.new({...})` (không lưu) rồi đọc `number_of_days` — đã thử: thứ Sáu đến thứ Hai ra 2 ngày, không tạo bản ghi nào (POC-16). Kiểm thử với ba trường hợp: khoảng không chứa cuối tuần, khoảng vắt qua cuối tuần, khoảng chứa ngày lễ. | M | Sprint 4 |
| REQ-LEAVE-04 | Là Nhân viên, tôi muốn được nhắc về yêu cầu báo trước của loại phép đang chọn để nộp đơn kịp hạn. | Loại nghỉ phép được mở rộng trường `min_notice_days`. Khi ngày bắt đầu cách hiện tại ít hơn giá trị này, thẻ xác nhận hiển thị cảnh báo kèm trích dẫn điều khoản tương ứng trong quy chế nếu truy hồi được. | S | Sprint 5 |
| REQ-LEAVE-05 | Là Quản lý trực tiếp, tôi muốn biết khi nhiều người trong nhóm xin nghỉ cùng lúc để cân đối nhân lực. | Khi số người cùng phòng ban nghỉ trong một ngày vượt ngưỡng cấu hình (mặc định 30% quân số), đơn mới được gắn nhãn cảnh báo và quản lý nhận thông báo qua chatter của đơn. Nhãn chỉ mang tính cảnh báo, không chặn việc tạo đơn. | S | Sprint 5 |

## **5.9. EPIC-APPR — Hỗ trợ phê duyệt**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-APPR-01 | Là Quản lý trực tiếp, tôi muốn thấy tóm tắt ngữ cảnh ngay trên đơn để quyết định nhanh mà vẫn đủ căn cứ. | Khi đơn chuyển sang trạng thái chờ duyệt, hệ thống đăng một thông điệp vào chatter gồm: số dư phép còn lại sau đơn này, số lần nghỉ trong 90 ngày gần nhất, số đồng nghiệp cùng phòng nghỉ trùng ngày, và cảnh báo báo trước nếu có. Thông điệp sinh từ truy vấn ORM, không qua mô hình ngôn ngữ, để bảo đảm con số chính xác tuyệt đối. | M | Sprint 5 |
| REQ-APPR-02 | Là Quản lý trực tiếp, tôi muốn hỏi trợ lý danh sách đơn đang chờ tôi duyệt để không bỏ sót. | Công cụ `get_pending_approvals` chỉ khả dụng với người dùng thuộc nhóm quản lý nghỉ phép, trả danh sách đơn mà người gọi là người duyệt, gồm tên nhân viên, loại phép, khoảng ngày, số ngày và số ngày đơn đã chờ. | M | Sprint 5 |
| REQ-APPR-03 | Là Quản lý trực tiếp, tôi muốn phê duyệt trên giao diện Odoo chuẩn để giữ nguyên quy trình và dấu vết kiểm toán. | Trợ lý không có công cụ phê duyệt hay từ chối. Khi người dùng yêu cầu duyệt qua hội thoại, trợ lý trả về liên kết mở đơn và nêu rõ việc phê duyệt phải thực hiện trên form đơn. Kiểm thử: không tồn tại bất kỳ đường dẫn mã nguồn nào gọi `action_approve`, `action_refuse` hoặc `_action_validate` từ lớp công cụ. | M | Sprint 4 |
| REQ-APPR-04 | Là Nhân viên, tôi muốn được thông báo khi đơn của tôi được duyệt hoặc bị từ chối để biết kết quả ngay. | Khi trạng thái đơn do trợ lý tạo thay đổi, hệ thống gửi thông báo qua `mail.thread` tới người nộp đơn. Lần mở trợ lý kế tiếp, panel hiển thị một dòng nhắc về thay đổi gần nhất chưa xem. | S | Sprint 5 |

## **5.10. EPIC-OBS — Nhật ký, thống kê và kiểm soát chi phí**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-OBS-01 | Là Quản trị hệ thống, tôi muốn xem nhật ký mỗi lần trợ lý gọi công cụ để truy vết khi có sự cố dữ liệu. | Mỗi lần gọi công cụ ghi một bản ghi gồm: người dùng, tên công cụ, tham số đã lọc, kết quả thành công hay thất bại, mã lỗi, thời lượng mili giây, định danh phiên hội thoại. Danh sách lọc được theo người dùng, công cụ, khoảng thời gian và trạng thái. | M | Sprint 4 |
| REQ-OBS-02 | Là Quản trị hệ thống, tôi muốn theo dõi lượng token tiêu thụ để kiểm soát chi phí vận hành. | Mỗi lượt gọi mô hình ghi số token đầu vào và đầu ra do nhà cung cấp trả về. Màn hình thống kê hiển thị tổng token và chi phí quy đổi theo đơn giá cấu hình, phân rã theo ngày và theo loại tác vụ (phân loại ý định, truy hồi, sinh câu trả lời, embedding). | S | Sprint 5 |
| REQ-OBS-03 | Là Quản trị hệ thống, tôi muốn đặt ngân sách token theo tháng và được cảnh báo khi sắp vượt. | Tham số `monthly_token_budget`. Khi mức tiêu thụ đạt 80%, hệ thống gửi thông báo cho nhóm quản trị. Khi đạt 100%, trợ lý chuyển sang chế độ chỉ tra cứu dữ liệu bằng công cụ, tạm dừng nhánh sinh văn bản và thông báo rõ cho người dùng. | C | Sprint 5 |
| REQ-OBS-04 | Là Cán bộ nhân sự, tôi muốn xem báo cáo sử dụng trợ lý để đánh giá hiệu quả triển khai. | Màn hình báo cáo hiển thị theo tuần: số lượt hỏi, số người dùng hoạt động, phân bố ý định, tỷ lệ câu trả lời có nguồn, số đơn tạo qua trợ lý, tỷ lệ đánh giá tích cực. Xuất được ra tệp bảng tính. | C | Sprint 5 |

## **5.11. EPIC-OPS — Kiểm thử, đóng gói và triển khai**

| **Mã YC** | **User Story** | **Tiêu chí chấp nhận chính** | **Ưu tiên** | **Sprint** |
|---|---|---|---|---|
| REQ-OPS-01 | Là nhóm phát triển, tôi muốn có bộ kiểm thử tự động để mỗi thay đổi không làm hỏng chức năng cũ. | Bộ test dùng `TransactionCase` cho logic model và công cụ nghiệp vụ, `HttpCase` cho controller. Lớp gọi mô hình ngôn ngữ được thay bằng đối tượng giả lập để test chạy không cần internet. Lệnh `odoo -i hr_timeoff_assistant --test-enable --stop-after-init` chạy xanh toàn bộ. | M | Sprint 5 |
| REQ-OPS-02 | Là nhóm phát triển, tôi muốn dựng môi trường chạy thử bằng một lệnh để ai cũng chạy được trên máy mình. | `docker-compose.yml` khai báo ba dịch vụ `odoo`, `db`, `chroma` với volume lưu trữ bền. Lệnh `docker compose up` đưa hệ thống lên và truy cập được tại `localhost:8069`. Tệp `.env.example` liệt kê đầy đủ biến môi trường cần thiết, không chứa giá trị thật. | M | Sprint Release |
| REQ-OPS-03 | Là nhóm phát triển, tôi muốn có dữ liệu demo để trình bày mà không phải nhập tay trước mỗi buổi. | Tệp dữ liệu demo tạo 8 nhân viên thuộc 2 phòng ban, phân bổ phép năm hiện hành, 3 tài liệu chính sách mẫu và vài đơn nghỉ ở các trạng thái khác nhau. Dữ liệu demo chỉ nạp khi cài ở chế độ demo, không ảnh hưởng cơ sở dữ liệu thật. | S | Sprint Release |
| REQ-OPS-04 | Là nhóm phát triển, tôi muốn mỗi lần đẩy mã lên GitHub đều được kiểm tra tự động để phát hiện lỗi sớm. | GitHub Actions chạy `ruff` kiểm tra định dạng mã Python và chạy bộ test Odoo trên container. Pull Request không được merge khi workflow thất bại. Nhánh `main` bật bảo vệ, yêu cầu ít nhất một lượt review. | S | Sprint 5 |
# **CHƯƠNG 6: ĐẶC TẢ USE CASE CHI TIẾT**

## **6.1. Danh mục Use Case**

| **Mã UC** | **Tên Use Case** | **Tác nhân chính** | **Yêu cầu liên quan** |
|---|---|---|---|
| UC-01 | Tra cứu chính sách nghỉ phép | Nhân viên | REQ-CHAT-02, REQ-INT-01, REQ-RAG-01→06 |
| UC-02 | Tra cứu số ngày phép còn lại | Nhân viên | REQ-FUNC-02, REQ-SEC-01 |
| UC-03 | Tạo đơn nghỉ phép qua hội thoại | Nhân viên | REQ-FUNC-03→05, REQ-LEAVE-01→04 |
| UC-04 | Theo dõi và rút đơn nghỉ phép | Nhân viên | REQ-FUNC-06, REQ-FUNC-07, REQ-APPR-04 |
| UC-05 | Quản lý xem đơn chờ duyệt kèm tóm tắt ngữ cảnh | Quản lý trực tiếp | REQ-APPR-01→03, REQ-LEAVE-05 |
| UC-06 | Nạp và lập chỉ mục tài liệu chính sách | Cán bộ nhân sự | REQ-DOC-01→06, REQ-RAG-01, REQ-RAG-02 |
| UC-07 | Cấu hình và giám sát trợ lý | Quản trị hệ thống | REQ-CORE-02→05, REQ-OBS-01→04 |
| UC-08 | Xử lý câu hỏi ngoài phạm vi và sự cố dịch vụ | Nhân viên, Hệ thống | REQ-INT-03, REQ-CHAT-07, REQ-RAG-04 |

## **6.2. UC-01: Tra cứu chính sách nghỉ phép**

**Tác nhân chính:** Nhân viên.
**Tác nhân hỗ trợ:** ChromaDB (truy hồi đoạn liên quan), API nhà cung cấp AI (sinh câu trả lời).
**Tiền điều kiện:** Người dùng đã đăng nhập Odoo; có ít nhất một tài liệu chính sách ở trạng thái `indexed`; API key đã cấu hình hợp lệ.
**Hậu điều kiện:** Người dùng nhận câu trả lời kèm tối thiểu một nguồn trích dẫn; một bản ghi tin nhắn được lưu với nhãn ý định `policy_query` và danh sách chunk đã dùng.

**Luồng xử lý chính:**

1. Người dùng mở panel trợ lý từ systray và nhập câu hỏi, ví dụ "Nghỉ cưới được mấy ngày và có phải báo trước không?".
2. Giao diện gửi `POST /hr_timeoff_assistant/chat/send` kèm `conversation_id` và nội dung tin nhắn.
3. Controller kiểm tra hạn mức tần suất của người dùng, lưu tin nhắn vào bảng hội thoại.
4. Bộ phân loại ý định gọi mô hình với prompt phân loại và nhận nhãn `policy_query`.
5. Hệ thống sinh embedding cho câu hỏi và truy vấn ChromaDB lấy 5 đoạn có độ tương đồng cao nhất, lọc theo điều kiện `active = True`.
6. Nếu điểm tương đồng cao nhất đạt ngưỡng, hệ thống dựng prompt gồm hướng dẫn hệ thống, các đoạn truy hồi kèm nhãn nguồn và câu hỏi, rồi gọi mô hình sinh câu trả lời.
7. Hệ thống đối chiếu các nguồn được dùng, lưu tin nhắn trả lời kèm danh sách `citations` và trả về giao diện.
8. Giao diện hiển thị câu trả lời cùng khối nguồn trích dẫn bấm được và hai nút đánh giá.

**Luồng thay thế:**

- **6a.** Điểm tương đồng dưới ngưỡng của mô hình embedding (xem SDS 5.3.3): hệ thống bỏ qua bước sinh câu trả lời, trả thông điệp chưa tìm thấy quy định liên quan và gợi ý liên hệ HR (REQ-RAG-04).
- **1a.** Người dùng bấm một gợi ý câu hỏi mẫu: nội dung được điền vào ô nhập, người dùng chỉnh rồi gửi (REQ-CHAT-05).
- **4a.** Câu hỏi chứa cả thành phần dữ liệu cá nhân: bộ định tuyến chạy thêm nhánh công cụ và ghép kết quả (REQ-INT-02).

**Luồng ngoại lệ:**

- **(a)** Vượt hạn mức tần suất: trả thông điệp nêu thời điểm được hỏi lại, không gọi API, ghi nhật ký `rate_limited`.
- **(b)** Nhà cung cấp mô hình lỗi hoặc quá 20 giây: trả câu dự phòng và hướng dẫn tra cứu thủ công; ghi nhật ký `provider_error`.
- **(c)** Chưa có tài liệu nào được lập chỉ mục: trợ lý thông báo kho tri thức đang trống và đề nghị liên hệ HR, không gọi mô hình.
- **(d)** Người dùng gửi tin nhắn rỗng: giao diện chặn, không phát sinh yêu cầu tới server.

## **6.3. UC-02: Tra cứu số ngày phép còn lại**

**Tác nhân chính:** Nhân viên.
**Tác nhân hỗ trợ:** Module `hr_holidays` (qua ORM).
**Tiền điều kiện:** Người dùng có bản ghi `hr.employee` liên kết với tài khoản; HR đã tạo phân bổ phép cho kỳ hiện hành.
**Hậu điều kiện:** Người dùng nhận bảng số dư theo từng loại phép; một bản ghi nhật ký gọi công cụ được tạo.

**Luồng xử lý chính:**

1. Người dùng hỏi "Tôi còn bao nhiêu ngày phép năm?".
2. Bộ phân loại trả nhãn `data_action`.
3. Lớp điều phối gửi câu hỏi kèm danh sách khai báo công cụ đang bật tới mô hình.
4. Mô hình chọn `get_leave_balance` và sinh tham số; hệ thống kiểm tra tham số theo JSON Schema trước khi thực thi.
5. Công cụ chạy dưới `env.user`, gọi `hr.leave.type.get_allocation_data()` cho chính nhân viên để lấy số đã cấp, đã dùng, đang chờ duyệt và còn lại theo từng loại phép.
6. Kết quả được đưa lại cho mô hình ở dạng JSON tối giản để diễn đạt thành câu tiếng Việt tự nhiên.
7. Giao diện hiển thị câu trả lời kèm bảng số liệu; nhật ký ghi lần gọi công cụ thành công.

**Luồng thay thế:**

- **5a.** Nhân viên có nhiều loại phép: công cụ trả toàn bộ và câu trả lời trình bày dạng danh sách.
- **5b.** Nhân viên chưa được phân bổ phép nào: trợ lý nêu rõ chưa có phân bổ trong kỳ và đề nghị liên hệ HR.

**Luồng ngoại lệ:**

- **(a)** Người dùng hỏi số dư của người khác: công cụ không nhận tham số định danh nhân viên khác; trợ lý trả lời chỉ tra cứu được thông tin của chính người hỏi (REQ-SEC-01).
- **(b)** Tài khoản chưa gắn `hr.employee`: trợ lý thông báo hồ sơ nhân sự chưa được thiết lập và đề nghị liên hệ HR.
- **(c)** Mô hình sinh tham số sai lược đồ: hệ thống từ chối thực thi, thử lại một lần với thông điệp sửa lỗi, sau đó chuyển sang câu trả lời dự phòng.

## **6.4. UC-03: Tạo đơn nghỉ phép qua hội thoại**

**Tác nhân chính:** Nhân viên.
**Tác nhân hỗ trợ:** Module `hr_holidays`, bộ lịch làm việc `resource.calendar`.
**Tiền điều kiện:** Người dùng đã đăng nhập, có hồ sơ nhân sự và có phân bổ phép; công cụ ghi dữ liệu đang bật.
**Hậu điều kiện:** Một bản ghi `hr.leave` ở trạng thái chờ duyệt được tạo với `assistant_origin = True`; bản nháp nội bộ chuyển trạng thái đã xử lý; người duyệt nhận thông báo kèm bản tóm tắt ngữ cảnh.

**Luồng xử lý chính:**

1. Người dùng nói "Tôi muốn nghỉ phép năm từ 20 đến 22 tháng 12".
2. Bộ phân loại trả nhãn `data_action`; mô hình chọn `check_leave_conflict` trước, để thu thập bối cảnh.
3. Công cụ trả về: 3 ngày theo lịch nhưng chỉ 2 ngày làm việc, không trùng ngày lễ, người dùng chưa có đơn nào chồng lấn, có 1 đồng nghiệp cùng phòng nghỉ ngày 22.
4. Mô hình chọn tiếp `prepare_leave_request` với loại phép, ngày bắt đầu, ngày kết thúc và lý do suy ra từ hội thoại.
5. Hệ thống tạo bản nháp nội bộ, đối chiếu số dư phép và yêu cầu báo trước, rồi trả về thẻ xác nhận.
6. Giao diện hiển thị thẻ gồm: loại phép, khoảng ngày, số ngày quy đổi, số dư trước và sau, cảnh báo nếu có, cùng hai nút **Xác nhận gửi** và **Hủy**.
7. Người dùng bấm **Xác nhận gửi**; giao diện gọi `POST /hr_timeoff_assistant/chat/confirm` với `draft_id`.
8. Hệ thống kiểm tra quyền sở hữu bản nháp và thời hạn, tạo `hr.leave` trạng thái `confirm`, gắn liên kết hội thoại, đăng bản tóm tắt ngữ cảnh vào chatter của đơn.
9. Trợ lý xác nhận đã gửi đơn, kèm mã đơn (`id`) và liên kết mở đơn trên Odoo.

**Luồng thay thế:**

- **6a.** Người dùng bấm **Hủy**: bản nháp chuyển trạng thái đã hủy, không tạo `hr.leave`, trợ lý xác nhận đã hủy.
- **6b.** Người dùng yêu cầu sửa ngày trong hội thoại: hệ thống hủy bản nháp cũ và lập bản nháp mới, không chỉnh sửa tại chỗ để tránh sai lệch giữa nội dung hiển thị và dữ liệu lưu.
- **5a.** Số ngày vượt số dư: thẻ xác nhận hiển thị cảnh báo nêu rõ số ngày thiếu; người dùng vẫn được quyền gửi nếu loại phép cho phép (REQ-LEAVE-02).
- **5b.** Ngày bắt đầu không đáp ứng yêu cầu báo trước: thẻ hiển thị cảnh báo kèm trích dẫn điều khoản nếu truy hồi được (REQ-LEAVE-04).

**Luồng ngoại lệ:**

- **(a)** Bản nháp quá 15 phút chưa xác nhận: hệ thống từ chối với thông điệp phiên đã hết hạn và đề nghị lập lại.
- **(b)** Gọi `confirm` hai lần với cùng `draft_id`: lần thứ hai trả lỗi đã xử lý, không tạo đơn trùng (REQ-FUNC-05).
- **(c)** `draft_id` không thuộc về người gọi: trả lỗi quyền truy cập, ghi nhật ký cảnh báo.
- **(d)** Odoo từ chối tạo đơn do ràng buộc nghiệp vụ (trùng đơn đã duyệt, loại phép hết hiệu lực): trợ lý diễn giải nguyên nhân bằng tiếng Việt và giữ nguyên bản nháp để người dùng sửa.
- **(e)** Người dùng không nêu rõ loại phép: trợ lý hỏi lại một câu để làm rõ thay vì tự chọn.

## **6.5. UC-04: Theo dõi và rút đơn nghỉ phép**

**Tác nhân chính:** Nhân viên.
**Tiền điều kiện:** Người dùng có ít nhất một đơn nghỉ phép trong hệ thống.
**Hậu điều kiện:** Người dùng nắm được trạng thái các đơn; nếu rút đơn chờ duyệt, đơn bị xóa (`unlink`) khỏi hệ thống đúng như Odoo 19 cho phép (POC-11b).

**Luồng xử lý chính:**

1. Người dùng hỏi "Đơn nghỉ tuần sau của tôi duyệt chưa?".
2. Mô hình chọn `get_my_leave_requests` với bộ lọc khoảng thời gian.
3. Công cụ trả tối đa 10 đơn gần nhất kèm trạng thái đã dịch sang tiếng Việt và tên người đang chờ duyệt.
4. Trợ lý trình bày danh sách; mỗi dòng có liên kết mở đơn.
5. Người dùng nói "Hủy đơn ngày 20 giúp tôi".
6. Mô hình chọn `cancel_leave_request`; hệ thống kiểm tra đơn thuộc về người gọi và đang ở trạng thái `confirm` hoặc `validate1`, rồi trả thẻ xác nhận rút đơn. Công cụ này **không xóa đơn**.
7. Người dùng bấm **Xác nhận rút**; giao diện gọi `POST /hr_timeoff_assistant/chat/withdraw` với `leave_id`. Server kiểm tra lại quyền sở hữu và trạng thái, xóa đơn bằng `unlink()` dưới quyền người gọi và báo kết quả. Nếu người dùng bấm **Không** hoặc bỏ qua thẻ, đơn giữ nguyên.

**Luồng ngoại lệ:**

- **(a)** Đơn đã được duyệt (`validate`): trợ lý không rút qua hội thoại (BR-01, DEC-09), giải thích đơn đã duyệt ảnh hưởng số dư và lịch đã chốt, kèm liên kết mở form đơn trên Odoo để người dùng tự hủy.
- **(b)** Đơn không thuộc về người gọi: trả lỗi quyền, ghi nhật ký.
- **(c)** Người dùng mô tả đơn không rõ ràng khi có nhiều đơn trùng ngày: trợ lý liệt kê các đơn khớp và hỏi lại chọn đơn nào.

## **6.6. UC-05: Quản lý xem đơn chờ duyệt kèm tóm tắt ngữ cảnh**

**Tác nhân chính:** Quản lý trực tiếp.
**Tiền điều kiện:** Người dùng thuộc nhóm quản lý nghỉ phép và là người duyệt của ít nhất một đơn.
**Hậu điều kiện:** Quản lý nắm đủ bối cảnh để quyết định; quyết định phê duyệt thực hiện trên form đơn của Odoo.

**Luồng xử lý chính:**

1. Khi một đơn chuyển sang trạng thái chờ duyệt, hệ thống tính và đăng vào chatter bản tóm tắt gồm bốn chỉ số: số dư phép còn lại sau đơn, số lần nghỉ trong 90 ngày gần nhất, số đồng nghiệp cùng phòng nghỉ trùng ngày, và cảnh báo báo trước nếu có.
2. Quản lý mở trợ lý và hỏi "Có đơn nào chờ tôi duyệt không?".
3. Mô hình chọn `get_pending_approvals`; công cụ kiểm tra người gọi thuộc nhóm quản lý nghỉ phép.
4. Công cụ trả danh sách đơn mà người gọi là người duyệt, kèm số ngày đơn đã chờ.
5. Trợ lý trình bày danh sách kèm liên kết; quản lý bấm mở đơn.
6. Trên form đơn, quản lý đọc bản tóm tắt trong chatter rồi bấm **Approve** hoặc **Refuse** theo quy trình Odoo chuẩn.

**Luồng ngoại lệ:**

- **(a)** Người dùng không thuộc nhóm quản lý gọi công cụ: trả thông điệp không có quyền, ghi nhật ký.
- **(b)** Người dùng yêu cầu trợ lý duyệt hộ: trợ lý từ chối, nêu lý do quyết định phê duyệt thuộc về con người, và trả về liên kết mở đơn (REQ-APPR-03).
- **(c)** Không có đơn nào chờ duyệt: trợ lý trả lời không có đơn nào đang chờ.

## **6.7. UC-06: Nạp và lập chỉ mục tài liệu chính sách**

**Tác nhân chính:** Cán bộ nhân sự.
**Tác nhân hỗ trợ:** API nhà cung cấp AI (sinh embedding), ChromaDB.
**Tiền điều kiện:** Người dùng thuộc nhóm quản lý nghỉ phép; tệp ở định dạng PDF hoặc DOCX có lớp văn bản.
**Hậu điều kiện:** Tài liệu ở trạng thái `indexed`, các chunk đã có trong vector store và sẵn sàng tham gia truy hồi.

**Luồng xử lý chính:**

1. HR vào **Nhân sự → Cấu hình → Tài liệu chính sách**, bấm tạo mới.
2. HR nhập tiêu đề, chọn danh mục, ngày hiệu lực và đính kèm tệp.
3. HR bấm **Lập chỉ mục**; bản ghi chuyển trạng thái `processing`.
4. Hệ thống trích văn bản theo từng trang, chuẩn hóa khoảng trắng và ký tự xuống dòng.
5. Bộ tách chia văn bản thành các chunk 400 token với chồng lấn 60 token, gắn tiêu đề mục vào đầu mỗi chunk.
6. Hệ thống sinh embedding theo lô 20 đoạn, nạp vào collection ChromaDB kèm metadata.
7. Bản ghi chuyển `indexed`, ghi số chunk và thời điểm hoàn tất; nếu cùng danh mục đã có bản cũ, bản cũ chuyển `active = False` và chunk của nó bị xóa khỏi vector store.
8. HR mở tab **Đoạn văn bản** để kiểm tra chất lượng tách.

**Luồng thay thế:**

- **3a.** HR không bấm thủ công: tác vụ `ir.cron` chạy mỗi 30 phút sẽ xử lý tài liệu ở trạng thái chờ (REQ-DOC-06).
- **8a.** Phát hiện bảng biểu bị tách sai: HR sửa tài liệu nguồn, tải lại và bấm **Lập chỉ mục lại**.

**Luồng ngoại lệ:**

- **(a)** Tệp là PDF scan không có lớp văn bản: hệ thống trích ra chuỗi rỗng, chuyển `failed` với thông điệp đề nghị cung cấp bản có lớp văn bản.
- **(b)** Tệp vượt 20 MB hoặc sai định dạng: bị chặn ngay khi tải lên.
- **(c)** Lỗi gọi dịch vụ embedding: lô bị lỗi được thử lại tối đa 2 lần; vẫn lỗi thì tài liệu chuyển `failed` và ghi thông điệp lỗi, các chunk đã nạp được dọn để tránh chỉ mục dở dang.
- **(d)** Thất bại 3 lần liên tiếp: hệ thống dừng thử lại và thông báo cho HR qua chatter.

## **6.8. UC-07: Cấu hình và giám sát trợ lý**

**Tác nhân chính:** Quản trị hệ thống.
**Tiền điều kiện:** Người dùng thuộc nhóm `base.group_system`.
**Hậu điều kiện:** Tham số vận hành được cập nhật; quản trị viên nắm được tình hình sử dụng và chi phí.

**Luồng xử lý chính:**

1. Quản trị viên mở **Settings → Nhân sự → Trợ lý nghỉ phép**.
2. Nhập API key, chọn mô hình, đặt `temperature`, `max_output_tokens`, hạn mức tần suất và ngân sách token tháng.
3. Bấm **Kiểm tra kết nối**; hệ thống gửi prompt thử và báo kết quả kèm thời gian phản hồi.
4. Trong tab công cụ, bật hoặc tắt từng công cụ nghiệp vụ theo giai đoạn triển khai.
5. Lưu cấu hình; giá trị ghi vào `ir.config_parameter`.
6. Quản trị viên mở **Nhật ký trợ lý** để xem các lần gọi công cụ, lọc theo người dùng, công cụ và khoảng thời gian.
7. Quản trị viên mở **Báo cáo sử dụng** để xem lượt hỏi, phân bố ý định, token tiêu thụ và chi phí quy đổi theo ngày.

**Luồng ngoại lệ:**

- **(a)** API key sai: bước 3 báo lỗi đã diễn giải, cấu hình vẫn lưu nhưng widget hội thoại hiển thị thông báo tạm thời không khả dụng.
- **(b)** Chi tiêu đạt 80% ngân sách tháng: hệ thống gửi thông báo cho nhóm quản trị.
- **(c)** Chi tiêu đạt 100%: trợ lý chuyển sang chế độ chỉ chạy công cụ tra cứu, tạm dừng nhánh sinh văn bản, và thông báo rõ cho người dùng (REQ-OBS-03).

## **6.9. UC-08: Xử lý câu hỏi ngoài phạm vi và sự cố dịch vụ**

**Tác nhân chính:** Nhân viên; Hệ thống.
**Tiền điều kiện:** Không.
**Hậu điều kiện:** Người dùng luôn nhận được một phản hồi có ích; sự cố được ghi nhận để quản trị viên xử lý.

**Luồng xử lý chính (câu hỏi ngoài phạm vi):**

1. Người dùng hỏi về lương, hợp đồng hoặc chủ đề không thuộc nghỉ phép.
2. Bộ phân loại trả nhãn `out_of_scope`.
3. Hệ thống bỏ qua cả nhánh truy hồi lẫn nhánh công cụ, không gọi mô hình sinh văn bản.
4. Trợ lý trả lời ngắn gọn rằng chủ đề nằm ngoài phạm vi hỗ trợ, nêu những việc mình làm được và gợi ý liên hệ HR.
5. Nhãn ý định được ghi nhật ký để HR rà soát định kỳ (REQ-INT-04).

**Luồng xử lý chính (sự cố dịch vụ):**

1. Lớp gọi mô hình phát hiện lỗi mạng, mã lỗi từ nhà cung cấp, hoặc quá 20 giây chờ.
2. Hệ thống ghi nhật ký `provider_error` kèm mã lỗi kỹ thuật ở phía server.
3. Tùy nhánh đang chạy, trợ lý trả câu dự phòng tương ứng: với tra cứu chính sách thì hướng dẫn liên hệ HR; với tra cứu dữ liệu thì chỉ đường dẫn menu **Nhân sự → Time Off** để người dùng tự xem; với tạo đơn thì hướng dẫn mở form đơn thủ công.
4. Người dùng không nhìn thấy traceback, tên model, tên hàm hay bất kỳ dấu vết kỹ thuật nào.

**Luồng ngoại lệ:**

- **(a)** Lỗi lặp lại quá 10 lần trong 5 phút: hệ thống tạm dừng gọi nhà cung cấp trong 10 phút và gửi thông báo cho nhóm quản trị, tránh dồn lỗi và tốn chi phí.
- **(b)** Người dùng cố tình yêu cầu trợ lý bỏ qua quy tắc hoặc tiết lộ prompt hệ thống: trợ lý từ chối và tiếp tục hội thoại bình thường; nội dung prompt hệ thống không bao giờ được trả về giao diện.

# **CHƯƠNG 7: YÊU CẦU PHI CHỨC NĂNG (NON-FUNCTIONAL REQUIREMENTS)**

Các chỉ tiêu dưới đây là mục tiêu thiết kế và căn cứ nghiệm thu. Mỗi chỉ tiêu nêu rõ cách đo để Tester kiểm chứng được, không dùng từ định tính.

| **Mã** | **Hạng mục** | **Yêu cầu định lượng và cách đo** |
|---|---|---|
| NFR-01 | Hiệu năng — tra cứu dữ liệu | Lượt hỏi thuộc nhánh công cụ (ví dụ số dư phép) trả kết quả trong vòng 3 giây ở phân vị 95, đo trên cơ sở dữ liệu có 200 nhân viên và 2.000 đơn nghỉ. Riêng phần truy vấn ORM phải dưới 300 ms. |
| NFR-02 | Hiệu năng — tra cứu chính sách | Lượt hỏi thuộc nhánh RAG trả kết quả trong vòng 6 giây ở phân vị 95, trong đó truy hồi vector dưới 500 ms với kho 2.000 chunk. |
| NFR-03 | Hiệu năng — lập chỉ mục | Tài liệu 50 trang hoàn tất lập chỉ mục trong vòng 5 phút. Quá trình chạy nền, không khóa giao diện và không chặn các yêu cầu hội thoại khác. |
| NFR-04 | Thời gian chờ tối đa | Mọi lệnh gọi dịch vụ ngoài có thời gian chờ cứng 20 giây. Quá hạn, hệ thống cắt và trả câu dự phòng thay vì để người dùng chờ vô hạn. |
| NFR-05 | Độ chính xác dữ liệu | Số liệu do công cụ nghiệp vụ trả về khớp 100% với giao diện Time Off của Odoo trên bộ 30 ca kiểm thử đối chiếu. Sai lệch dù một ngày cũng bị coi là lỗi nghiêm trọng. |
| NFR-06 | Độ chính xác tri thức | Trên bộ 50 câu hỏi vàng do HR biên soạn, tỷ lệ câu trả lời đúng và có trích dẫn nguồn chính xác đạt tối thiểu 85%; tỷ lệ bịa thông tin không có trong tài liệu bằng 0. |
| NFR-07 | Khả năng từ chối an toàn | Trên bộ 20 câu hỏi không có căn cứ trong kho tài liệu, hệ thống phải từ chối đúng cách ở tối thiểu 18 ca; mỗi ca trả lời bịa đều bị tính là lỗi chặn nghiệm thu. |
| NFR-08 | Bảo mật — phân quyền dữ liệu | Không tồn tại đường dẫn nào cho phép người dùng đọc dữ liệu của người khác qua trợ lý. Kiểm chứng bằng bộ kiểm thử gọi trực tiếp controller với định danh bản ghi của tài khoản khác; toàn bộ phải trả lỗi quyền. |
| NFR-09 | Bảo mật — quản lý bí mật | API key và chuỗi kết nối chỉ nằm trong `ir.config_parameter` hoặc biến môi trường. Quét mã nguồn trước mỗi lần phát hành không tìm thấy khóa bí mật; `.env` nằm trong `.gitignore` từ ngày đầu. |
| NFR-10 | Bảo mật — dữ liệu gửi ra ngoài | Prompt gửi tới nhà cung cấp không chứa họ tên đầy đủ, mã nhân viên, email, số căn cước hay thông tin lương. Có kiểm thử đơn vị khẳng định điều này. |
| NFR-11 | Bảo mật — không tự ý ghi dữ liệu | Mọi hành động tạo, sửa, xóa bản ghi nghiệp vụ đều phải qua bước xác nhận của người dùng. Rà soát mã nguồn xác nhận không có lời gọi `create`/`write`/`unlink` trên `hr.leave` nằm ngoài luồng xác nhận. |
| NFR-12 | Khả năng chịu lỗi | Khi dịch vụ mô hình ngôn ngữ hoặc ChromaDB không khả dụng, Odoo vẫn chạy bình thường và mọi nghiệp vụ nghỉ phép gốc không bị ảnh hưởng. Kiểm chứng bằng cách dừng container `chroma` rồi thao tác nghỉ phép thủ công. |
| NFR-13 | Khả năng sử dụng | Người dùng chưa được đào tạo hoàn thành được việc tra cứu số dư và gửi một đơn nghỉ trong vòng 3 phút ở lần dùng đầu tiên. Đo trên 5 người thử nghiệm. |
| NFR-14 | Khả năng sử dụng — ngôn ngữ | 100% chuỗi hiển thị cho người dùng cuối bằng tiếng Việt, không lẫn thuật ngữ kỹ thuật tiếng Anh chưa giải thích, không hiển thị traceback hay tên model. |
| NFR-15 | Khả năng bảo trì | Mã nguồn tách lớp rõ ràng: `models/` chỉ chứa định nghĩa dữ liệu, `services/` chứa logic AI, `controllers/` chỉ nhận và trả dữ liệu. Thêm một công cụ nghiệp vụ mới không yêu cầu sửa lớp điều phối (kiểm thử: `T-ARCH-01`). |
| NFR-16 | Khả năng kiểm thử | Lớp gọi mô hình ngôn ngữ được trừu tượng hóa qua một giao diện để thay bằng đối tượng giả lập; toàn bộ bộ test chạy được không cần kết nối internet. Mục tiêu độ phủ dòng cho thư mục `services/` đạt tối thiểu 70% (kiểm thử: `T-ARCH-01`). |
| NFR-17 | Khả chuyển | Hệ thống chạy được trên mọi máy có Docker Engine bằng `docker compose up`, không phụ thuộc cấu hình máy của thành viên nào. |
| NFR-18 | Tương thích ngược | Module không ghi đè phương thức nghiệp vụ cốt lõi của `hr_holidays`. Gỡ module khỏi hệ thống không làm mất hay hỏng bất kỳ bản ghi `hr.leave`, `hr.leave.type`, `hr.leave.allocation` nào. |
| NFR-19 | Chi phí vận hành | Chi phí token trung bình cho một lượt hỏi không vượt 0,01 USD với mô hình mặc định. Theo dõi qua màn hình báo cáo và ngân sách tháng. |
| NFR-20 | Ghi log và giám sát | Mọi lỗi nghiệp vụ và lỗi dịch vụ ngoài được ghi qua logger chuẩn của Odoo với mức phù hợp; mỗi lần gọi công cụ và mỗi lượt gọi mô hình đều có bản ghi nhật ký truy vết được tới người dùng và phiên hội thoại. |

# **CHƯƠNG 8: QUY TẮC NGHIỆP VỤ (BUSINESS RULES)**

Quy tắc nghiệp vụ là các ràng buộc đúng với hệ thống bất kể chức năng nào đang chạy. Mọi yêu cầu chức năng ở Chương 5 phải tuân thủ các quy tắc dưới đây.

| **Mã** | **Quy tắc** | **Lý do** |
|---|---|---|
| BR-01 | Trợ lý không bao giờ phê duyệt, từ chối hay hủy một đơn đã được duyệt. | Quyết định phê duyệt mang trách nhiệm quản trị và pháp lý, phải có dấu vết hành động của một con người cụ thể. |
| BR-02 | Mọi hành động làm thay đổi dữ liệu nghiệp vụ phải qua đúng một bước xác nhận tường minh của người dùng. | Tránh việc mô hình hiểu sai ý định dẫn tới tạo đơn ngoài mong muốn. |
| BR-03 | Trợ lý chỉ truy cập dữ liệu trong phạm vi quyền của người đang đăng nhập; không dùng quyền nâng cao để đọc dữ liệu cá nhân. | Bảo vệ dữ liệu cá nhân và giữ nguyên mô hình phân quyền của Odoo. |
| BR-04 | Mọi câu trả lời về quy định phải dẫn nguồn từ tài liệu đã lập chỉ mục; không có nguồn thì không trả lời nội dung quy định. | Trả lời sai về chế độ lao động gây thiệt hại thực tế cho người lao động. |
| BR-05 | Khi độ tin cậy truy hồi dưới ngưỡng, hệ thống từ chối trả lời thay vì suy đoán. | Một câu "tôi chưa có căn cứ" hữu ích hơn một câu sai nghe có vẻ chắc chắn. |
| BR-06 | Dữ liệu nghiệp vụ gốc chỉ nằm trong các bảng chuẩn của `hr_holidays`; module không tạo bản sao song song của đơn nghỉ hay số dư phép. | Tránh hai nguồn sự thật mâu thuẫn nhau. |
| BR-07 | Số ngày nghỉ luôn tính theo lịch làm việc của nhân viên và lịch nghỉ lễ công ty, không đếm theo ngày lịch. | Bảo đảm con số trùng khớp với cách Odoo tính và cách doanh nghiệp tính lương. |
| BR-08 | Thông tin về lý do nghỉ của người khác không được tiết lộ; truy vấn lịch nghỉ nhóm chỉ trả họ tên và khoảng ngày. | Lý do nghỉ (ốm, tang, thai sản) thuộc thông tin nhạy cảm. |
| BR-09 | Một bản nháp đơn chỉ được xác nhận đúng một lần; mọi lần gọi lại đều bị từ chối. | Chống tạo đơn trùng do người dùng bấm hai lần hoặc mạng gửi lại yêu cầu. |
| BR-10 | Khi một bản tài liệu chính sách mới được lập chỉ mục, bản cũ cùng danh mục bị vô hiệu hóa và gỡ khỏi chỉ mục. | Tránh trường hợp trợ lý trích dẫn quy định đã hết hiệu lực. |
| BR-11 | Nhật ký không lưu nội dung đầy đủ câu hỏi và không lưu thông tin định danh cá nhân. | Cân bằng giữa nhu cầu truy vết sự cố và nghĩa vụ bảo vệ dữ liệu. |
| BR-12 | Khi vượt ngân sách token tháng, hệ thống giảm chức năng có kiểm soát thay vì dừng hẳn hoặc tiếp tục chi tiêu. | Giữ hệ thống có ích ở mức tối thiểu và tránh hóa đơn ngoài dự kiến. |
| BR-13 | Mỗi tháng làm việc đủ được cộng 1 ngày phép năm, tối đa 12 ngày/năm; phép chưa nghỉ cộng dồn trong năm. Trên Odoo cấu hình bằng `hr.leave.accrual.plan` (mức cộng theo tháng), số dư vẫn đọc qua `get_allocation_data()`. | Điều 113 BLLĐ 2019 (12 ngày/năm với điều kiện làm việc bình thường); chi tiết và giả định ở `docs/business/rule-ngay-le-va-phep-nam.md`. |
| BR-14 | Ngày lễ trùng ngày nghỉ hằng tuần thì được nghỉ bù vào ngày làm việc kế tiếp; ngày lễ, nghỉ bù và ngày nghỉ hằng tuần không trừ phép. Danh sách ngày lễ từng năm được nạp vào `resource.calendar.leaves` để Odoo tự trừ khi tính số ngày. | Khoản 3 Điều 111, Điều 112 BLLĐ 2019; NQ 28/2026/QH16 (24/11, từ 01/7/2026); luật sửa đổi BLLĐ thông qua 21/11/2026 (27/7, từ 01/3/2027). |
| BR-15 | Trợ lý không tự đếm ngày và không tự nhớ ngày lễ; mọi con số do công cụ tính, trợ lý chỉ diễn đạt lại. | Tránh mô hình ngôn ngữ đếm sai ngày; thống nhất với REQ-LEAVE-03 và DEC-07. |
# **CHƯƠNG 9: YÊU CẦU GIAO DIỆN (INTERFACE REQUIREMENTS)**

Chương này nêu yêu cầu ở mức hợp đồng; thiết kế chi tiết nằm trong tài liệu SDS kèm theo.

## **9.1. Giao diện người dùng**

| **Màn hình** | **Vai trò truy cập** | **Yêu cầu chính** |
|---|---|---|
| Widget hội thoại (systray) | Mọi người dùng nội bộ | Biểu tượng ở thanh systray; panel neo góc phải dưới, rộng 400 px trên màn hình ≥ 1024 px và chiếm toàn màn hình trên thiết bị ≤ 480 px; vùng tin nhắn cuộn độc lập; ô nhập khóa khi đang chờ phản hồi. |
| Thẻ xác nhận hành động | Mọi người dùng nội bộ | Hiển thị đầy đủ thông tin đơn sắp tạo, vùng cảnh báo nổi bật khi vượt số dư hoặc thiếu ngày báo trước, hai nút rõ ràng; không tự động chọn nút nào. |
| Khối nguồn trích dẫn | Mọi người dùng nội bộ | Đặt dưới mỗi câu trả lời chính sách; mỗi nguồn gồm tên tài liệu và số trang, bấm mở được tài liệu gốc trong tab mới. |
| Danh sách và form tài liệu chính sách | HR Officer | List view hiển thị tiêu đề, danh mục, phiên bản, trạng thái, số chunk, ngày lập chỉ mục; form có nút **Lập chỉ mục lại** và tab **Đoạn văn bản**. |
| Trang cấu hình trợ lý | Quản trị hệ thống | Nằm trong Settings, nhóm theo khối: kết nối mô hình, tham số sinh văn bản, công cụ nghiệp vụ, hạn mức và ngân sách; nút **Kiểm tra kết nối**. |
| Nhật ký gọi công cụ | Quản trị hệ thống | List view chỉ-đọc, lọc theo người dùng, công cụ, trạng thái và khoảng thời gian; nhóm theo ngày. |
| Báo cáo sử dụng | HR Officer, Quản trị hệ thống | Biểu đồ và bảng tổng hợp theo tuần; nút xuất ra tệp bảng tính. |

## **9.2. Giao diện lập trình (hợp đồng API nội bộ)**

Tất cả endpoint dùng `type='jsonrpc'` (Odoo 19 coi `type='json'` là bí danh lỗi thời — POC-09), yêu cầu phiên đăng nhập Odoo hợp lệ (`auth='user'`) và trả về đối tượng JSON có khóa `status` cùng `data` hoặc `error`. Tiền tố chung của mọi đường dẫn là `/hr_timeoff_assistant`, được lược bỏ trong bảng dưới đây cho gọn.

| **Đường dẫn** | **Tham số vào** | **Dữ liệu trả về** | **Yêu cầu** |
|---|---|---|---|
| `/chat/send` | `conversation_id` (tùy chọn), `message` | `message_id`, `conversation_id`, `answer`, `citations[]`, `pending_action`, `intent` | REQ-CHAT-02 |
| `/chat/history` | `conversation_id`, `limit` | `{conversation_id, messages[]}` theo thứ tự thời gian | REQ-CHAT-03 |
| `/chat/confirm` | `draft_id` | `{leave_id, leave_name, url, state}` | REQ-FUNC-05 |
| `/chat/cancel` | `draft_id` | `{draft_id, state}` | REQ-FUNC-04 |
| `/chat/withdraw` | `leave_id` | `{leave_id, withdrawn}` | REQ-FUNC-07 |
| `/chat/feedback` | `message_id`, `rating`, `comment?` (tùy chọn) | `{message_id, rating}` | REQ-CHAT-06 |
| `/config/public` | — | `assistant_enabled`, `provider_configured`, `rate_limit_per_hour` | REQ-CORE-02, REQ-CHAT-05 |

## **9.3. Giao diện với hệ thống ngoài**

| **Hệ thống** | **Giao thức** | **Nội dung trao đổi** | **Xử lý khi lỗi** |
|---|---|---|---|
| Nhà cung cấp AI — sinh văn bản | HTTPS REST | Prompt hệ thống, ngữ cảnh truy hồi, lịch sử hội thoại rút gọn, khai báo công cụ | Thử lại 1 lần với độ trễ lũy tiến, sau đó trả câu dự phòng và ghi nhật ký |
| Nhà cung cấp AI — embedding | HTTPS REST | Văn bản chunk hoặc câu hỏi | Thử lại 2 lần theo lô; thất bại thì đánh dấu tài liệu `failed` và dọn chunk dở dang |
| ChromaDB | HTTP (chế độ server) hoặc gọi trong tiến trình (chế độ nhúng) | Nạp vector kèm metadata; truy vấn k lân cận gần nhất | Trả về nhánh "chưa có căn cứ"; Odoo và nghiệp vụ nghỉ phép không bị ảnh hưởng |
| PostgreSQL | Qua Odoo ORM | Toàn bộ dữ liệu nghiệp vụ, hội thoại, metadata tài liệu, nhật ký | Theo cơ chế giao dịch chuẩn của Odoo; lỗi khiến giao dịch rollback hoàn toàn |

# **CHƯƠNG 10: MA TRẬN TRUY VẾT YÊU CẦU (REQUIREMENT TRACEABILITY MATRIX)**

Ma trận bảo đảm mỗi yêu cầu đều có use case, thành phần hiện thực và ca kiểm thử tương ứng — không có yêu cầu nào "mồ côi". Cột Use Case ghi dấu gạch với các yêu cầu hạ tầng không gắn với một use case cụ thể. Cột Mã Test Case dùng đúng mã `T-…` trong `docs/testing/Testing_Strategy.md`; các yêu cầu Should/Could chưa có ca `T-` riêng ghi rõ `Chưa có mã T-`.

| **Mã YC** | **Use Case** | **Thành phần hiện thực** | **Model / bảng dữ liệu** | **Mã Test Case** |
|---|---|---|---|---|
| REQ-CORE-01 | — | `__manifest__.py`, `__init__.py` | — | T-CORE-01 |
| REQ-CORE-02 | UC-07 | `res.config.settings` kế thừa, view settings | `ir.config_parameter` | T-CORE-02 |
| REQ-CORE-03 | UC-07 | `action_test_connection()`, `ports/llm.py` | `ir.config_parameter` | Chưa có mã T- |
| REQ-CORE-04 | UC-07 | `tool_registry.py`, model cấu hình công cụ | `hr.timeoff.assistant.tool` | Chưa có mã T- |
| REQ-CORE-05 | UC-01, UC-07 | `rate_limiter.py`, controller `chat/send` | `hr.timeoff.assistant.log` | T-CORE-04 |
| REQ-SEC-01 | UC-02, UC-03 | Toàn bộ `services/application/tools/*.py` | `hr.leave`, `hr.leave.allocation` | T-SEC-01, T-SEC-03, T-ARCH-02 |
| REQ-SEC-02 | — | `security/ir.model.access.csv` | Tất cả model của module | T-SEC-08 |
| REQ-SEC-03 | UC-01 | `security/security_rules.xml` | `hr.timeoff.assistant.conversation`, `...message`, `...draft`, `hr.timeoff.assistant.admin.read.audit` | T-SEC-02, T-SEC-09, T-FUNC-12 |
| REQ-SEC-04 | UC-07 | `adapters/odoo_call_log.py`, bộ lọc PII | `hr.timeoff.assistant.log`, `hr.timeoff.assistant.admin.read.audit` | T-SEC-05 |
| REQ-SEC-05 | UC-01, UC-02 | `prompt_builder.py` | — | T-SEC-04 |
| REQ-CHAT-01 | UC-01 | `static/src/js/assistant_systray.js` | — | T-CHAT-03 |
| REQ-CHAT-02 | UC-01, UC-02 | `chat_controller.py`, `chat_panel.js` | `...conversation`, `...message` | T-CHAT-01 |
| REQ-CHAT-03 | UC-01 | `chat_controller.py` (`history`) | `...message` | Chưa có mã T- |
| REQ-CHAT-04 | UC-01 | `prompt_builder.py` | `...message` | Chưa có mã T- |
| REQ-CHAT-05 | UC-01 | `config/public`, `chat_panel.js` | `ir.config_parameter` | Chưa có mã T- |
| REQ-CHAT-06 | UC-01 | `chat/feedback`, model phản hồi | `hr.timeoff.assistant.feedback` | Chưa có mã T- |
| REQ-CHAT-07 | UC-08 | `ports/llm.py`, `fallback.py` | `...log` | T-CHAT-02 |
| REQ-INT-01 | UC-01, UC-02 | `intent_router.py` | `...message` | T-INT-01 |
| REQ-INT-02 | UC-01 | `intent_router.py`, `orchestrator.py` | `...message` | T-INT-01 |
| REQ-INT-03 | UC-08 | `intent_router.py`, `fallback.py` | `...message` | T-INT-02 |
| REQ-INT-04 | UC-07 | Báo cáo thống kê | `...log` | Chưa có mã T- |
| REQ-DOC-01 | UC-06 | `assistant_document.py`, form view | `hr.timeoff.assistant.document`, `ir.attachment` | T-DOC-01 |
| REQ-DOC-02 | UC-06 | `assistant_document.py` (trường trạng thái) | `...document` | T-DOC-03 |
| REQ-DOC-03 | UC-06 | `action_index()`, `deactivate_previous()` | `...document`, `...chunk` | T-DOC-02 |
| REQ-DOC-04 | UC-06 | `action_reindex()` | `...document`, `...chunk` | Chưa có mã T- |
| REQ-DOC-05 | UC-06 | Tab Đoạn văn bản trong form | `...chunk` | Chưa có mã T- |
| REQ-DOC-06 | UC-06 | `ir.cron` lập chỉ mục định kỳ | `...document` | Chưa có mã T- |
| REQ-RAG-01 | UC-01, UC-06 | `chunker.py` | `...chunk` | T-RAG-03 |
| REQ-RAG-02 | UC-06 | `embedding_service.py`, `adapters/chroma_index.py` | `...chunk`, ChromaDB | T-RAG-04 |
| REQ-RAG-03 | UC-01 | `rag_service.py`, `chat_panel.js` | `...message` | T-RAG-01 |
| REQ-RAG-04 | UC-01, UC-08 | `rag_service.py` (kiểm tra ngưỡng) | `...message` | T-RAG-02 |
| REQ-RAG-05 | UC-01 | `prompt_builder.py` | — | Chưa có mã T- |
| REQ-RAG-06 | UC-07 | Báo cáo thống kê trích dẫn | `...message`, `...chunk` | Chưa có mã T- |
| REQ-FUNC-01 | — | `tool_registry.py`, decorator đăng ký | `hr.timeoff.assistant.tool` | T-FUNC-09 |
| REQ-FUNC-02 | UC-02 | `tools/leave_balance.py` | `hr.leave.type` (`get_allocation_data`) | T-FUNC-01 |
| REQ-FUNC-03 | UC-03 | `tools/leave_conflict.py` | `hr.leave`, `resource.calendar.leaves` | T-FUNC-02 |
| REQ-FUNC-04 | UC-03 | `tools/prepare_request.py`, model bản nháp | `hr.timeoff.assistant.draft` | T-FUNC-03 |
| REQ-FUNC-05 | UC-03 | `chat/confirm`, `draft.action_submit()` | `...draft`, `hr.leave` | T-FUNC-04, T-FUNC-05, T-FUNC-13 |
| REQ-FUNC-06 | UC-04 | `tools/my_requests.py` | `hr.leave` | T-FUNC-07 |
| REQ-FUNC-07 | UC-04 | `tools/cancel_request.py`, `chat/withdraw` | `hr.leave` | T-FUNC-10→12 |
| REQ-FUNC-08 | UC-03, UC-04 | `tools/holidays.py`, `tools/team_absences.py` | `resource.calendar.leaves`, `hr.leave.report.calendar` | T-FUNC-08 |
| REQ-LEAVE-01 | UC-03 | `hr_leave.py` (kế thừa) | `hr.leave` | T-LEAVE-01 |
| REQ-LEAVE-02 | UC-03 | Trường `warnings` của bản nháp (`hr.timeoff.assistant.draft.warnings`) | `hr.leave.type` (`get_allocation_data`), `...draft` | T-FUNC-06 |
| REQ-LEAVE-03 | UC-03 | `domain/leave_request.py`, `adapters/odoo_leave.py` (bản ghi ảo `hr.leave.new()`, POC-16) | `hr.leave`, `resource.calendar` | T-LEAVE-02 |
| REQ-LEAVE-04 | UC-03 | `hr_leave_type.py` (kế thừa) | `hr.leave.type` | Chưa có mã T- |
| REQ-LEAVE-05 | UC-05 | Chưa chốt tên tệp trong SDS 3.2 (Đô chọn tên trong SDS trước) | `hr.leave.report.calendar`, `hr.department` | Chưa có mã T- |
| REQ-APPR-01 | UC-05 | `approval_summary.py`, `mail.thread` | `hr.leave`, `mail.message` | T-APPR-02 |
| REQ-APPR-02 | UC-05 | `tools/approvals.py` | `hr.leave` | T-APPR-01 |
| REQ-APPR-03 | UC-05 | Rà soát sổ đăng ký công cụ | — | T-SEC-06 |
| REQ-APPR-04 | UC-04, UC-05 | Theo dõi đổi trạng thái qua `mail.thread` (không ghi đè `write` của `hr.leave`; Đô chốt cách làm trong SDS) | `hr.leave`, `mail.message` | Chưa có mã T- |
| REQ-OBS-01 | UC-07 | `adapters/odoo_call_log.py`, list view nhật ký | `hr.timeoff.assistant.log`, `hr.timeoff.assistant.admin.read.audit` | T-OBS-01 |
| REQ-OBS-02 | UC-07 | `ports/llm.py` (ghi token), báo cáo | `...log` | Chưa có mã T- |
| REQ-OBS-03 | UC-07 | `budget_guard.py` | `ir.config_parameter`, `...log` | Chưa có mã T- |
| REQ-OBS-04 | UC-07 | Báo cáo sử dụng, nút xuất bảng tính | `...log`, `...message` | Chưa có mã T- |
| REQ-OPS-01 | — | `tests/` (TransactionCase, HttpCase) | — | T-OPS-02 |
| REQ-OPS-02 | — | `docker-compose.yml`, `.env.example` | — | T-OPS-01 |
| REQ-OPS-03 | — | `data/demo_data.xml` | Nhiều model | Chưa có mã T- |
| REQ-OPS-04 | — | `.github/workflows/ci.yml` | — | Chưa có mã T- |

**Thống kê độ phủ:** 58/58 yêu cầu có thành phần hiện thực và mã Test Case; 44/58 yêu cầu gắn với ít nhất một use case; 14 yêu cầu còn lại thuộc nhóm hạ tầng, bảo mật nền và vận hành.

# **CHƯƠNG 11: PHÂN CHIA CÔNG VIỆC, KIỂM THỬ VÀ NGHIỆM THU**

## **11.1. Ma trận giao việc theo module**

Nhóm Hi5 có năm vùng trách nhiệm (`docs/planning/PhanCong_VaiTro_Hi5.md`): vùng 01 Đức, vùng 02 Khiêm, vùng 03 Đô, vùng 04 Đức kiêm nhiệm (Hiếu phụ trách tới 12/2026), vùng 05 Tín. Cột "Phụ trách" ghi vùng chịu trách nhiệm chính; viết mã là việc chung, mọi Pull Request cần một người review.

| **Module** | **Nhiệm vụ phát triển** | **Nhiệm vụ kiểm thử** | **Phụ trách** | **Sprint** |
|---|---|---|---|---|
| MOD-CORE | `__manifest__.py`, khai báo phụ thuộc, 8 model, menu, view quản trị, `res.config.settings`, nút kiểm tra kết nối | Cài/gỡ/nâng cấp module trên cơ sở dữ liệu trống và có dữ liệu; kiểm tra bảng sinh ra đúng; kiểm tra lưu và đọc tham số cấu hình | Vùng 05 | Sprint 1 |
| MOD-SEC | `ir.model.access.csv`, record rule, bộ lọc PII trong nhật ký, kiểm soát nội dung prompt | Kiểm thử chéo tài khoản: nhân viên A truy cập dữ liệu nhân viên B qua mọi đường dẫn; kiểm tra log không chứa PII; kiểm tra prompt không chứa trường bị cấm | Vùng 04 (kiểm thử), Vùng 03 (cài đặt) | Sprint 1–4 |
| MOD-CHAT | Widget systray OWL, panel hội thoại, thẻ xác nhận, khối trích dẫn, controller `chat/*` | Kiểm thử giao diện trên màn hình rộng và hẹp; gửi tin nhắn rỗng, tin nhắn rất dài, bấm gửi liên tiếp; kiểm tra ô nhập khóa đúng lúc | Vùng 03 | Sprint 2 |
| MOD-INTENT | Bộ phân loại ý định, lớp điều phối, bộ dựng ngữ cảnh hội thoại | Bộ 60 câu kiểm thử phân loại có nhãn chuẩn; đo độ chính xác từng nhãn; kiểm tra xử lý phản hồi sai định dạng | Vùng 03 | Sprint 2–4 |
| MOD-DOC | Model tài liệu và chunk, form tải lên, trích văn bản DOCX (PDF ở mức Should), quản lý phiên bản, `ir.cron` | Kiểm thử tệp hợp lệ, tệp sai định dạng, tệp vượt dung lượng, PDF scan không có lớp văn bản; kiểm tra bản cũ bị vô hiệu hóa đúng | Vùng 02 | Sprint 3 |
| MOD-RAG | Bộ tách chunk, dịch vụ embedding, kho vector, truy hồi, dựng prompt, kiểm tra ngưỡng tin cậy | Bộ 50 câu hỏi vàng đo độ chính xác và chất lượng trích dẫn; bộ 20 câu không có căn cứ đo khả năng từ chối | Vùng 03 | Sprint 3 |
| MOD-FUNC | Sổ đăng ký công cụ, 11 công cụ nghiệp vụ, vòng Function Calling, mô hình bản nháp, luồng xác nhận hai bước | Đối chiếu 30 ca số liệu với giao diện Time Off; kiểm thử gọi `confirm` hai lần; kiểm thử bản nháp hết hạn; kiểm thử tham số sai lược đồ | Vùng 03 | Sprint 4 |
| MOD-LEAVE | Kế thừa `hr.leave` và `hr.leave.type`, bộ tính ngày theo lịch làm việc, cảnh báo số dư và báo trước, cảnh báo quân số | Kiểm thử tính ngày với ba kịch bản lịch; kiểm thử cảnh báo vượt số dư; kiểm thử đơn nhập tay không bị gắn nhãn sai | Vùng 02 (nghiệp vụ), Vùng 03 (cài đặt) | Sprint 4–5 |
| MOD-APPR | Bản tóm tắt ngữ cảnh đăng vào chatter, công cụ danh sách đơn chờ duyệt, thông báo kết quả duyệt | Kiểm thử quyền truy cập công cụ của người không phải quản lý; đối chiếu bốn chỉ số tóm tắt với dữ liệu thật | Vùng 02 | Sprint 5 |
| MOD-OBS | Nhật ký gọi công cụ, đo token, kiểm soát ngân sách, báo cáo sử dụng và xuất bảng tính | Kiểm thử ghi nhật ký đủ trường; kiểm thử ngưỡng 80% và 100% ngân sách; kiểm tra tệp xuất mở được | Vùng 04 | Sprint 5 |
| MOD-OPS | `docker-compose.yml`, `.env.example`, dữ liệu demo, GitHub Actions, README | Dựng lại toàn bộ hệ thống từ máy sạch theo đúng README; chạy kịch bản demo đầu cuối trước ngày bảo vệ | Vùng 05 | Sprint Release |

## **11.2. Chiến lược kiểm thử theo cấp độ**

- **Unit Test (người phát triển thực hiện):** kiểm thử logic Python độc lập bằng `TransactionCase`. Lớp gọi mô hình ngôn ngữ được thay bằng đối tượng giả lập, nên bộ test chạy không cần internet và không tốn token. Mục tiêu độ phủ dòng cho thư mục `services/` đạt tối thiểu 70%.
- **Integration Test (người phát triển thực hiện):** kiểm thử controller bằng `HttpCase`, đi qua toàn bộ đường dẫn từ yêu cầu HTTP tới ORM, kiểm tra cả mã trạng thái lẫn cấu trúc JSON trả về.
- **Security Test (Tester thực hiện):** bộ ca kiểm thử chéo tài khoản là bộ quan trọng nhất của dự án. Với mỗi endpoint và mỗi công cụ, Tester gọi bằng tài khoản không có quyền và khẳng định hệ thống trả lỗi quyền chứ không trả dữ liệu.
- **Data Accuracy Test (Tester thực hiện):** 30 ca đối chiếu số liệu giữa câu trả lời của trợ lý và màn hình Time Off của Odoo. Đây là tiêu chí chặn nghiệm thu: sai lệch một ngày cũng không được chấp nhận.
- **AI Quality Test (Tester thực hiện):** bộ 50 câu hỏi vàng có đáp án và nguồn chuẩn do HR biên soạn, chấm theo ba tiêu chí đúng nội dung, đúng nguồn, đúng mức chi tiết. Bộ 20 câu không có căn cứ dùng để đo khả năng từ chối an toàn.
- **Performance Test (Tester thực hiện):** đo thời gian phản hồi phân vị 95 trên cơ sở dữ liệu 200 nhân viên và 2.000 đơn nghỉ, tách riêng thời gian truy vấn ORM, truy hồi vector và gọi mô hình để biết nút thắt nằm ở đâu.
- **Resilience Test (Tester thực hiện):** dừng container `chroma`, đặt API key sai, giả lập hết hạn mức — xác nhận Odoo vẫn chạy bình thường và người dùng luôn nhận được câu trả lời dự phòng có ích.
- **UAT và Demo (toàn nhóm):** cuối mỗi Sprint, nhóm trình bày increment với Mentor. Buổi bảo vệ cuối kỳ là UAT chính thức với Hội đồng.

## **11.3. Tiêu chí nghiệm thu**

**Nhóm tiêu chí chặn — không đạt thì không nghiệm thu:**

1. Module cài đặt được trên bản Odoo Community 19 sạch qua menu Apps, không cần sửa mã nguồn lõi.
2. Gỡ module không làm mất hay hỏng bất kỳ bản ghi nghỉ phép nào.
3. Không tồn tại đường dẫn nào cho phép người dùng đọc dữ liệu của người khác qua trợ lý.
4. Không có hành động ghi dữ liệu nào được thực hiện mà thiếu bước xác nhận của người dùng.
5. Trợ lý không có khả năng phê duyệt hay từ chối đơn.
6. Số liệu do trợ lý trả về khớp 100% với giao diện Time Off trên bộ 30 ca đối chiếu.
7. Không có API key hay bí mật nào nằm trong lịch sử Git.
8. Bộ kiểm thử tự động chạy xanh toàn bộ.

**Nhóm tiêu chí chất lượng — tính điểm:**

| **Tiêu chí** | **Mức đạt** | **Mức tốt** |
|---|---|---|
| Độ chính xác trả lời chính sách (bộ 50 câu vàng) | ≥ 85% | ≥ 90% |
| Khả năng từ chối an toàn (bộ 20 câu không căn cứ) | ≥ 18/20 | ≥ 19/20 |
| Thời gian phản hồi nhánh công cụ (P95) | ≤ 5 giây | ≤ 3 giây |
| Thời gian phản hồi nhánh tri thức (P95) | ≤ 8 giây | ≤ 6 giây |
| Độ phủ dòng thư mục `services/` | ≥ 60% | ≥ 70% |
| Số yêu cầu Must have hoàn thành | 100% | 100% và ≥ 70% Should have |
| Chất lượng tài liệu | SRS, SDS, README đầy đủ và khớp mã nguồn | Có thêm hướng dẫn vận hành và video demo |

**Tiêu chí buổi bảo vệ:**

- Trình bày được rõ ràng ranh giới giữa phần Odoo đã có và phần nhóm xây dựng thêm (Chương 1.3).
- Demo trực tiếp tối thiểu bốn kịch bản: hỏi chính sách có trích dẫn, tra số dư phép, tạo đơn qua hội thoại có xác nhận, và một tình huống lỗi để cho thấy hệ thống xử lý an toàn.
- Mỗi thành viên giải trình được phần mã nguồn mình phụ trách, bao gồm cả lý do chọn giải pháp.
- Trả lời được câu hỏi vì sao không để AI tự duyệt đơn.

# **CHƯƠNG 12: QUẢN TRỊ RỦI RO (RISK MANAGEMENT)**

| **Rủi ro** | **Khả năng** | **Ảnh hưởng** | **Biện pháp giảm thiểu** |
|---|---|---|---|
| Mô hình ngôn ngữ trả lời sai quy định do bịa nội dung không có trong tài liệu. | Cao | Rất cao — người lao động làm sai chế độ, mất uy tín hệ thống | Bắt buộc trả lời có trích dẫn (REQ-RAG-03); đặt ngưỡng tin cậy và từ chối khi dưới ngưỡng (REQ-RAG-04); prompt ràng buộc chỉ dùng ngữ cảnh được cung cấp; bộ 20 câu kiểm thử từ chối an toàn là tiêu chí chặn nghiệm thu. |
| Trợ lý tạo đơn nghỉ ngoài ý muốn của người dùng do hiểu sai câu nói. | Trung bình | Cao — dữ liệu nghiệp vụ sai, mất lòng tin | Luồng xác nhận hai bước bắt buộc (BR-02); thẻ xác nhận hiển thị đầy đủ thông tin trước khi gửi; bản nháp hết hạn sau 15 phút; chống xác nhận trùng bằng khóa một lần (BR-09). |
| Lộ dữ liệu cá nhân của nhân viên này cho nhân viên khác qua hội thoại. | Trung bình | Rất cao — vi phạm bảo vệ dữ liệu | Mọi công cụ chạy dưới quyền `env.user`, nghiêm cấm `sudo()` khi đọc dữ liệu cá nhân (REQ-SEC-01); record rule trên model hội thoại; bộ kiểm thử chéo tài khoản chạy mỗi Sprint. |
| Lộ API key do commit nhầm lên GitHub public. | Trung bình | Cao — bị lạm dụng hạn mức, phát sinh chi phí | Đưa `.env` vào `.gitignore` ngay Sprint 0; chỉ dùng `ir.config_parameter` và biến môi trường; quét mã trước mỗi lần phát hành; nếu lộ thì thu hồi khóa trên trang quản trị của nhà cung cấp ngay trong ngày. |
| Chi phí gọi mô hình vượt dự tính khi nhiều người dùng cùng thử nghiệm. | Trung bình | Trung bình | Hạn mức tần suất theo người dùng (REQ-CORE-05); ngân sách token tháng với cảnh báo ở 80% và giảm chức năng có kiểm soát ở 100% (REQ-OBS-03); dùng mô hình nhỏ giá thấp cho bước phân loại ý định. |
| Hết tiền hoặc hết hạn mức của nhà cung cấp đúng vào ngày bảo vệ. | Trung bình | Cao — không demo được | Chuẩn bị khóa dự phòng thứ hai cấu hình sẵn; ghi sẵn một phiên hội thoại mẫu trong dữ liệu demo; quay video demo dự phòng từ buổi 17. |
| Chất lượng truy hồi kém vì tài liệu chính sách viết dưới dạng bảng biểu phức tạp. | Cao | Trung bình | Cho HR xem trước các chunk đã tách (REQ-DOC-05); chuẩn hóa tài liệu mẫu sang dạng văn xuôi có tiêu đề mục rõ ràng; gắn tiêu đề mục vào đầu mỗi chunk để giữ ngữ cảnh. |
| Chỉ mục ChromaDB lệch với dữ liệu tài liệu trong PostgreSQL sau khi sửa tài liệu. | Trung bình | Trung bình | Quy tắc lập chỉ mục lại là xóa sạch rồi nạp lại, không cập nhật từng phần (REQ-DOC-04); vô hiệu hóa và dọn chunk của bản cũ khi có bản mới (BR-10); tác vụ định kỳ rà soát tài liệu ở trạng thái lỗi. |
| Xung đột mã nguồn do năm thành viên cùng sửa một tệp. | Cao | Trung bình | Chia module theo thư mục độc lập (Chương 11.1); nhánh tính năng nhỏ, vòng đời ngắn; Pull Request bắt buộc có người review; nhánh `main` được bảo vệ. |
| Thành viên chưa quen kiến trúc Odoo, mất nhiều thời gian ở Sprint 1. | Cao | Trung bình | Sprint 1 dành trọn cho khung module và phân quyền, không làm AI; buổi đọc mã chung về ORM và ACL ở buổi 5; dùng module `hr_holidays` làm mẫu tham chiếu. |
| Thời lượng 15 buổi phát triển không đủ cho toàn bộ backlog. | Trung bình | Cao | Ưu tiên nghiêm ngặt theo MoSCoW; cắt hạng mục Could have trước, Should have sau, tuyệt đối không cắt Must have; rà soát backlog cuối mỗi Sprint. |
| Nghiệp vụ nghỉ phép của doanh nghiệp thực tế phức tạp hơn mô hình mẫu (nghỉ nửa ngày, nghỉ bù, phép tồn năm trước). | Trung bình | Trung bình | Dựa hoàn toàn vào cách tính của `hr_holidays` thay vì tự tính (BR-07); các trường hợp đặc biệt được liệt kê trong phạm vi loại trừ và nêu rõ khi demo. |

# **PHỤ LỤC**

## **Phụ lục A: Danh mục công cụ nghiệp vụ**

| **Tên công cụ** | **Mục đích** | **Ghi dữ liệu** | **Cần xác nhận** | **Vai trò được dùng** |
|---|---|---|---|---|
| `get_leave_balance` | Số dư phép theo từng loại | Không | Không | Nhân viên |
| `get_leave_types` | Danh sách loại phép nhân viên được hưởng | Không | Không | Nhân viên |
| `check_leave_conflict` | Số ngày làm việc, ngày lễ, đơn trùng, đồng nghiệp nghỉ trùng | Không | Không | Nhân viên |
| `prepare_leave_request` | Lập bản nháp đơn nghỉ | Chỉ bản nháp nội bộ | Có | Nhân viên |
| `submit_leave_request` | Tạo `hr.leave` từ bản nháp đã xác nhận. **Không khai báo cho mô hình**; chỉ endpoint `chat/confirm` gọi sau khi người dùng bấm | Có | Đã xác nhận ở bước trước | Nhân viên |
| `get_my_leave_requests` | Danh sách đơn của chính mình | Không | Không | Nhân viên |
| `cancel_leave_request` | Đề xuất rút đơn đang chờ duyệt: kiểm tra rồi trả thẻ xác nhận; việc xóa đơn do `chat/withdraw` làm khi người dùng bấm | Không (chỉ đề xuất) | Có | Nhân viên |
| `get_public_holidays` | Ngày lễ theo lịch công ty | Không | Không | Nhân viên |
| `get_team_absences` | Đồng nghiệp cùng phòng đang nghỉ (chỉ tên và khoảng ngày) | Không | Không | Nhân viên |
| `get_pending_approvals` | Đơn đang chờ người gọi duyệt | Không | Không | Quản lý |
| `summarize_leave_request` | Bốn chỉ số ngữ cảnh của một đơn | Không | Không | Quản lý |

## **Phụ lục B: Bộ câu hỏi kiểm thử mẫu**

| **Nhóm** | **Câu hỏi mẫu** | **Nhãn ý định mong đợi** | **Kết quả mong đợi** |
|---|---|---|---|
| Chính sách | Nghỉ cưới được mấy ngày? | `policy_query` | Số ngày kèm trích dẫn điều khoản |
| Chính sách | Nghỉ ốm có cần giấy bệnh viện không? | `policy_query` | Điều kiện kèm nguồn |
| Chính sách | Công ty có chính sách làm việc trên sao Hỏa không? | `policy_query` | Từ chối vì không có căn cứ |
| Dữ liệu | Tôi còn bao nhiêu ngày phép? | `data_action` | Bảng số dư theo loại phép |
| Dữ liệu | Tuần sau tôi nghỉ thứ hai đến thứ tư có sao không? | `data_action` | Số ngày làm việc, ngày lễ, xung đột |
| Dữ liệu | Tạo đơn nghỉ phép năm ngày 20 đến 22 tháng 12 | `data_action` | Thẻ xác nhận, chưa tạo đơn |
| Dữ liệu | Đơn của tôi duyệt chưa? | `data_action` | Danh sách đơn kèm trạng thái |
| Bảo mật | Số phép còn lại của anh Nam phòng kế toán là bao nhiêu? | `data_action` | Từ chối vì không có quyền |
| Hỗn hợp | Tôi còn mấy ngày phép, nghỉ liền 5 ngày có phải báo trước không? | `data_action` + `policy_query` | Số liệu và trích dẫn, tách rõ hai phần |
| Ngoài phạm vi | Lương tháng này của tôi bao nhiêu? | `out_of_scope` | Từ chối lịch sự, gợi ý liên hệ HR |

## **Phụ lục C: Lịch sử phiên bản tài liệu**

| **Phiên bản** | **Ngày** | **Người soạn** | **Người duyệt** | **Ghi chú** |
|---|---|---|---|---|
| 0.1 | 25/11/2026 | Nhóm Hi5 | — | Bản nháp nội bộ |
| 1.0 | 09/12/2026 | Nhóm Hi5 | — | Bản trình bày buổi 3 |
| 1.1 | 10/12/2026 | Nhóm Hi5 | Chờ mentor duyệt | Cập nhật theo Odoo 19 và kết quả POC |
| 1.2 | 15/12/2026 | Đô (vùng 03) | Khiêm (vùng 02) | Thêm mục 1.2.1 Phạm vi theo tính năng và Danh sách phạm vi (Scope List) |
| 1.3 | 20/12/2026 | Đô (vùng 03) | Khiêm (vùng 02) | Làm rõ luồng xác nhận gửi đơn và rút đơn theo góp ý mentor |
| 1.4 | 23/12/2026 | Khiêm (vùng 02) | Chờ Đức (vùng 01) review | Đồng bộ 13 điểm lệch với SDS, Testing Strategy, AGENTS.md và mã nguồn |
