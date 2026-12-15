# MUST HAVE trước khi viết mã — Nhóm Hi5

| | |
|---|---|
| Dự án | HR & Time Off Assistant — module Odoo 19 Community tích hợp AI Chatbot |
| Nhóm | Đức (trưởng nhóm), Khiêm, Đô, Tín, Hiếu |
| Ngày | 12/12/2026 |
| Hạn nộp | Chủ nhật 13/12/2026 |
| Kho mã | github.com/phantahuuduc/hr-timeoff-assistant |
| Bản trình chiếu | `report/MUST_HAVE_Hi5_slides.pdf` và `.pptx` (cùng nội dung) |

Tài liệu này là bản đọc của bộ slide MUST HAVE: danh mục tài liệu bắt buộc theo hướng dẫn D3, trạng thái từng tài liệu, những gì nhóm đã kiểm chứng trên Odoo 19 thật, và việc còn phải làm trước hạn nộp. Mọi chi tiết đều trỏ về tài liệu gốc trong `docs/`.

## 1. Danh mục MUST HAVE và trạng thái

| Mục theo hướng dẫn D3 | Tệp trong repo | Chủ sở hữu | Trạng thái |
|---|---|---|---|
| Yêu cầu chính thức | Đối chiếu ở Project Brief, mục 6 | Khiêm | Đã đối chiếu |
| Project Brief | `docs/requirements/Project_Brief` | Khiêm | Bản 1.0 |
| Business Analysis & Workflow | `docs/business/Business_Analysis` | Khiêm | Bản 1.0 |
| SRS | `docs/requirements/SRS_HR_TimeOff_Assistant` | Khiêm | Bản 1.1, theo Odoo 19 |
| Odoo Technical Research | `docs/research/Odoo_Technical_Research` | Đô | Bản 1.0, có bằng chứng |
| AI & Chatbot Research | `docs/research/AI_Chatbot_Research` | Đô | Bản 1.0 |
| Technical Feasibility & POC | `docs/research/Feasibility_POC` + `evidence/` | Đô | 16 thử nghiệm đã chạy, 2 chưa chạy |
| Solution Architecture | `docs/design/SDS_HR_TimeOff_Assistant` (chương 2, 3, 8, 10) | Đô | Bản 1.1 |
| AI Integration Design | `docs/design/SDS_HR_TimeOff_Assistant` (chương 5, 7, 9) | Đô | Bản 1.1 |
| MVP & Scope | `docs/planning/MVP_Scope` | Khiêm | Bản 1.0 |
| Backlog & Project Plan | `docs/planning/Backlog_Plan` + `backlog.csv` | Đức | 35 việc, buổi 5–19 |
| AGENTS.md | `AGENTS.md` | Tín | Bản 1.0 |
| README & Development Setup | `README.md`, `Dockerfile`, `docker-compose.yml` | Tín | Docker chưa dựng thử |
| Testing Strategy | `docs/testing/Testing_Strategy` | Hiếu | Bản 1.0 |

Theo D3 slide 3, một tài liệu được phép gộp nhiều chủ đề, nên SDS gánh cả Solution Architecture và AI Integration Design. Quyết định thiết kế ghi riêng ở `docs/design/Decision_Log.md`.

## 2. Cách nhóm kiểm chứng

Nhóm không chép tên model, trường hay luật từ AI. Cách làm:

1. Lấy mã nguồn Odoo 19.0 (`odoo/odoo`, commit `ccb6424`, ngày 10/12/2026).
2. Cài `hr_holidays` lên PostgreSQL 16.15 có dữ liệu demo, Python 3.13.18.
3. Tạo người dùng thường (nhân viên, quản lý), thao tác bằng quyền của họ, không dùng quyền quản trị.
4. Mỗi script kết thúc bằng rollback, không để lại dữ liệu; script và kết quả JSON nằm trong `docs/research/evidence/` để ai cũng chạy lại được.

Kết quả: 16 thử nghiệm đã chạy; 11 chỗ trong SRS/SDS bản cũ sai so với Odoo 19 đã được sửa; 2 thử nghiệm chưa chạy được vì cần khóa API và máy có Docker.

## 3. Odoo 19 đã tự làm những gì

| Mã | Thử | Odoo trả về |
|---|---|---|
| POC-01 | Đọc số dư bằng `get_allocation_data()` | Được cấp 5,0 ngày; sau khi duyệt đơn 2 ngày còn 3,0 |
| POC-02 | Nhân viên tự tạo đơn nghỉ | Tạo được, `state = confirm`; Odoo 19 không có trạng thái nháp |
| POC-03 | Nhân viên tự duyệt đơn của mình | `UserError: You cannot approve this leave.` |
| POC-04 | Xin 10 ngày khi còn 3 ngày | `ValidationError`: không đủ phép |
| POC-05 | Xin trùng ngày với đơn đã có | `ValidationError`: đã có đơn chồng lấn |
| POC-06 | Nhân viên B đọc đơn của nhân viên A | `search` ra 0 bản ghi; `read` theo id bị `AccessError` |
| POC-07 | Quản lý xem và duyệt đơn cấp dưới | Thấy 1 đơn chờ, duyệt xong thành `validate` |
| POC-10 | Xem lịch nghỉ đồng nghiệp cùng phòng | Qua `hr.leave.report.calendar` thì thấy, lý do nghỉ bị ẩn |
| POC-11 | Rút / hủy đơn | Đơn chờ duyệt: xóa được; đơn đã duyệt, ngày chưa tới: hủy được |
| POC-16 | Tính số ngày cho bản nháp mà không tạo đơn | `hr.leave.new()`: thứ Sáu → thứ Hai ra 2 ngày, không tạo bản ghi |
| POC-17 | Chạy nguyên hàm `get_leave_balance` trong SDS 1.1 | Cấp 5, chờ duyệt 2, còn 3 — đúng |

Hệ quả thiết kế: trợ lý không viết lại các kiểm tra số dư, trùng ngày, quyền duyệt; công cụ chạy bằng quyền của người hỏi, record rule của Odoo chặn rò dữ liệu.

## 4. Những chỗ bản cũ viết sai so với Odoo 19

Bản nháp V1.0 (trước 10/12/2026) viết theo Odoo 17. Dự án đã chuyển toàn bộ sang **Odoo 19.0** (DEC-01); bảng dưới chỉ ghi lại những gì đã sửa.

| SRS / SDS bản 1.0 viết | Odoo 19 thực tế | Bản 1.1 sửa thành |
|---|---|---|
| Ràng buộc chống tạo đơn trùng bằng `_sql_constraints` | Bị bỏ qua, bảng không có ràng buộc (POC-09) | `models.Constraint` |
| Số dư = cấp phép trừ số **đơn** đã duyệt | Đếm đơn chứ không đếm ngày; bỏ sót đơn chờ duyệt, phép cộng dồn | `get_allocation_data()` (POC-17) |
| SRS ghi tham số `leave_type_id`, SDS ghi `leave_type_name` | Hai tài liệu mâu thuẫn | Thống nhất `leave_type_name` |
| Quản lý trực tiếp thuộc `group_hr_holidays_user` | Nhóm này thấy đơn của cả công ty | Quản lý = `leave_manager_id`, Odoo tự cấp nhóm `responsible` |
| Vòng đời `draft → confirm → validate` | Không có `draft`; có `validate1`, `cancel` | Sửa sơ đồ trạng thái |
| Hủy đơn ở trạng thái `draft` hoặc `confirm` | Đơn `confirm` không "hủy" được | Rút đơn chờ duyệt = xóa (POC-11b) |
| Lịch đồng nghiệp đọc từ `hr.leave` | Record rule chặn, kết quả luôn rỗng | `hr.leave.report.calendar` |
| `requires_allocation = "yes"` | Odoo 19 là `Boolean` | `True` |
| Trường `x_assistant_origin` | Tiền tố `x_` dành cho trường tạo thủ công | `assistant_origin` |
| Khóa nhạy cảm `bank_account_id` | Trường là `bank_account_ids`, `primary_bank_account_id` | Cập nhật bộ lọc |
| Route `type='json'`; ảnh `odoo:17` (đã bỏ), `chromadb/chroma:latest` | `json` đã lỗi thời; `odoo:latest` đang là Odoo 20; Chroma 1.x lưu ở `/data` | `type='jsonrpc'`; `odoo:19.0`; `chromadb/chroma:1.5.9` |

Chi tiết từng điểm kèm số dòng mã nguồn: `docs/research/Odoo_Technical_Research.md`, mục 7.

### Ví dụ: một dòng mã cũ làm mất lớp chống tạo đơn trùng (POC-09)

Bản cũ:

```python
_sql_constraints = [
    ("one_leave_per_draft", "UNIQUE(leave_id)", "..."),
]
```

Bản 1.1:

```python
_one_leave_per_draft = models.Constraint("UNIQUE(leave_id)", "...")
```

Cài thử một module có cả hai kiểu rồi hỏi PostgreSQL: bảng dùng `_sql_constraints` không có ràng buộc nào, log ghi `Model attribute '_sql_constraints' is no longer supported`; bảng dùng `models.Constraint` có `UNIQUE (leave_id)`. Viết kiểu cũ thì module vẫn cài được, nhưng luật BR-09 (một bản nháp chỉ xác nhận một lần) mất lớp chặn cuối. Ca kiểm thử T-SEC-07 kiểm đúng chuyện này.

## 5. Nhà cung cấp AI

| | OpenAI | Claude |
|---|---|---|
| Mô hình trả lời, gọi công cụ | `gpt-6.2-sol` · 2 / 10 USD mỗi triệu token | `claude-sonnet-5-5` · 2 / 10 USD |
| Mô hình phân loại ý định | `gpt-6-luna` · 0,10 / 0,50 USD | `claude-haiku-5-5` · từ 0,10 / 0,50 USD |
| Embedding | Có — `text-embedding-3-small` | Không có — cần thêm nhà cung cấp, thêm khóa |
| Gọi công cụ đúng schema | `strict: true` | `strict: true` |

Đề xuất OpenAI (DEC-02, chờ nhóm chốt): một khóa cho cả trả lời lẫn embedding. Chất lượng tiếng Việt chưa đo; script POC-14 có 20 câu hỏi kèm đáp án, chạy được ngay khi có khóa. Chi phí ước tính khoảng 30–40 USD cho cả nhóm với 3.000 lượt hỏi, theo giả định số token ở AI Research mục 7.1. Giá tra trên trang tài liệu chính thức ngày 10/12/2026.

## 6. PDF tiếng Việt có thể vỡ dấu (POC-13)

Cùng một quy chế mẫu, DOCX trích bằng `python-docx` giữ nguyên chữ; bản PDF xuất từ chính tệp đó, trích bằng `pypdf`, `pdfminer.six`, `PyMuPDF` đều ra chữ vỡ dấu ("Ng i lao đ ng k t hôn…"). Quyết định DEC-04: MVP nhận tài liệu quy chế dạng DOCX; PDF lùi xuống mức Should, bắt buộc qua bước xem trước. Mới thử một tệp PDF nên chưa kết luận mọi PDF đều lỗi.

## 7. MVP và phạm vi

Luồng nhỏ nhất chứng minh sản phẩm chạy: hỏi số dư → nhờ lập đơn → bấm xác nhận → đơn nằm trong Time Off chờ duyệt → quản lý thấy đơn. Song song: hỏi quy chế, nhận câu trả lời có trích dẫn hoặc câu "chưa có căn cứ".

| | Công sức thấp | Công sức cao |
|---|---|---|
| **Giá trị cao** | Làm trước: tra số dư, xem đơn của mình, đơn chờ duyệt, câu dự phòng, phân quyền dựa trên record rule | Chia nhỏ: hỏi đáp có trích dẫn (bản đầu chỉ DOCX), lập đơn qua hội thoại (bản đầu chỉ ngày cụ thể), tóm tắt cho quản lý |
| **Giá trị thấp** | Nếu còn thời gian: câu hỏi gợi ý, nút đánh giá | Loại: báo cáo thống kê nâng cao, ngân sách token theo tháng |

Ngoài phạm vi: duyệt hoặc hủy đơn đã duyệt qua trợ lý, chấm công, tính lương. LangChain đã bỏ (DEC-06) để tránh phụ thuộc lớn không cần thiết. Chi tiết: `docs/planning/MVP_Scope.md`.

## 8. Kế hoạch buổi 5–19

| Buổi | Việc chính | Mốc kiểm tra | Mã việc |
|---|---|---|---|
| 5–6 | Nền móng module | Cài và gỡ được trên Odoo 19; ràng buộc có trong cơ sở dữ liệu; CI chạy | HTA-01 → 08 |
| 7–8 | Khung hội thoại | Gõ câu hỏi trong widget, nhận câu trả lời hoặc câu dự phòng | HTA-09 → 13 |
| 9–10 | Kho tri thức | Hỏi quy chế, nhận câu trả lời có trích dẫn từ DOCX | HTA-14 → 17 |
| 11–13 | Công cụ nghiệp vụ | MVP chạy đầu cuối: số dư → lập đơn → xác nhận → đơn ở Time Off | HTA-18 → 25 |
| 14–15 | Hỗ trợ phê duyệt | Quản lý thấy đơn chờ kèm tóm tắt; lọc dữ liệu nhạy cảm | HTA-26 → 29 |
| 16–17 | Kiểm thử | Chéo tài khoản, chất lượng câu trả lời, đường lỗi | HTA-30 → 32 |
| 18–19 | Đóng gói, bảo vệ | Cài trên máy sạch theo README; demo trực tiếp | HTA-33 → 35 |

Mỗi việc có kết quả mong đợi, ưu tiên, người phụ trách, phụ thuộc. `docs/planning/backlog.csv` nhập thẳng vào Jira dự án HTA.

## 9. Readiness Gate — nhóm tự chấm

| Hạng mục | Tự chấm | Căn cứ |
|---|---|---|
| Product | Đủ tài liệu | Project Brief, đối chiếu từng yêu cầu chính thức |
| Business | Đủ tài liệu | Quy trình hiện tại, luồng ba làn, 9 ngoại lệ; luật ngày lễ Việt Nam và phép năm (BR-13 → BR-15) |
| Requirements | Đủ tài liệu | SRS 1.1 trên Odoo 19, tiêu chí chấp nhận |
| Odoo | Đủ, có bằng chứng | Số dòng mã nguồn và 16 thử nghiệm |
| AI | **Có điều kiện** | Chưa chốt nhà cung cấp; POC-14 cần khóa API |
| Design | Đủ tài liệu | SDS 1.1, Decision Log 12 quyết định |
| Scope | Đủ tài liệu | MVP, ma trận giá trị/công sức, ngoài phạm vi |
| Engineering | **Có điều kiện** | Repo, AGENTS.md, README có; Docker chưa dựng thử |
| Planning & Test | Đủ tài liệu | 35 việc theo buổi, chiến lược kiểm thử |

Đây là nhóm tự chấm. Quyết định Ready / Ready with conditions / Not ready thuộc về mentor.

## 10. Việc còn phải làm trước 13/12

| Việc | Ai | Hạn | Đóng mục |
|---|---|---|---|
| Chốt nhà cung cấp AI (DEC-02) | Cả nhóm | 13/12 | AI |
| Chạy POC-14 với khóa thật, ghi kết quả | Đô | 13/12 | AI |
| Dựng Docker trên máy có Docker (POC-15) | Tín | 13/12 | Engineering |
| Mỗi người đọc tài liệu của mình, tự chạy lại một script kiểm chứng | Cả nhóm | 13/12 | Mọi mục |
| Mỗi người tự commit phần mình nhận | Cả nhóm | 13/12 | Lịch sử Git |
| Nhập `backlog.csv` vào Jira, gán người | Đức | 13/12 | Planning |
| Báo cáo trên Zalo: link repo, danh sách tài liệu, câu hỏi mở | Đức | 13/12 | Nộp bài |

D3 slide 5: mentor có thể hỏi bất kỳ ai về bất kỳ phần nào, và "AI viết" không phải câu trả lời. Việc quan trọng nhất là mỗi người tự đọc, tự chạy lại một thử nghiệm và giải thích được bằng lời của mình.
