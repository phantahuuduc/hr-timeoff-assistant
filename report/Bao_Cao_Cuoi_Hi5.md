# Báo cáo cuối — HR & Time Off Assistant

| | |
|----------------------|--------------------------------------------------------------------|
| Nhóm | Hi5: Đức (trưởng nhóm), Khiêm, Đô, Hiếu, Tín |
| Môn học | Chuyên đề Python — Kiến Vua × ITC |
| Chủ sở hữu | Đức — vùng 01 |
| Phiên bản | 0.9 — bản nháp, số liệu chốt 30/12/2026 |
| Ngày cập nhật | 30/12/2026 |
| Mã nguồn được đo | `main`, commit `1e7d121` |
| Truy vết | HTA-35 → REQ-OPS-01, REQ-OPS-02 → SDS chương 2, 5, 8, 10 → T-OPS-01, T-OPS-02 |

Bản 1.0 chỉ phát hành khi các mục ghi **Chưa đo** ở chương 5 đã có số.

## 1. Tóm tắt

`hr_timeoff_assistant` là module Odoo 19 Community, thêm trợ lý hội thoại tiếng Việt vào nghiệp vụ nghỉ phép có sẵn (`hr_holidays`). Nhân viên hỏi quy chế, tra số phép và lập đơn bằng câu nói thường. Quản lý hỏi được đơn nào đang chờ mình duyệt.

- **Luồng chính đã chạy từ đầu đến cuối** trên Odoo thật với mô hình AI thật: hỏi quy chế, tra số dư, lập đơn, xác nhận, quản lý xem đơn, rút đơn.
- **Con người giữ quyền quyết định.** Trợ lý không ghi đơn khi người dùng chưa bấm xác nhận, và không duyệt hay từ chối đơn.
- **33/34 yêu cầu Must đã làm xong.** Yêu cầu còn lại là cài trên máy sạch (HTA-34).
- **Còn hai phép đo quan trọng chưa có kết quả:** chất lượng trả lời trên 50 câu hỏi vàng (HTA-70) và đối chiếu số dư trên 30 trường hợp (HTA-84).

## 2. Bài toán và ranh giới

| Vấn đề | Trợ lý giải quyết |
|----------------------------------------|------------------------------------------------------------|
| Quy chế nằm rải rác, nhân viên hỏi nhân sự cùng một câu nhiều lần | Trả lời từ tài liệu nhân sự đã nạp, kèm tên điều khoản để tự kiểm tra |
| Nhân viên không nhớ số dư, chọn sai loại phép | Đọc số dư từ chính hàm của Odoo; thẻ xác nhận hiện số dư trước và sau khi nghỉ |
| Quản lý duyệt thiếu bối cảnh | Bốn chỉ số ghi vào đơn, cảnh báo khi nhiều người cùng phòng nghỉ một ngày |

**Odoo đã có:** loại phép, cấp phép, đơn nghỉ, quy trình duyệt, kiểm tra vượt số dư và trùng ngày.
**Nhóm xây thêm:** khung chat, hỏi đáp quy chế có trích dẫn, công cụ nghiệp vụ, thẻ xác nhận, tóm tắt cho người duyệt, nạp ngày lễ Việt Nam, lọc dữ liệu gửi ra ngoài, nhật ký.

Ngoài phạm vi: duyệt đơn qua trợ lý, hủy đơn đã duyệt, xin nghỉ nửa ngày hoặc theo giờ, chấm công, tính lương, ứng dụng di động.

## 3. Thiết kế

### 3.1. Kiến trúc

Module theo kiến trúc hexagonal (DEC-14): phần lõi không biết Odoo, nhà cung cấp AI hay kho vector.

```
Khung chat (OWL)
   |  jsonrpc
   v
controllers/  ->  bootstrap.py
   |
   v
application/  ->  domain/    luật nghiệp vụ, Python thuần
   |
   v
ports/                       lõi cần gì từ bên ngoài
   ^
adapters/     ->  Odoo ORM, DeepSeek, ChromaDB, embedding
```

Nhờ vậy 568 ca kiểm thử chạy được trong vài giây mà không cần Odoo hay Internet. Đổi nhà cung cấp AI chỉ cần thêm một adapter. `test_architecture.py` tự chặn khi có mã phá ranh giới tầng.

### 3.2. Một lượt hỏi đi qua đâu

1. Kiểm tra trợ lý đang bật, người dùng còn lượt hỏi, và câu hỏi không mạo tên người khác.
2. Mô hình phân loại câu hỏi: quy chế, dữ liệu, hoặc ngoài phạm vi.
3. Nhánh quy chế tìm tối đa 5 đoạn liên quan trong tài liệu. Dưới ngưỡng tương đồng thì từ chối, không đoán.
4. Nhánh dữ liệu cho mô hình chọn công cụ. Công cụ chạy bằng quyền của người đang đăng nhập; tham số được kiểm tra trước khi chạy.
5. Kết quả được lọc dữ liệu cá nhân trước khi gửi cho mô hình soạn câu trả lời.

### 3.3. Thao tác ghi dữ liệu

Tạo đơn và rút đơn đều theo bốn bước: **mô hình đề xuất → giao diện hiện thẻ → người dùng bấm → máy chủ ghi bằng quyền người dùng**. Mô hình không gọi được công cụ ghi đơn. Bản nháp hết hạn sau 15 phút và chỉ dùng được một lần.

![Thẻ xác nhận hiện số ngày, số dư trước và sau, và cảnh báo trước khi gửi](images/demo_02_the_xac_nhan.jpg)

### 3.4. Bảo mật

| Rủi ro | Cách chặn | Kiểm chứng |
|--------------------------|--------------------------------------------|----------------------|
| Đọc dữ liệu người khác | Công cụ chạy bằng quyền người dùng, không nhận mã nhân viên | T-SEC-01, T-SEC-03, HTA-30 |
| Tự xưng là người khác trong khung chat | Danh tính lấy từ tài khoản đăng nhập | T-SEC-10 |
| Lộ dữ liệu cá nhân ra dịch vụ AI | Bộ lọc `sanitize()`; câu trả lời có họ tên do công cụ tự soạn (DEC-16) | T-SEC-04, T-CHAT-05 |
| AI tự duyệt đơn | Không có công cụ nào gọi hàm duyệt | T-SEC-06 |
| Gửi trùng đơn | Ràng buộc `UNIQUE(leave_id)` và bản nháp dùng một lần | T-SEC-07 |
| Lộ khóa API | Khóa nằm trong `.env` hoặc cấu hình hệ thống | Quét lịch sử Git, chương 5 |

## 4. Công nghệ và lý do chọn

| Thành phần | Lựa chọn | Lý do | Quyết định |
|---------------|----------------------------|------------------------------------------|---------------|
| Nền tảng | Odoo 19.0 Community, Python 3.12, PostgreSQL 16 | Yêu cầu của môn học | DEC-01 |
| Mô hình chat | DeepSeek (`deepseek-flash`) | Nhóm có khóa để chạy thật; đúng 30/30 câu phân loại mẫu. Lớp gọi OpenAI vẫn có sẵn | DEC-15 |
| Embedding | `multilingual-e5-small` chạy trong Docker | Không cần khóa, chạy được trên CPU, tài liệu quy chế không phải gửi ra ngoài để tạo vector | DEC-18 |
| Kho vector | ChromaDB 1.5.9 | Dịch vụ riêng, không phải cài thêm phần mở rộng PostgreSQL | DEC-03 |
| Vòng gọi công cụ | Tự viết, không dùng LangChain | Chỉ cần hai chức năng nhỏ; dễ giải thích và kiểm thử | DEC-06 |
| Giao diện | OWL, SCSS | Có sẵn trong Odoo 19 | — |

Baseline của môn ghi OpenAI hoặc Claude. Nhóm dùng DeepSeek làm mặc định; lớp gọi Claude (HTA-66) chưa làm.

## 5. Kết quả

### 5.1. Chức năng

| Mức | Số yêu cầu | Đã xong | Chưa xong |
|---------|-----------|----------|------------------------------------------------------------|
| Must | 34 | 33 | REQ-OPS-02: đã chạy bằng Docker Compose, chờ một thành viên khác cài từ đầu trên máy sạch (HTA-34) |
| Should | 18 | 12 | REQ-CORE-04, REQ-INT-02 (HTA-77), REQ-DOC-06, REQ-APPR-04 (HTA-75), REQ-OPS-03 (HTA-33); REQ-OBS-02 mới có số token, chưa có chi phí |
| Could | 6 | 1 | REQ-CHAT-05 (câu hỏi gợi ý) đã có; các mục khác chưa làm |

REQ-CORE-04 (bật tắt từng công cụ) và REQ-DOC-06 (tự lập chỉ mục định kỳ) hiện chưa có ticket Jira.

### 5.2. Kiểm thử tự động

| Phần | Kết quả ngày 30/12/2026 |
|----------------------------|--------------------------------------------------------------|
| Python thuần | 568 ca đạt (542 ca `services`, 26 ca `leave_rules`) |
| Trong Odoo 19 | 370 ca đạt, 0 lỗi |
| Độ phủ dòng của `services/` | 88%, chỉ tính test Python thuần (mục tiêu 70%, NFR-16) |
| CI trên `main` | Xanh cả ba phần: ruff, Python, Odoo |

### 5.3. Đối chiếu chỉ tiêu

| Chỉ tiêu | Mục tiêu | Kết quả | Ghi chú |
|--------------------------|------------------|------------------|--------------------------------------|
| Hỏi dữ liệu (NFR-01) | P95 ≤ 3 giây | 0,9–2,4 giây | 12 lượt trên máy demo; chưa đo trên 200 nhân viên và 2.000 đơn |
| Hỏi quy chế (NFR-02) | P95 ≤ 6 giây | 1,0–1,5 giây | 12 lượt trên máy demo; chưa đo với kho 2.000 đoạn |
| Thời gian chờ (NFR-04) | Cắt ở 20 giây | Đạt | Máy chủ giả treo mọi lượt: trả câu dự phòng ở giây 20,0 |
| Số dư khớp Odoo (NFR-05) | 30/30 trường hợp | **Chưa đo** | HTA-84 |
| Trả lời đúng quy chế (NFR-06) | ≥ 85% của 50 câu | **Chưa đo** | HTA-70. Riêng bước tìm: đúng điều khoản ở vị trí đầu 47/50, trong 5 đoạn đầu 50/50 |
| Từ chối khi không có căn cứ (NFR-07) | ≥ 18/20 | 20/20 | DeepSeek thật qua Odoo, 29/12/2026 |
| Phân loại câu hỏi | ≥ 90% | 30/30 | DeepSeek thật, 24/12/2026 |
| Không đọc được dữ liệu người khác (NFR-08) | Không có đường nào | Đạt trên các ca đã viết | 7 ca chéo ba tài khoản, 3 ca tự xưng |
| Không lộ khóa (NFR-09) | Không có khóa trong Git | Đạt | Quét toàn bộ lịch sử: chỉ có chuỗi giả dùng trong test; `.env` chưa từng được commit |
| Người mới dùng được trong 3 phút (NFR-13) | 5 người thử | **Chưa đo** | Chưa có ticket |
| Chi phí mỗi lượt (NFR-19) | ≤ 0,01 USD | **Chưa đo** | Đã ghi số token, chưa quy ra tiền |

## 6. Ba luồng demo

Lời dẫn và câu hỏi cụ thể ở `report/Kich_Ban_Demo_Bao_Ve.md`.

**Luồng 1 — hỏi quy chế có trích dẫn**

![Trợ lý trả lời số ngày nghỉ cưới kèm nguồn](images/demo_01_hoi_quy_che.jpg)

**Luồng 2 — lập đơn có xác nhận:** xem hình ở mục 3.3.

**Luồng 3 — quản lý xem đơn chờ duyệt**

![Trợ lý liệt kê đơn chờ duyệt và nói rõ không duyệt thay](images/demo_03_don_cho_duyet.jpg)

![Quản lý duyệt trên màn hình chuẩn của Odoo, có cảnh báo nhiều người cùng nghỉ](images/demo_04_form_duyet.jpg)

## 7. Hai lỗi mentor tìm ra và cách sửa

| Lỗi trong buổi demo 29/12 | Nguyên nhân | Đã sửa |
|----------------------------|--------------------------------------|----------------------------------|
| Gõ "tôi là" kèm tên một đồng nghiệp thì trợ lý vẫn trả lời như bình thường | Con số là của tài khoản đăng nhập, dữ liệu người kia không lộ, nhưng câu trả lời xưng theo tên được nêu nên gây hiểu nhầm | Nhận ra tên người khác thì từ chối (HTA-72, PR #89) |
| Tạo được đơn nghỉ vào 01/01/2027 | Lịch công ty chưa nạp ngày lễ nên Odoo tính là ngày làm việc, và không có cảnh báo | Tự nạp ngày lễ và chặn đơn trừ phép vào ngày lễ (HTA-65, PR #90) |

![Trợ lý từ chối khi người dùng nêu tên người khác](images/demo_05_tu_choi_ten_nguoi_khac.jpg)

## 8. Hạn chế đã biết

- **Ngày lễ chỉ tự nạp khi công ty để quốc gia Việt Nam hoặc bỏ trống.** Dữ liệu mẫu của Odoo để United States, nên phải đổi quốc gia trước khi demo. Để quốc gia khác thì hệ thống không nạp và không chặn đơn vào ngày lễ chưa nạp; trang cài đặt và log có cảnh báo (PR #93).
- **Quy chế mẫu lệch với lịch hệ thống:** Điều 8.3 ghi Quốc khánh nghỉ 01/9 và 02/9, lịch 2027 trong hệ thống là 02/9 và 03/9.
- **Chưa hỗ trợ** nghỉ nửa ngày, nghỉ theo giờ và tệp PDF.
- **Phụ thuộc DeepSeek.** Khi dịch vụ lỗi, trợ lý thử lại trong 20 giây rồi trả câu dự phòng; nghiệp vụ nghỉ phép gốc vẫn chạy.
- **Tài liệu chưa thống nhất ngưỡng:** SRS ghi NFR-06 là 85%, NFR-07 là 18/20; Testing_Strategy ghi 80% và 95%. Báo cáo này dùng số của SRS.

## 9. Phân công

| Thành viên | Vùng | Phần giải trình khi bảo vệ |
|------------|------------------|------------------------------------------------------------|
| Đức | 01, trưởng nhóm | Khung chat, thẻ xác nhận, câu dự phòng, bản nháp đơn, xem đơn của tôi, nhật ký quản trị |
| Khiêm | 02, nghiệp vụ | Nạp tài liệu quy chế, hỏi đáp có trích dẫn, bộ câu hỏi vàng, số dư phép, tóm tắt cho người duyệt, cảnh báo trên thẻ |
| Đô | 03, kiến trúc | Kiến trúc, model và phân quyền, phân loại câu hỏi, sổ công cụ, tách đoạn và embedding, lọc dữ liệu |
| Hiếu | 04, kiểm thử | Bộ test nền, kiểm thử chéo tài khoản, đường lỗi, bộ đánh giá AI, nút kiểm tra kết nối |
| Tín | 05, triển khai | Docker, CI, khung module, trang cài đặt, xác nhận và rút đơn |

Tiến độ Jira ngày 30/12/2026, không tính Epic: 67/77 ticket, 163/193 điểm.

## 10. Việc còn lại trước bản 1.0

| Việc | Ticket | Người làm |
|--------------------------------------------------|--------------------|--------------------|
| Đối chiếu số dư 30 trường hợp | HTA-84 | Hiếu |
| Chấm 50 câu hỏi vàng, hai người độc lập | HTA-70 | Khiêm |
| Dữ liệu demo và cài trên máy sạch | HTA-33, HTA-34 | Tín |
| Chốt ngưỡng NFR-06, NFR-07 giữa SRS và Testing_Strategy | — | Khiêm, Hiếu |
| Cập nhật chương 5, quay lại video trên bản cuối | HTA-35 | Đức |

## 11. Lịch sử phiên bản

| Phiên bản | Ngày | Người sửa | Nội dung |
|------------|--------------|--------------------|--------------------------------------------|
| 0.9 | 30/12/2026 | Đức (vùng 01) | Bản nháp đầu, số liệu đo trên `main` `1e7d121` |
