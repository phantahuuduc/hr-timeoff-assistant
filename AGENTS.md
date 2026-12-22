# AGENTS.md — hướng dẫn cho tác tử lập trình AI

Tệp này dành cho công cụ lập trình AI (Claude Code, Codex, Cursor…) và cho người mới vào nhóm. Đọc hết trước khi sửa mã. Chủ sở hữu: Tín — vùng 05, Odoo Module, Deployment & Release.

## 1. Dự án

`hr_timeoff_assistant` là module Odoo thêm trợ lý hội thoại tiếng Việt vào nghiệp vụ nghỉ phép (`hr_holidays`): hỏi quy chế có trích dẫn, tra số dư, lập đơn nghỉ có xác nhận, giúp quản lý xem đơn chờ duyệt. Trợ lý **không bao giờ** duyệt, từ chối hay hủy đơn đã duyệt.

Đọc trước khi làm: `docs/requirements/Project_Brief.md`, `docs/research/Odoo_Technical_Research.md` (mục 7: những chỗ Odoo 19 khác bản cũ), `docs/design/SDS_HR_TimeOff_Assistant.md`.

## 2. Phiên bản và công nghệ

| Thành phần | Phiên bản |
|---|---|
| Odoo | 19.0 Community — ảnh `odoo:19.0`. **Không** dùng `odoo:latest` (là 20.0) |
| Python | 3.12 trong ảnh Docker; Odoo 19 chấp nhận 3.10–3.14 |
| PostgreSQL | 16 |
| Kho vector | ChromaDB 1.5.9 (dịch vụ riêng), client `chromadb-client` 1.5.9 |
| AI | OpenAI hoặc Claude qua `services/llm_client.py` (xem `docs/design/Decision_Log.md` DEC-02) |
| Đọc tài liệu | `python-docx` (DOCX). PDF: dùng `odoo.tools.pdf.PdfReader`, **không** `import pypdf` — `requirements.txt` của Odoo 19 chỉ cài `pypdf` khi Python ≥ 3.13, còn ảnh `odoo:19.0` chạy Python 3.12 nên chỉ có `PyPDF2` |

## 3. Kiến trúc và ranh giới

```
Widget OWL ──jsonrpc──► controllers/  ──► services/orchestrator.py
                                              ├─ intent_router.py   (gọi LLM nhỏ)
                                              ├─ rag_service.py     (Chroma + LLM)
                                              └─ tools/*.py         (ORM, quyền người dùng)
                                                       │
                                              Odoo ORM + ACL + record rule
```

- `controllers/` chỉ xác thực, kiểm tra kiểu, gọi `Orchestrator`. Không truy vấn `hr.leave`, không gọi LLM.
- `services/tools/` là nơi duy nhất đọc/ghi dữ liệu nghiệp vụ, luôn dùng `env` của người dùng hiện tại.
- `services/llm_client.py` là nơi duy nhất gọi API AI. Không import SDK AI ở chỗ khác.
- Đầu ra của LLM là dữ liệu **không tin cậy**: luôn kiểm tra JSON Schema trước khi chạy công cụ.

## 4. Cấu trúc kho mã

```
AGENTS.md  README.md  docker-compose.yml  Dockerfile  .env.example
docs/requirements/  docs/business/  docs/research/  docs/design/  docs/planning/  docs/testing/
hr_timeoff_assistant/   (module Odoo)
tools/poc/              (script thử nghiệm, không thuộc module)
```

## 5. Lệnh

```bash
cp .env.example .env                      # điền mật khẩu DB và khóa API, không commit .env
docker compose up -d                      # Odoo tại http://localhost:8069
docker compose run --rm odoo odoo -d hta -i hr_timeoff_assistant --stop-after-init    # cài module
docker compose run --rm odoo odoo -d hta -u hr_timeoff_assistant --stop-after-init    # cập nhật module
docker compose run --rm odoo odoo -d hta_test -i hr_timeoff_assistant --test-enable \
    --test-tags /hr_timeoff_assistant --stop-after-init                               # chạy test
ruff check hr_timeoff_assistant                                                       # kiểm tra mã
```

Dùng `run --rm`, không dùng `exec`: `exec` bỏ qua entrypoint của ảnh Odoo nên không có thông tin kết nối PostgreSQL và báo `connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed` (đã gặp khi dựng thử, POC-15). `run --rm` cũng không chiếm cổng 8069 của container `odoo` đang chạy.

## 6. Quy ước Odoo 19 (đã kiểm chứng — làm sai sẽ hỏng âm thầm)

| Làm | Không làm | Lý do |
|---|---|---|
| `_uniq = models.Constraint('UNIQUE(leave_id)', '…')` | `_sql_constraints = [...]` | Odoo 19 bỏ qua `_sql_constraints`, bảng không có ràng buộc (POC-09) |
| `@http.route(..., type='jsonrpc', auth='user')` | `type='json'` | Lỗi thời từ 19.0 (POC-09) |
| Số dư: `hr.leave.type.get_allocation_data(employee, date)` | Tự cộng trừ `number_of_days` | Bỏ sót cộng dồn, hết hạn (POC-01) |
| Lịch đồng nghiệp: `hr.leave.report.calendar` | Đọc `hr.leave` của người khác | Record rule chặn, kết quả rỗng (POC-10) |
| Đơn mới ở `state = 'confirm'` | Giả định có `draft` | Odoo 19 không có `draft` |
| Rút đơn chờ duyệt: `unlink()` | `_action_user_cancel` trên đơn `confirm` | Odoo ném `ValidationError` (POC-11) |
| Trường mới: `assistant_origin` | `x_assistant_origin` | `x_` dành cho trường thủ công |
| Nhóm quyền mới gắn `privilege_id` (`res.groups.privilege`) | `category_id` trực tiếp trên nhóm | `res.groups` của Odoo 19 có trường `privilege_id` (`res_groups.py` dòng 36); `hr_holidays` dùng cách này |
| `<list>` trong view | `<tree>` | View của `hr_holidays` trên Odoo 19 chỉ dùng `<list>` (5 tệp, không còn `<tree>`) |

Không ghi đè `create`, `write`, `action_approve`, `_action_validate` của `hr.leave`. Khi không chắc một model, trường hay phương thức có tồn tại trong Odoo 19 không, mở mã nguồn nhánh 19.0 để kiểm tra; không đoán.

## 7. Bảo mật

- Không bao giờ ghi khóa API, mật khẩu, token vào mã, tệp này, tài liệu hay commit. Khóa nằm ở `ir.config_parameter` hoặc biến môi trường trong `.env`.
- Không dùng `sudo()` để đọc dữ liệu cá nhân trong công cụ.
- Mọi kết quả công cụ đi qua `sanitize()` trước khi vào prompt; danh sách khóa cấm dùng đúng tên trường Odoo 19 (`identification_id`, `ssnid`, `passport_id`, `bank_account_ids`, `primary_bank_account_id`, `wage`, `private_name`…).
- Công cụ ghi dữ liệu phải có `requires_confirmation = True`.

## 8. Git

- Không commit thẳng lên `main`. Nhánh `feature/HTA-xx-mo-ta-ngan`, `fix/HTA-xx-...`.
- Commit nhỏ, thông điệp tiếng Việt hoặc tiếng Anh, có mã Jira: `HTA-19: gọi get_allocation_data cho get_leave_balance`.
- Pull Request ghi: việc gì, vì sao, cách kiểm tra. CI phải xanh.
- Mỗi thành viên tự commit phần mình làm.

## 9. Dành cho tác tử AI — đọc hết mục này trước khi gõ dòng mã đầu tiên

### 9.1 Ba việc làm trước tiên

1. **Đọc mục 6** của tệp này. Odoo 19 khác các bản cũ ở nhiều chỗ, và mã viết theo thói quen bản cũ sẽ hỏng âm thầm chứ không báo lỗi.
2. **Xác định mình đang làm ticket nào.** Mọi phần việc đều có một ticket `HTA-xx` trên Jira. Không có ticket thì hỏi trưởng nhóm, đừng tự chọn việc.
3. **Đọc Acceptance Criteria của ticket, rồi mở yêu cầu gốc.** Ticket ghi sẵn mã `REQ-xxx-nn`; tra mã đó trong `docs/requirements/SRS_HR_TimeOff_Assistant.md` để biết tiêu chí nghiệm thu đầy đủ, và tra trong `docs/design/SDS_HR_TimeOff_Assistant.md` để biết thiết kế đã chốt.

### 9.2 Quy trình làm một ticket (9 bước, cả người lẫn AI đều theo)

1. Kéo ticket trên Jira sang **In Progress**.
2. Đọc Acceptance Criteria và mã `REQ` tương ứng trong SRS, SDS.
3. Tạo nhánh từ `main` mới nhất: `feature/HTA-xx-mo-ta-ngan`.
4. Viết test theo đúng ca kiểm thử đã ghi trong `docs/testing/Testing_Strategy.md` (cột mã `T-xxx`).
5. Viết mã. Giữ đúng ranh giới tầng ở mục 3.
6. Chạy test và `ruff` ở máy mình (lệnh ở 9.4). Phải xanh mới đi tiếp.
7. Commit nhỏ, thông điệp có mã Jira. Mở Pull Request ghi: việc gì, vì sao, cách kiểm tra — kèm log chạy test.
8. **Người khác review.** Không tự merge Pull Request của chính mình.
9. Merge xong: kéo Jira sang **Done**, lưu log test vào `docs/testing/evidence/`.

### 9.3 Ranh giới không được vượt

- **Không commit thẳng lên `main`.** Luôn đi qua nhánh và Pull Request.
- **Chỉ sửa trong phạm vi ticket.** Không đổi định dạng hàng loạt, không đổi tên biến hay tệp nằm ngoài phạm vi, không "tiện tay dọn dẹp" chỗ khác.
- **Không thêm thư viện mới** khi nhóm chưa đồng ý. Danh sách phiên bản ở mục 2 là chốt.
- **Không ghi đè** `create`, `write`, `action_approve`, `_action_validate` của `hr.leave`.
- **Không dùng `sudo()`** để đọc dữ liệu cá nhân trong lớp công cụ.
- **Không ghi khóa API, mật khẩu, token** vào mã, tài liệu, log hay commit — kể cả trong tệp ví dụ.
- **Trợ lý không bao giờ duyệt, từ chối hay hủy đơn đã duyệt.** Đây là quy tắc nghiệp vụ BR-01, không phải tùy chọn kỹ thuật.
- **Không đoán** một model, trường hay phương thức có tồn tại trong Odoo 19 hay không. Mở mã nguồn nhánh 19.0 để kiểm tra. Đoán sai là nguồn lỗi tốn thời gian nhất của dự án này.

### 9.4 Lệnh phải chạy trước khi báo xong

```bash
# Kiểm tra mã
ruff check hr_timeoff_assistant

# Test thuần Python, không cần Docker
cd hr_timeoff_assistant/services && python -m unittest discover -s leave_rules/tests -t .
cd hr_timeoff_assistant && python -m unittest services.tests.test_date_normalizer services.tests.test_llm_client

# Test trong Odoo (cần Docker). Dùng run --rm, KHÔNG dùng exec — xem lý do ở mục 5
docker compose run --rm odoo odoo -d hta_test -i hr_timeoff_assistant --test-enable \
    --test-tags /hr_timeoff_assistant --stop-after-init
```

Chạy không xanh thì chưa xong. Không được báo hoàn thành kèm câu "test sẽ chạy sau".

**Chạy riêng một phần thay vì chạy lại từ đầu.** Mỗi lớp test trong Odoo có một nhãn riêng, nên lúc sửa một tính năng không phải chờ hết 31 ca. Thay giá trị `--test-tags` bằng một dòng dưới đây:

| Muốn chạy | `--test-tags` | Số ca |
|---|---|---|
| Toàn bộ module | `/hr_timeoff_assistant` | 47 |
| Chỉ phần cài đặt module | `hta_install` | 1 |
| Chỉ bốn model của trợ lý | `hta_models` | 13 |
| Chỉ phân quyền và record rule | `hta_security` | 11 |
| Chỉ trường mở rộng trên `hr.leave` | `hta_leave` | 6 |
| Chỉ endpoint `chat/send`, `chat/history` | `hta_chat` | 13 |
| Chỉ tài nguyên widget (SCSS, JS, template) | `hta_assets` | 3 |
| Một lớp cụ thể | `/hr_timeoff_assistant:TestAssistantModels` | theo lớp |
| Đúng một ca | `/hr_timeoff_assistant:TestAssistantModels.test_draft_defaults` | 1 |

Gắn nhãn mới thì ghi thêm một dòng vào bảng này và vào `docs/testing/Testing_Strategy.md`.

Hai bộ test thuần Python ở trên chạy nhanh hơn hẳn vì không dựng Odoo. Chạy riêng một lớp hoặc một ca:

```bash
cd hr_timeoff_assistant
python -m unittest services.tests.test_llm_client.TestClassify
python -m unittest services.tests.test_llm_client.TestClassify.test_classify_returns_label
```

CI vẫn luôn chạy toàn bộ. Việc chia nhỏ chỉ để rút ngắn vòng lặp lúc đang viết mã ở máy mình — trước khi mở Pull Request thì vẫn phải chạy đủ.

### 9.5 Cách báo cáo khi xong

Nêu đủ ba ý: **đã đổi gì**, **vì sao**, và **điều chưa chắc chắn**. Ý thứ ba quan trọng nhất — nếu có chỗ phải đoán vì tài liệu chưa nói rõ, phải nói ra, đừng im lặng cho qua. Nếu thay đổi làm tài liệu trong `docs/` sai đi, cập nhật tài liệu trong cùng Pull Request đó.

### 9.6 Những lỗi nhóm đã mắc — đừng lặp lại

| Lỗi | Hậu quả | Làm đúng |
|---|---|---|
| Viết tên model theo trí nhớ: `hta.message`, `hta.conversation` | Mọi test chạm model đều văng "model không tồn tại" | Tên thật là `hr.timeoff.assistant.conversation/.message/.draft/.log`. Mở `models/` ra đọc, đừng đoán |
| Viết test cho tính năng chưa ai code, không có cơ chế bỏ qua | CI đỏ ngay từ đầu, không ai phân biệt được lỗi thật với lỗi do chưa làm | Dùng `unittest.skipUnless` kiểm tra model hoặc route có tồn tại không, rồi mới chạy |
| Dùng `_sql_constraints` | Odoo 19 bỏ qua, bảng không có ràng buộc, không báo lỗi gì | `_uniq = models.Constraint('UNIQUE(leave_id)', '…')` |
| Khai `type='json'` cho route | Lỗi thời từ 19.0 | `type='jsonrpc'` |
| `docker compose exec` để chạy test | Mất thông tin kết nối PostgreSQL, báo lỗi socket khó hiểu | `docker compose run --rm` |
| `import pypdf` | Không có trên ảnh `odoo:19.0` (Python 3.12) | `odoo.tools.pdf.PdfReader` |
| Sửa tệp `.md` nhưng quên xuất lại `.docx` | Mentor đọc bản Word, thấy nội dung cũ | Xuất lại bằng pandoc trong cùng Pull Request |

### 9.7 Tài liệu tra cứu theo nhu cầu

| Cần biết | Mở tệp |
|---|---|
| Yêu cầu, tiêu chí nghiệm thu, use case | `docs/requirements/SRS_HR_TimeOff_Assistant.md` |
| Thiết kế tầng, ma trận quyền, lược đồ bảng | `docs/design/SDS_HR_TimeOff_Assistant.md` |
| Vì sao chọn cách này mà không cách kia | `docs/design/Decision_Log.md` |
| Ca kiểm thử và ngưỡng chất lượng | `docs/testing/Testing_Strategy.md` |
| Chỗ Odoo 19 khác bản cũ, kết quả đã thử nghiệm | `docs/research/Odoo_Technical_Research.md`, `docs/research/Feasibility_POC.md` |
| Ai làm ticket nào, sprint nào | `docs/planning/Backlog_Plan.md` |
| Quy tắc nghỉ phép, ngày lễ Việt Nam | `docs/business/rule-ngay-le-va-phep-nam.md` |
