---
title: "PHÂN CÔNG CÔNG VIỆC — NHÓM HI5"
---

# **HR & TIME OFF ASSISTANT**

## **Ai làm gì, bắt đầu từ đâu**

| | |
|---|---|
| Ngày | 10/12/2026 |
| Hạn nộp tài liệu | **Chủ nhật 13/12** — mentor duyệt xong mới được bắt đầu code |
| Giai đoạn code | Buổi 5 → 19, kết thúc trước Tết |
| Repo | github.com/phantahuuduc/hr-timeoff-assistant |
| Jira | Dự án HTA |

**Đọc tài liệu này thế nào:** đọc hết phần 1 và 2 để hiểu tổng thể, rồi đọc kỹ phần của riêng mình ở mục 3.

# **1. Sản phẩm nhóm đang làm**

Một **module Odoo cài đặt được**, thêm trợ lý hội thoại tiếng Việt cho nghiệp vụ nghỉ phép. Không phải một chatbot rời.

## **Ba vấn đề cần giải**

| | Vấn đề | Hiện tại |
|---|---|---|
| 1 | **Tri thức phân mảnh** | Quy chế nằm rải rác ở file Word trên ổ chung, email cũ, quy định miệng từng phòng |
| 2 | **HR là nút cổ chai** | Mọi câu hỏi đổ về một bộ phận, phần lớn là câu lặp lại |
| 3 | **Duyệt thiếu bối cảnh** | Quản lý duyệt đơn mà không biết người này đã nghỉ mấy lần, còn bao nhiêu phép, ai cùng phòng nghỉ trùng ngày |

## **Luồng hoạt động**

```
NGƯỜI DÙNG   [1] "Tôi muốn nghỉ phép từ 20 đến 22/12"
                 |
CHATBOT      [2] Hiểu ý định, nhận ra còn thiếu lý do nghỉ
                 |
ODOO         [3] Đọc số dư phép, lịch làm việc, đơn trùng
                 (chỉ trong phạm vi quyền của người hỏi)
                 |
CHATBOT      [4] Lập bản nháp, nêu cảnh báo, XIN XÁC NHẬN
                 |
NGƯỜI DÙNG   [5] Bấm "Xác nhận gửi" hoặc "Hủy"
                 |
ODOO         [6] Tạo đơn thật, chuyển sang chờ duyệt
                 |
CHATBOT      [7] "Đã gửi đơn nghỉ 20–22/12, đang chờ quản lý duyệt"
```

**Nguyên tắc quan trọng nhất:** AI chỉ được **đề nghị**, không được tự tay làm. Mã nguồn phía máy chủ kiểm tra lại, và Odoo quyết định người dùng có quyền hay không. Trợ lý không bao giờ tự duyệt đơn.

## **Hai điều nhóm phải chốt**

Slide 7 của D3 nêu baseline khác với bản nháp đầu tiên (V1.0, trước 10/12/2026) của nhóm. Cả hai điều đã được chốt và áp dụng cho toàn bộ tài liệu, mã nguồn:

| | Bản nháp V1.0 (đã bỏ) | D3 yêu cầu | Nhóm đã chốt |
|---|---|---|---|
| Phiên bản Odoo | Odoo 17 — **không còn dùng** | **Odoo 19 Community** | **Odoo 19.0 Community**, ảnh `odoo:19.0` (DEC-01, 10/12/2026) |
| Nhà cung cấp AI | Google Gemini — **không còn dùng** | **OpenAI hoặc Claude API** | OpenAI qua lớp `LlmClient` (DEC-02, 12/12/2026) |

Mọi nội dung kỹ thuật phía sau phụ thuộc vào hai điều này. Từ bản 1.1, mọi tài liệu, Dockerfile, `docker-compose.yml` và mã nguồn đều viết theo Odoo 19; chữ "Odoo 17" chỉ còn trong các bảng ghi lại chỗ bản nháp V1.0 đã sửa.

# **2. Cách chia việc**

Năm vùng trách nhiệm theo slide 3–4 của D2, nhóm có năm người nên mỗi người nhận một vùng.

| # | Vùng | Người | Tài liệu phải nộp trước 13/12 |
|---|---|---|---|
| 01 | Điều phối & tiến độ | Đức | Kế hoạch theo buổi học, backlog Jira, bảng chủ sở hữu trong README |
| 02 | Nghiệp vụ & sản phẩm | Khiêm | Project Brief, Business Analysis kèm swimlane, ma trận MVP |
| 03 | Kiến trúc | Đô | Odoo Technical Research, Solution Architecture, AI Integration Design |
| 04 | Chất lượng & kiểm thử | Hiếu | Testing Strategy, rà soát tiêu chí chấp nhận trong SRS |
| 05 | Module & triển khai | Tín | AGENTS.md, docker-compose, phần cài đặt trong README |

**Ba điều cần hiểu đúng về cách chia này:**

- Nhận một vùng **không có nghĩa là chỉ làm việc đó**. Mọi người vẫn viết code. Slide D2 ghi rõ: *"Every member remains an AI-first developer."*
- Vùng là **trách nhiệm trả lời**, không phải hàng rào công việc. Mentor hỏi về chất lượng thì gọi người vùng 04, dù cả nhóm cùng test.
- Việc gọi API AI và tích hợp là **việc chung**, ai được giao thì làm.

# **3. Chi tiết từng vùng**

## **Vùng 01 — Điều phối & tiến độ (Đức)**

**Việc của bạn:** giữ bức tranh toàn cảnh. Không phải làm nhiều nhất, mà là luôn biết cả nhóm đang ở đâu, ai kẹt vì gì, còn mấy ngày tới mốc kế tiếp.

**Làm gì**

- Nhập backlog vào Jira, gán người và ngày cho từng việc.
- Họp ngắn đầu buổi: hôm trước làm gì, hôm nay làm gì, đang vướng gì.
- Là đầu mối với mentor, đăng báo cáo lên nhóm Zalo.
- Duyệt Pull Request trước khi merge vào `main`.

**Cần chuẩn bị:** thạo Jira và Git ở mức đọc được lịch sử commit, xem diff, duyệt PR. Nắm tóm tắt mọi tài liệu, vì mentor thường hỏi trưởng nhóm trước.

**Ba việc bắt đầu ngay**

1. Nhập các EPIC và Story từ SRS vào Jira, gán người theo bảng mục 2.
2. Sửa README, thêm bảng tên chủ sở hữu từng tài liệu.
3. Lập lịch 15 buổi (5–19) với mốc bàn giao.

**Mentor sẽ hỏi:** nhóm đang chậm ở đâu và xử lý thế nào? Vì sao chia việc như vậy?

## **Vùng 02 — Nghiệp vụ & sản phẩm (Khiêm)**

**Việc của bạn:** hiểu bài toán rõ hơn cả nhóm. Trước khi ai viết dòng code nào, bạn phải trả lời được: ai khổ vì chuyện gì, khổ ở bước nào, sản phẩm làm bước đó bớt khổ ra sao.

**Làm gì**

- Viết Project Brief: dự án là gì, cho ai, giải quyết vấn đề gì, phạm vi tới đâu.
- Viết Business Analysis: quy trình nghỉ phép hiện tại, các tác nhân, luật nghiệp vụ, điểm nghẽn.
- Vẽ swimlane theo mẫu slide 10 của D3, **có cả nhánh ngoại lệ**.
- Xác định MVP: chức năng nào làm trước, chức năng nào bỏ, ghi lý do.

**Cần chuẩn bị:** hiểu quy trình nghỉ phép thật ngoài đời, không chỉ trong phần mềm. Nên hỏi một người làm nhân sự thật. Biết vẽ sơ đồ bằng draw.io hoặc Excalidraw.

**Ba việc bắt đầu ngay**

1. Viết Project Brief, một trang là đủ.
2. Vẽ swimlane, nhớ thêm ba nhánh hỏng: không tìm thấy dữ liệu, không đủ quyền, người dùng hủy.
3. Lập ma trận MVP: đặt từng chức năng vào bốn ô giá trị và công sức.

**Mentor sẽ hỏi:** vấn đề này có thật không hay nhóm tự nghĩ ra? Bỏ chức năng này thì yêu cầu nào bị hỏng?

## **Vùng 03 — Kiến trúc (Đô)**

**Việc của bạn:** quyết định code nằm ở đâu và vì sao. Ai hỏi "chức năng này viết vào file nào" thì bạn trả lời. Mentor hỏi "sao chọn cách này" cũng bạn trả lời.

**Làm gì**

- Nghiên cứu Odoo: model nào, field nào, phân quyền ra sao — và **có bằng chứng kiểm chứng được**.
- Viết Solution Architecture: hệ thống gồm những phần nào, mỗi phần làm gì.
- Viết AI Integration Design: khi nào gọi mô hình, gửi gì, không gửi gì, lỗi thì sao.
- Ghi lại quyết định kỹ thuật kèm phương án đã loại và lý do.

**Cần chuẩn bị:** đọc được mã nguồn module `hr_holidays` của Odoo — đây là kỹ năng quan trọng nhất của vùng này. Hiểu ORM và cơ chế phân quyền của Odoo.

**Ba việc bắt đầu ngay**

1. Dựng Odoo lên, cài module Time Off, tạo vài đơn nghỉ để xem dữ liệu thật.
2. Mở mã nguồn `hr_holidays`, đối chiếu từng model và field mà tài liệu nhóm đang nhắc tới. Lập bảng ba cột: tên field, có tồn tại không, nguồn kiểm chứng.
3. Làm POC nhỏ: gọi API và nhận về đúng một lệnh gọi hàm. Chỉ cần chứng minh đường đi thông.

**Mentor sẽ hỏi:** field này có thật trong phiên bản Odoo nhóm dùng không, nguồn đâu? Nếu dịch vụ AI chết thì hệ thống ra sao?

**Lưu ý riêng:** slide 12 của D3 ghi *"Do not submit only model names copied from AI"*, và slide 28 xếp "Invented Odoo facts" vào lỗi chất lượng. Tài liệu nhóm hiện liệt kê nhiều model nhưng **chưa ai kiểm chứng trên hệ thống thật**. Đây là rủi ro lớn nhất khi chấm.

## **Vùng 04 — Chất lượng & kiểm thử (Hiếu)**

**Việc của bạn:** hỏi "làm sao biết cái này chạy đúng" **trước khi** cả nhóm bắt tay vào làm. Slide 23 của D3 nói rõ kế hoạch kiểm thử phải có trước, không phải sau.

**Làm gì**

- Viết Testing Strategy: mỗi chức năng được kiểm chứng bằng cách nào.
- Rà tiêu chí chấp nhận trong SRS, loại những tiêu chí không kiểm chứng được.
- Thiết kế kiểm thử chéo tài khoản: người dùng A có đọc được dữ liệu của B không.
- Soạn bộ câu hỏi chuẩn để đo chất lượng trả lời của trợ lý.

**Cần chuẩn bị:** biết viết test case từ một yêu cầu. Biết `odoo.tests` và `unittest.mock` để test chạy được mà không cần internet. Hiểu phân quyền đủ sâu để nghĩ ra cách phá.

**Ba việc bắt đầu ngay**

1. Viết Testing Strategy, một đến hai trang.
2. Rà tiêu chí chấp nhận trong SRS, đánh dấu chỗ còn mơ hồ cho vùng 02 sửa.
3. Cùng vùng 02 soạn bộ câu hỏi: khoảng 20 câu có đáp án đúng, 10 câu không có căn cứ để xem trợ lý có bịa không.

**Mentor sẽ hỏi:** chức năng này chứng minh chạy đúng bằng cách nào? Luật phân quyền kiểm thử ra sao?

## **Vùng 05 — Module & triển khai (Tín)**

**Việc của bạn:** bảo đảm sản phẩm chạy được trên máy người khác, không chỉ máy người viết. Slide 6 của D2 chốt rõ: sản phẩm cuối là **một module cài đặt được**.

**Làm gì**

- Viết và duy trì `__manifest__.py` sao cho module cài được, gỡ được, nâng cấp được.
- Dựng `docker-compose` cho cả nhóm dùng chung.
- Viết AGENTS.md theo mẫu slide 15–16 của D2.
- Viết phần cài đặt trong README sao cho người mới clone về là chạy được.

**Cần chuẩn bị:** thạo Docker. Hiểu cấu trúc một addon Odoo. Nhớ quy tắc: **không bao giờ đưa khóa API vào Git**.

**Ba việc bắt đầu ngay**

1. Dựng `docker-compose` với phiên bản Odoo nhóm chọn, chạy được ở `localhost:8069`.
2. Tạo module rỗng chỉ có `__manifest__.py` và `__init__.py`, cài thử từ menu Apps cho thành công.
3. Viết AGENTS.md, thay hết giá trị mẫu bằng giá trị thật của nhóm.

**Mentor sẽ hỏi:** module này cài trên máy sạch có chạy không? Gỡ module ra thì dữ liệu nghỉ phép có mất không? Khóa API lưu ở đâu?

# **4. Việc chung của cả năm người**

- **Viết code.** Vùng trách nhiệm không thay đổi điều này.
- **Tự commit phần của mình** bằng tài khoản GitHub cá nhân. Slide 4 của D3 yêu cầu đóng góp của từng người phải thấy được trong lịch sử Git. Hiện repo mới có một người đẩy.
- **Đọc và hiểu mọi tài liệu nhóm nộp.** Mentor có quyền hỏi bất kỳ ai về bất kỳ phần nào, và *"The AI wrote it"* không được chấp nhận là câu trả lời.
- **Kiểm chứng lại mọi nội dung do AI sinh ra** trước khi đưa vào tài liệu.

# **5. Lịch ba ngày tới**

Bản nháp của mọi tài liệu bắt buộc đã có trong `docs/`. Việc của từng người không còn là viết từ đầu, mà là **đọc kỹ tài liệu của vùng mình, tự chạy lại phần kiểm chứng, sửa cho đúng ý mình, rồi tự commit**. Mentor có thể hỏi bất kỳ ai về bất kỳ dòng nào, và lịch sử Git phải cho thấy đóng góp của từng người.

| Khi nào | Việc | Ai |
|---|---|---|
| Hôm nay | Chốt nhà cung cấp AI (DEC-02); Odoo 19 đã chốt theo baseline | Cả nhóm |
| 11/12 | Đọc và nhận `Project_Brief`, `Business_Analysis`, `MVP_Scope`, SRS 1.1 | Khiêm (vùng 02) |
| 11/12 | Đọc `Odoo_Technical_Research`, chạy lại một script POC trong `docs/research/evidence/` | Đô (vùng 03) |
| 11/12 | Có khóa API: chạy `tools/poc/poc14_tool_calling.py`, ghi kết quả vào `Feasibility_POC.md` | Đô (vùng 03) |
| 12/12 | Đọc và nhận `Testing_Strategy`; đối chiếu mã test với tiêu chí chấp nhận trong SRS | Hiếu (vùng 04) |
| 12/12 | Đọc và nhận `AGENTS.md`, `Dockerfile`, `docker-compose.yml`; nếu có Docker thì dựng thử (POC-15) | Tín (vùng 05) |
| 12/12 | Nhập `backlog.csv` vào Jira, gán người | Đức (vùng 01) |
| 13/12 | Mỗi người tự commit phần của mình | Cả nhóm |
| 13/12 | Rà soát lần cuối, báo cáo mentor trên Zalo: link repo, danh sách tài liệu, câu hỏi mở | Đức (vùng 01) |
