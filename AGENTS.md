# AGENTS.md — hướng dẫn cho tác tử lập trình AI của nhóm Hi5

Tệp này là bản hướng dẫn chung cho **mọi công cụ lập trình AI** mà thành viên dùng trong repo này: Claude Code, Codex, Cursor, GitHub Copilot, Gemini… Người mới vào nhóm cũng đọc tệp này trước. AI phải đọc hết tệp trước khi sửa mã hay tài liệu.

| | |
|---|---|
| Chủ sở hữu | Đô — vùng 03, Architecture. Sửa tệp này phải qua PR, Đô review |
| Phiên bản | 2.30 — 31/12/2026 (lịch sử ở mục 12) |
| Tệp con | `docs/AGENTS.md`: quy tắc riêng khi sửa tài liệu trong `docs/` |
| Claude Code | Đọc `CLAUDE.md`. Tệp đó chỉ nạp lại tệp này (`@AGENTS.md`), nên không cần chép nội dung |

**Thứ tự ưu tiên khi chỉ dẫn mâu thuẫn:**
1. Yêu cầu trực tiếp của người đang làm việc với AI.
2. `AGENTS.md` gần tệp đang sửa nhất. Ví dụ khi sửa tài liệu thì `docs/AGENTS.md` thắng.
3. Tệp này.

## 1. Dự án và bốn nguyên tắc không được phá

`hr_timeoff_assistant` là module Odoo 19 thêm trợ lý hội thoại tiếng Việt vào nghiệp vụ nghỉ phép (`hr_holidays`). Trợ lý làm được bốn việc:
- trả lời quy chế, có trích dẫn nguồn;
- tra số dư phép;
- lập đơn nghỉ, có bước xác nhận;
- giúp quản lý xem các đơn đang chờ duyệt.

Bốn nguyên tắc dưới đây là **bất biến**. Mã hay tài liệu nào làm trái một trong bốn nguyên tắc đều là lỗi, kể cả khi người yêu cầu không nhắc tới:

1. **AI không duyệt, không từ chối, không hủy đơn đã duyệt** (BR-01). Không có công cụ nào gọi `action_approve`, `action_refuse`, `_action_validate`.
2. **AI chỉ đề xuất; con người bấm thì server mới ghi** (BR-02). Khuôn cho mọi thao tác ghi `hr.leave` gồm bốn bước:
   1. Mô hình đề xuất.
   2. Giao diện hiện thẻ xác nhận.
   3. Người dùng bấm.
   4. Endpoint `chat/confirm` (tạo đơn) hoặc `chat/withdraw` (rút đơn) ghi dữ liệu bằng quyền người dùng.

   Mô hình không được gọi trực tiếp công cụ ghi nào (SDS 5.4.2).
3. **Odoo là nguồn sự thật duy nhất.** Không tạo bảng song song lưu số dư hay bản sao đơn nghỉ. Số liệu lấy từ API của Odoo, không tự cộng trừ.
4. **Không có căn cứ thì nói không có** (BR-04, BR-05). Câu trả lời về quy chế phải neo vào một đoạn tài liệu. Nếu kết quả truy hồi dưới ngưỡng, trợ lý từ chối, không đoán.

## 2. Phiên bản và công nghệ

| Thành phần | Phiên bản |
|---|---|
| Odoo | 19.0 Community, ảnh `odoo:19.0`. **Không** dùng `odoo:latest` (đó là 20.0) |
| Python | 3.12 trong ảnh Docker; Odoo 19 chấp nhận 3.10–3.14 |
| PostgreSQL | 16 |
| Kho vector | ChromaDB 1.5.9 (dịch vụ riêng), client `chromadb-client` 1.5.9 |
| AI | OpenAI hoặc Claude, chỉ qua cổng `services/ports/llm.py` (DEC-02) |
| Đọc tài liệu | `python-docx` (DOCX). PDF: dùng `odoo.tools.pdf.PdfReader`, **không** `import pypdf` — `requirements.txt` của Odoo 19 chỉ cài `pypdf` khi Python ≥ 3.13, còn ảnh `odoo:19.0` chạy Python 3.12 nên chỉ có `PyPDF2` |
| Kiểm tra mã | `ruff` (cài bằng `pip install ruff` nếu máy chưa có) |

## 3. Kiến trúc và ranh giới

Module theo **kiến trúc hexagonal** (DEC-14). Một luật duy nhất: **lõi không được biết thế giới bên ngoài**. Trước khi viết mã trong `services/`, đọc `docs/design/Huong_Dan_Hexagonal.md` mục 1–4.

```
Widget OWL ──jsonrpc──► controllers/ ──► services/bootstrap.py   (lắp cổng với cài đặt)
                                               │
                                               ▼
                       services/application/ ──► services/domain/
                         các bước, công cụ          luật nghiệp vụ
                                               │
                                               ▼
                       services/ports/        lõi cần gì từ bên ngoài
                                               ▲
                       services/adapters/ ────┘ ──► Odoo ORM, OpenAI, Claude, ChromaDB
```

| Tầng | Được import | Đặt gì ở đây |
|---|---|---|
| `domain/` | Chỉ `domain` | Luật nghiệp vụ, Python thuần: `leave_rules/`, `date_normalizer.py`, `leave_request.py`, `tool_schema.py` |
| `ports/` | `domain` | Lớp trừu tượng: `LlmClient`, `Session`, `LeavePort`, `ConversationStore`, `CallLog` |
| `application/` | `ports`, `domain` | `ChatService`, `Orchestrator`, `ToolLoop`, `ToolRegistry`, công cụ ở `tools/` |
| `adapters/` | `ports`, `domain` | Mọi câu lệnh ORM của trợ lý, SDK của nhà cung cấp AI, ChromaDB, bản giả |

Quy tắc ranh giới. Vi phạm bất kỳ dòng nào là lỗi kiến trúc, reviewer sẽ trả PR. `services/tests/test_architecture.py` tự chặn phần lớn; test đỏ thì sửa mã, không sửa test:

- **Lõi (`domain`, `ports`, `application`)** không `import odoo`, không nhận `env`, không `sudo()`. Cần dữ liệu mới thì thêm phương thức vào cổng và cài đặt ở `adapters/`.
- **Công cụ** nhận `ctx` (`ToolContext`), không nhận `env`. Đây là nơi duy nhất mô hình dùng để đọc dữ liệu nghiệp vụ.
- **`adapters/`** luôn dùng `env` của người dùng hiện tại, không `sudo()`, trừ `odoo_call_log.py` ghi nhật ký. Không cổng nào nhận `employee_id` hay `user_id`.
- **SDK `openai`, `anthropic`, `chromadb`** chỉ import trong `adapters/`. Test dùng `FakeLlmClient`.
- **`controllers/`** chỉ xác thực, kiểm tra kiểu dữ liệu rồi gọi ca sử dụng qua `bootstrap`. Không truy vấn `hr.leave`, không gọi LLM. Chỉ `chat/confirm` và `chat/withdraw` dẫn tới lệnh ghi `hr.leave`, và chỉ khi người dùng đã bấm nút.
- **`models/`, `controllers/`, `security/`, `views/`, `static/`** giữ ở gốc module vì Odoo bắt buộc. Không chuyển vào `services/`.
- **Đầu ra của LLM là dữ liệu không tin cậy.** Luôn kiểm tra theo JSON Schema trước khi chạy công cụ. Tên công cụ không có trong danh sách cho phép thì từ chối (`TOOL_NOT_ALLOWED`).

Thiết kế đầy đủ ở SDS chương 2–5 và 7. Tìm tệp theo tên cũ: SDS 2.1.4.

## 4. Làm việc dựa vào đâu

Đừng đoán. Mỗi câu hỏi dưới đây có một nơi trả lời:

| Cần biết | Đọc ở đâu |
|---|---|
| Ticket này phải làm gì, khi nào là xong | Ticket Jira HTA-xx (mục *Acceptance Criteria*) và `docs/planning/Backlog_Plan.md` |
| Người dùng cần gì (cái gì) | `docs/requirements/SRS_HR_TimeOff_Assistant.md`: mã `REQ-…`, `UC-…`, `BR-…` |
| Làm như thế nào (model, trường, endpoint, quyền) | `docs/design/SDS_HR_TimeOff_Assistant.md` |
| Đặt mã ở tầng nào, thêm công cụ ra sao | `docs/design/Huong_Dan_Hexagonal.md` |
| Vì sao chọn cách này, điều gì đã chốt | `docs/design/Decision_Log.md`: mã `DEC-…` |
| Odoo 19 thực sự cho phép gì | `docs/research/Odoo_Technical_Research.md` mục 7, `docs/research/Feasibility_POC.md`: mã `POC-…` |
| Phải kiểm thử ca nào | `docs/testing/Testing_Strategy.md`: mã `T-…` |
| Nghiệp vụ, luật phép năm, ngày lễ Việt Nam | `docs/business/` |

**Chuỗi truy vết.** Mỗi thay đổi phải nối được cả chuỗi **HTA-xx → REQ-… → mục SDS → T-…**. Ghi chuỗi này trong docstring đầu tệp và trong mô tả PR. Ví dụ docstring đầu `models/assistant_draft.py`: `"""Bản nháp đơn nghỉ chờ người dùng xác nhận (HTA-04, SDS 3.3.4, 4.6)."""`.

**Khi tài liệu mâu thuẫn với nhau hoặc với mã:** **dừng lại và báo** cho người đang làm việc, chỉ rõ hai chỗ mâu thuẫn. Không tự chọn một bên rồi code tiếp. Hai thứ được tin trước:
- mã nguồn Odoo 19 (nhánh 19.0), cho câu hỏi "Odoo có làm được không";
- `Decision_Log.md`, cho câu hỏi "nhóm đã chốt gì".

## 5. Lệnh

```bash
cp .env.example .env                      # điền mật khẩu DB và khóa API; KHÔNG commit .env
docker compose up -d                      # Odoo tại http://localhost:8069
docker compose run --rm odoo odoo -d hta -i hr_timeoff_assistant --stop-after-init   # cài module
docker compose run --rm odoo odoo -d hta -u hr_timeoff_assistant --stop-after-init   # cập nhật sau khi sửa mã
ruff check hr_timeoff_assistant                                                      # kiểm tra mã
python tools/run_tests.py                                                            # chạy đủ kiểm tra như CI (mục 9.4)
```

Lệnh chạy test (toàn bộ hoặc theo từng phần) ở mục 9.4.

- **Dùng `run --rm`, không dùng `exec`.** `exec` bỏ qua entrypoint của ảnh Odoo nên không có thông tin kết nối PostgreSQL, và Odoo báo lỗi `connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed` (POC-15). `run --rm` cũng không chiếm cổng 8069 của container `odoo` đang chạy.
- Chỉ dùng cơ sở dữ liệu thử có tên bắt đầu bằng `hta` (`hta`, `hta_test`, `hta_demo`…). Không đụng cơ sở dữ liệu cá nhân của thành viên.

## 6. Quy ước mã

### 6.1. Odoo 19 (đã kiểm chứng, làm sai sẽ hỏng âm thầm)

| Làm | Không làm | Lý do |
|---|---|---|
| `_uniq = models.Constraint('UNIQUE(leave_id)', '…')` | `_sql_constraints = [...]` | Odoo 19 bỏ qua `_sql_constraints`, bảng không có ràng buộc (POC-09) |
| `@http.route(..., type='jsonrpc', auth='user')` | `type='json'` | Lỗi thời từ 19.0 (POC-09) |
| Số dư: `hr.leave.type.get_allocation_data(employee, date)` | Tự cộng trừ `number_of_days` | Bỏ sót cộng dồn, hết hạn (POC-01) |
| Số ngày nghỉ: `hr.leave.new({...}).number_of_days` | Tự trừ cuối tuần, ngày lễ | Phụ thuộc lịch làm việc và nửa ngày (POC-16) |
| Lịch đồng nghiệp: `hr.leave.report.calendar` | Đọc `hr.leave` của người khác | Record rule chặn, kết quả rỗng (POC-10) |
| Đơn mới ở `state = 'confirm'` | Giả định có `draft` | Odoo 19 không có `draft` |
| Rút đơn chờ duyệt: `unlink()` | `_action_user_cancel` trên đơn `confirm` | Odoo ném `ValidationError` (POC-11) |
| Trường mới: `assistant_origin` | `x_assistant_origin` | Tiền tố `x_` dành cho trường tạo bằng tay |
| Nhóm quyền mới gắn `privilege_id` (`res.groups.privilege`) | `category_id` trực tiếp trên nhóm | Cách `hr_holidays` 19 dùng |
| `<list>` trong view | `<tree>` | View Odoo 19 chỉ dùng `<list>` |

- Không ghi đè `create`, `write`, `action_approve`, `_action_validate` của `hr.leave`. Cần làm thêm việc khi có đơn mới thì nối vào `activity_update()` ở `models/hr_leave.py`, gọi `super()` trước (DEC-19).
- Không chắc một model, trường hay phương thức có tồn tại trong Odoo 19 không thì mở mã nguồn nhánh 19.0 để kiểm tra. Không đoán, không dựa vào ví dụ của Odoo 16 hay 17.

### 6.2. Cách viết

- **Tên trong mã** (biến, hàm, lớp, model): tiếng Anh.
- **Chuỗi hiển thị cho người dùng** (`string=`, thông báo lỗi, câu trả lời của trợ lý): tiếng Việt có dấu.
- **Comment:** tiếng Việt, chỉ giải thích *vì sao*, không lặp lại *làm gì*.
- Mỗi tệp mới mở đầu bằng docstring nêu: tệp làm gì, mã HTA, mục SDS (xem ví dụ ở mục 4).
- Lỗi trả cho người dùng là câu tiếng Việt kèm mã lỗi trong SDS 7.3. Không bao giờ để lộ traceback hay tên model.
- Không thêm thư viện mới khi nhóm chưa đồng ý. Thư viện mới phải được thêm vào `Dockerfile` (vùng 05, Tín) trong cùng PR.

## 7. Bảo mật

- **Không bao giờ** ghi khóa API, mật khẩu hay token vào mã, tài liệu, comment, thông điệp commit hay tệp này. Khóa nằm trong `.env` (biến môi trường) hoặc trong `ir.config_parameter`. Script chỉ đọc biến môi trường, không tự mở tệp `.env`.
- Trước mỗi commit, chạy `git diff --cached` và xác nhận không có chuỗi bắt đầu bằng `sk-`.
- Chỉ `git add` đúng các tệp mình sửa. **Không dùng `git add .`** hay `git add -A`.
- Không dùng `sudo()` để đọc dữ liệu cá nhân. Không dùng `sudo()` để lách record rule.
- Mọi kết quả công cụ đi qua `sanitize()` trước khi vào prompt. Danh sách khóa cấm dùng đúng tên trường Odoo 19: `identification_id`, `ssnid`, `passport_id`, `bank_account_ids`, `primary_bank_account_id`, `wage`, `private_name`… Công cụ trả tên người thì đặt dưới khóa `employee_name`: bộ lọc không nhận ra tên người nằm dưới một khóa lạ (SDS 5.5). Cần hiện tên cho người hỏi thì khai `direct_answer=True` và tự soạn `answer`, để kết quả không tới mô hình (DEC-16).
- Danh tính lấy từ tài khoản đang đăng nhập, không lấy từ lời người dùng. Công cụ mới mặc định không chạy khi câu hỏi nói về đồng nghiệp. Công cụ về cả phòng hay cả công ty mới khai `about_others=True`, và phải thêm vào danh sách ở `test_about_others.py` (SDS 5.4.3).
- Nhật ký không lưu nguyên văn câu hỏi của người dùng (BR-11). Gọi `CallLog.record` thì chỉ truyền mã bản ghi, ngày và lựa chọn có sẵn, không truyền lý do nghỉ hay họ tên. Trong lúc xử lý câu hỏi, ghi lỗi bằng `describe_error(exc)`, không dùng `_logger.exception` (SDS 8.2.2).
- Quyền của 4 model trợ lý theo đúng SDS 8.1 và `security/ir.model.access.csv`. Không nhóm nào có quyền xóa nhật ký.

## 8. Git và Pull Request

- **Nhánh:** không commit thẳng lên `main`. Đặt tên `feature/HTA-xx-mo-ta-ngan`, `fix/HTA-xx-...`, `docs/...`.
- **Một ticket, một PR.** Không gộp hai mã HTA vào một PR.
- **Commit:** nhỏ, mỗi commit một ý. Mỗi thành viên tự commit phần mình làm. Commit do AI hỗ trợ thì giữ dòng `Co-Authored-By` mà công cụ tự thêm.
- **Thông điệp commit phải nói commit đó làm gì** (góp ý mentor 22/12/2026, HTA-60). Áp dụng cho mọi commit đẩy lên, kể cả commit gộp `main` và commit merge PR:

  | Loại commit | Dòng đầu | Thân commit |
  |---|---|---|
  | Commit thường | `HTA-xx: <động từ> <cái gì>`, ví dụ `HTA-19: gọi get_allocation_data cho get_leave_balance`. Chỉ sửa tài liệu: `docs: …` | Khi đổi hơn một chỗ: gạch đầu dòng đổi gì, vì sao |
  | Gộp `main` vào nhánh | `HTA-xx: gộp main vào nhánh <tên việc>` | **Bắt buộc**: xung đột ở tệp nào, giữ phần nào, đã chạy lại test gì |
  | Merge PR vào `main` (Đức) | Chọn *Squash and merge*, sửa tiêu đề thành `HTA-xx: <việc PR làm> (#số PR)` | 2–5 dòng tóm tắt thay đổi và người soạn, người review. Không để danh sách commit con |

  Không dùng câu mặc định của git (`Merge branch 'main' into …`) hay câu chung chung (`update`, `fix`, `sửa lỗi`). Hook `tools/git-hooks/commit-msg` kiểm tra các điều trên khi commit; bật một lần bằng `python tools/run_tests.py --setup` hoặc `git config core.hooksPath tools/git-hooks`. Sửa thông điệp commit chưa đẩy bằng `git commit --amend`.
- **Mô tả PR** có đủ năm phần:
  1. Mục đích, kèm chuỗi HTA → REQ → SDS.
  2. Thay đổi theo từng tệp.
  3. Cách kiểm tra: lệnh đã chạy và kết quả.
  4. Bằng chứng: log test lưu ở `docs/testing/evidence/HTA-xx_ket_qua_test.txt`.
  5. Tài liệu và lưu ý: tài liệu đã cập nhật; điều chưa chắc chắn; ảnh hưởng tới việc của ai; PR nào phải merge trước.
- **Gắn reviewer theo vùng.** Mỗi PR cần ít nhất một người ngoài người làm review và bấm *Approve* trên GitHub trước khi merge:

  | PR chạm vào | Gắn reviewer |
  |---|---|
  | `models/`, `services/`, `controllers/`, SDS, `AGENTS.md` | Đô (vùng 03) |
  | SRS, luật nghiệp vụ, câu chữ cho người dùng | Khiêm (vùng 02) |
  | Thêm hoặc sửa test, Testing_Strategy | Đức (vùng 01, kiêm 04). PR của Đức thì gắn Đô |
  | `Dockerfile`, `docker-compose.yml`, `.github/workflows/` | Tín (vùng 05) |

  PR chạm nhiều vùng thì gắn đủ các chủ vùng. PR của chính chủ vùng thì gắn Đức hoặc một thành viên khác.
- **Không tự merge PR của mình.** Đức (vùng 01) merge, khi đã có người duyệt và CI xanh.
- **Xung đột với `main`:** gộp `main` mới nhất vào nhánh của mình, giữ phần của cả hai bên, chạy lại test rồi push. Tệp `.docx` thì không gộp tay mà xuất lại từ `.md`.
- **Jira:** bắt đầu làm thì chuyển ticket sang *In Progress*; PR được merge thì chuyển sang *Done*.
- Quy trình đầy đủ từ lúc nhận ticket tới Done: `docs/planning/Quy_Trinh_Development.md` (HTA-55).

## 9. Quy trình làm việc — đọc hết mục này trước khi gõ dòng mã đầu tiên

### 9.1 Ba việc làm trước tiên

1. **Đọc mục 6** của tệp này. Odoo 19 khác các bản cũ ở nhiều chỗ, và mã viết theo thói quen bản cũ sẽ hỏng âm thầm chứ không báo lỗi.
2. **Xác định mình đang làm ticket nào.** Mọi phần việc đều có một ticket `HTA-xx` trên Jira. Không có ticket thì hỏi trưởng nhóm, đừng tự chọn việc.
3. **Đọc Acceptance Criteria của ticket, rồi lần theo chuỗi truy vết ở mục 4.** Ticket ghi sẵn mã `REQ-xxx-nn`; tra mã đó trong `docs/requirements/SRS_HR_TimeOff_Assistant.md` để biết tiêu chí nghiệm thu đầy đủ, và tra trong `docs/design/SDS_HR_TimeOff_Assistant.md` để biết thiết kế đã chốt.

### 9.2 Quy trình làm một ticket (9 bước, cả người lẫn AI đều theo)

1. Kiểm tra ticket đã sẵn sàng: có Acceptance Criteria đo được, có mã `REQ`, task ghi ở mục *Phụ thuộc* đã xong hoặc đã thống nhất cách làm song song. Đủ thì kéo ticket trên Jira sang **In Progress**; thiếu thì hỏi Đức.
2. Đọc Acceptance Criteria và mã `REQ` tương ứng trong SRS, SDS. **AI:** nêu kế hoạch ngắn cho người đang làm việc (sửa tệp nào, cách làm, ca test nào) rồi mới sửa; Acceptance Criteria mơ hồ hoặc tài liệu mâu thuẫn thì hỏi lại.
3. Tạo nhánh từ `main` mới nhất: `feature/HTA-xx-mo-ta-ngan`.
4. Viết test theo đúng ca kiểm thử đã ghi trong `docs/testing/Testing_Strategy.md` (cột mã `T-xxx`).
5. Viết mã. Giữ đúng ranh giới tầng ở mục 3.
6. Chạy test và `ruff` ở máy mình (lệnh ở 9.4). Phải xanh mới đi tiếp. Lưu log vào `docs/testing/evidence/HTA-xx_ket_qua_test.txt` để đưa vào cùng PR.
7. Commit nhỏ, thông điệp có mã Jira. Mở Pull Request đủ năm phần và gắn reviewer theo vùng (mục 8).
8. **Người khác review.** Reviewer yêu cầu sửa thì sửa tiếp trên cùng nhánh, không mở PR mới. Không tự merge Pull Request của chính mình.
9. Merge xong: kéo Jira sang **Done** và báo cho người đang chờ task này.

### 9.3 Ranh giới không được vượt

- **Không commit thẳng lên `main`.** Luôn đi qua nhánh và Pull Request.
- **Chỉ sửa trong phạm vi ticket.** Không đổi định dạng hàng loạt, không đổi tên biến hay tệp nằm ngoài phạm vi, không "tiện tay dọn dẹp" chỗ khác.
- **Không thêm thư viện mới** khi nhóm chưa đồng ý. Danh sách phiên bản ở mục 2 là chốt.
- **Không ghi đè** `create`, `write`, `action_approve`, `_action_validate` của `hr.leave`.
- **Không dùng `sudo()`** để đọc dữ liệu cá nhân trong lớp công cụ.
- **Không ghi khóa API, mật khẩu, token** vào mã, tài liệu, log hay commit — kể cả trong tệp ví dụ.
- **Trợ lý không bao giờ duyệt, từ chối hay hủy đơn đã duyệt.** Đây là quy tắc nghiệp vụ BR-01, không phải tùy chọn kỹ thuật.
- **Không đoán** một model, trường hay phương thức có tồn tại trong Odoo 19 hay không. Mở mã nguồn nhánh 19.0 để kiểm tra. Đoán sai là nguồn lỗi tốn thời gian nhất của dự án này.

**Hỏi người đang làm việc trước khi:**

- Thêm thư viện hay dịch vụ mới (thư viện mới phải vào `Dockerfile` trong cùng PR).
- Đổi model, trường hay ACL đã merge; đổi thiết kế trong SDS hay quyết định trong Decision_Log.
- Sửa tệp ngoài phạm vi ticket; di chuyển, đổi tên thư mục hay tệp.
- Xóa hoặc viết lại test đang có.
- Sửa `AGENTS.md`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/`.

**Không bao giờ** (bổ sung cho danh sách trên): để mô hình ghi `hr.leave` khi người dùng chưa bấm xác nhận; dùng `git add .`; force push lên nhánh chung; dùng ảnh `odoo:latest`; đụng cơ sở dữ liệu không phải `hta*`.

### 9.4 Lệnh phải chạy trước khi báo xong

**Cách nhanh, máy nào cũng chạy được** (HTA-60): `tools/run_tests.py` chạy đủ ba phần như CI — `ruff`, test thuần Python, test trong Odoo — rồi báo số ca đạt. Chỉ cần Python 3.10 trở lên (nhóm dùng 3.12) và Docker Desktop cho phần Odoo.

| Máy | Lần đầu | Các lần sau |
|---|---|---|
| Windows | `tools\run_tests.cmd --setup` (hoặc bấm đúp `tools\run_tests.cmd` sau khi đã setup) | Bấm đúp `tools\run_tests.cmd` |
| macOS, Linux | `sh tools/run_tests.sh --setup` | `sh tools/run_tests.sh` |

Thêm `--fast` để bỏ phần Odoo khi chưa mở Docker, `--tags hta_audit` để chỉ chạy một nhóm. Script ghi `run_tests.log` ở thư mục gốc (không commit); chép phần cần vào `docs/testing/evidence/HTA-xx_ket_qua_test.txt`. Script báo lỗi nếu Odoo chạy 0 ca, kể cả khi Odoo báo thành công.

Lệnh gốc, khi muốn chạy tay từng phần:

```bash
# Kiểm tra mã
ruff check hr_timeoff_assistant

# Test thuần Python, không cần Docker
cd hr_timeoff_assistant/services/domain && python -m unittest discover -s leave_rules/tests -t .
cd hr_timeoff_assistant && python -m unittest discover -s services/tests -t .   # gồm cả test kiến trúc, giống CI

# Test trong Odoo (cần Docker). Dùng run --rm, KHÔNG dùng exec — xem lý do ở mục 5
docker compose run --rm odoo odoo -d hta_test -i hr_timeoff_assistant --test-enable \
    --test-tags /hr_timeoff_assistant --stop-after-init
```

Chạy không xanh thì chưa xong. Không được báo hoàn thành kèm câu "test sẽ chạy sau".

Test cần một ngày trong tương lai thì dùng `future_monday()` ở `tests/common.py`. Hàm này bỏ qua tuần có ngày lễ, vì đơn vào ngày lễ bị từ chối (DEC-20).

**Chạy riêng một phần thay vì chạy lại từ đầu.** Mỗi lớp test trong Odoo có một nhãn riêng, nên lúc sửa một tính năng không phải chờ hết 412 ca. Thay giá trị `--test-tags` bằng một dòng dưới đây:

| Muốn chạy | `--test-tags` | Số ca |
|---|---|---|
| Toàn bộ module | `/hr_timeoff_assistant` | 412 |
| Chỉ phần cài đặt module | `hta_install` | 1 |
| Chỉ bốn model của trợ lý | `hta_models` | 13 |
| Chỉ phân quyền và record rule | `hta_security` | 11 |
| Chỉ trường mở rộng trên `hr.leave` | `hta_leave` | 6 |
| Chỉ endpoint `chat/send`, `chat/history` | `hta_chat` | 25 |
| Chỉ tài nguyên widget (SCSS, JS, template) | `hta_assets` | 3 |
| Chỉ thẻ xác nhận (cần Chrome, CI tự bỏ qua) | `hta_card` | 5 |
| Chỉ quy đổi số ngày nghỉ (`OdooLeave.duration`) | `hta_leave_calc` | 20 |
| Chỉ nhật ký quản trị đọc hội thoại | `hta_audit` | 22 |
| Chỉ chặn tự xưng là người khác | `hta_identity` | 3 |
| Chỉ sổ công cụ và vòng gọi | `hta_tools` | 7 |
| Chỉ cổng số dư phép | `hta_leave_port` | 1 |
| Chỉ công cụ tra số dư phép | `hta_leave_balance` | 5 |
| Chỉ công cụ tra loại phép và ngày lễ | `hta_info_tools` | 10 |
| Chỉ nạp ngày lễ Việt Nam và chặn đơn vào ngày lễ | `hta_vn_holidays` | 20 |
| Chỉ kiểm tra trùng lịch | `hta_leave_conflict` | 11 |
| Chỉ lịch nghỉ của đồng nghiệp | `hta_team_absences` | 6 |
| Chỉ công cụ xem đơn của tôi | `hta_my_requests` | 4 |
| Chỉ đơn chờ người hỏi duyệt | `hta_approvals` | 9 |
| Chỉ tóm tắt ngữ cảnh 4 chỉ số trên chatter | `hta_approval_summary` | 6 |
| Chỉ cảnh báo nhiều người cùng phòng nghỉ | `hta_team_warning` | 17 |
| Chỉ lọc dữ liệu gửi ra ngoài | `hta_privacy` | 8 |
| Chỉ nhật ký không chứa định danh | `hta_log_privacy` | 5 |
| Chỉ màn hình nhật ký | `hta_log_views` | 13 |
| Chỉ trang cài đặt | `hta_settings` | 29 |
| Chỉ trợ lý theo cấu hình mới nhất của nhân sự | `hta_configuration` | 9 |
| Chỉ tài liệu quy chế DOCX | `hta_documents` | 23 |
| Chỉ kho tri thức (cần dịch vụ `chroma`) | `hta_knowledge` | 20 |
| Chỉ hỏi đáp quy chế có trích dẫn và ngưỡng RAG | `hta_rag` | 6 |
| Chỉ bộ kiểm thử vùng 04 | chưa có nhãn riêng, chọn theo lớp như dòng dưới | 31 |
| Chỉ kiểm thử đường lỗi (khóa sai, timeout, tắt Chroma) | `hta_error_paths` | 5 |
| Chỉ bản nháp đơn nghỉ | `hta_draft` | 8 |
| Chỉ xác nhận và hủy bản nháp | `hta_confirm` | 22 |
| Chỉ rút đơn và dấu vết đơn đã rút | `hta_withdraw` | 17 |
| Chỉ kiểm thử chéo tài khoản (3 người dùng) | `hta_cross_account` | 7 |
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

### 9.5 Definition of Done và cách báo cáo

Một việc chỉ được báo là **xong** khi:

- [ ] Đạt hết Acceptance Criteria của ticket.
- [ ] Có test cho hành vi mới; test của phần liên quan và toàn bộ test đều xanh.
- [ ] `ruff check hr_timeoff_assistant` không lỗi.
- [ ] Cập nhật module (`-u`) không lỗi.
- [ ] Không có chuỗi `sk-`, không có `.env` trong diff.
- [ ] Tài liệu bị ảnh hưởng đã cập nhật cả `.md` lẫn `.docx` (xem `docs/AGENTS.md`).
- [ ] Log test đã lưu vào `docs/testing/evidence/HTA-xx_ket_qua_test.txt`, nằm trong cùng PR.

Đủ các ô trên thì được mở PR. Ticket trên Jira chỉ sang *Done* khi PR đã có người khác duyệt và được merge.

Khi báo cáo, nêu đủ ba ý: **đã đổi gì**, **vì sao**, và **điều chưa chắc chắn**. Ý thứ ba quan trọng nhất — nếu có chỗ phải đoán vì tài liệu chưa nói rõ, phải nói ra, đừng im lặng cho qua. Kèm lệnh test đã chạy và số ca đạt.

### 9.6 Những lỗi nhóm đã mắc — đừng lặp lại

| Lỗi | Hậu quả | Làm đúng |
|---|---|---|
| Viết tên model theo trí nhớ: `hta.message`, `hta.conversation` | Mọi test chạm model đều văng "model không tồn tại" | Tên thật là `hr.timeoff.assistant.conversation/.message/.draft/.log`. Mở `models/` ra đọc, đừng đoán |
| Viết test cho tính năng chưa ai code, không có cơ chế bỏ qua | CI đỏ ngay từ đầu, không ai phân biệt được lỗi thật với lỗi do chưa làm | Dùng `unittest.skipUnless` kiểm tra model hoặc route có tồn tại không, rồi mới chạy |
| Dùng `_sql_constraints` | Odoo 19 bỏ qua, bảng không có ràng buộc, không báo lỗi gì | `_uniq = models.Constraint('UNIQUE(leave_id)', '…')` |
| Khai `type='json'` cho route | Lỗi thời từ 19.0 | `type='jsonrpc'` |
| `docker compose exec` để chạy test | Mất thông tin kết nối PostgreSQL, báo lỗi socket khó hiểu | `docker compose run --rm` |
| `import pypdf` | Không có trên ảnh `odoo:19.0` (Python 3.12) | `odoo.tools.pdf.PdfReader` |
| Gọi `patch.stopall()` trong test `HttpCase` | Gỡ luôn các patch nội bộ của Odoo, server test bị treo | Chỉ dừng patch do mình tạo: `self.addCleanup(patcher.stop)` |
| Chạy test Odoo từ Git Bash trên Windows | Git Bash đổi `/hr_timeoff_assistant` thành đường dẫn Windows, Odoo chạy **0 ca** mà vẫn báo thành công | Chạy bằng PowerShell, hoặc đặt `MSYS_NO_PATHCONV=1` trước lệnh. Luôn đối chiếu số ca đã chạy với bảng ở 9.4 |
| Sửa tệp `.md` nhưng quên xuất lại `.docx` | Mentor đọc bản Word, thấy nội dung cũ | Xuất lại bằng pandoc trong cùng Pull Request |

### 9.7 Tài liệu tra cứu theo nhu cầu

Xem bảng ở mục 4.

## 10. Ai phụ trách gì

| Vùng | Thành viên | Phụ trách | Hỏi khi |
|---|---|---|---|
| 01 | Đức (trưởng nhóm) | Jira, kế hoạch, review và merge PR | Phạm vi ticket, ưu tiên, xung đột giữa các PR |
| 02 | Khiêm | Nghiệp vụ, SRS, tài liệu quy chế, bộ câu hỏi vàng | Luật nghiệp vụ, câu chữ yêu cầu |
| 03 | Đô | Kiến trúc, SDS, `AGENTS.md`, lõi `services/` | Ranh giới tầng, model, quy ước mã |
| 04 | Đức (kiêm) | Kiểm thử, Testing_Strategy, đánh giá chất lượng AI | Ca kiểm thử, cách đo, bằng chứng |
| 05 | Tín | Module Odoo, Docker, CI (HTA-51), triển khai | Dockerfile, cài đặt, CI, dữ liệu demo |

Việc cụ thể của từng người xem trên Jira, dự án HTA.

## 11. Tài liệu

Quy tắc khi sửa tài liệu nằm ở `docs/AGENTS.md`. Ba điểm chính:
- Tệp `.md` là bản gốc. Mỗi lần sửa `.md` phải xuất lại `.docx`, vì mentor đọc bản Word.
- Thay đổi làm hành vi khác đi thì phải cập nhật SRS, SDS, Testing_Strategy trong cùng PR.
- Không sửa `docs/planning/ca_nhan/`: đó là ghi chú cá nhân.

## 12. Bảo trì tệp này

- **Khi nào thêm một luật:** khi AI của một thành viên lặp lại cùng một lỗi. Báo Đô kèm ví dụ, Đô thêm luật kèm lý do.
- **Khi nào sửa:** cập nhật trong cùng PR với thay đổi làm tệp này sai đi, ví dụ đổi lệnh, đổi cấu trúc thư mục hay thêm quy ước mới.
- **Khi nào xóa:** luật không còn tác dụng thì xóa. Một cảnh báo đã lỗi thời còn tệ hơn không có cảnh báo.
- **Đánh số mục:** giữ nguyên số mục 3, 5, 8, 9.4, vì các ticket HTA-51, 55, 57, 58 trỏ vào đó.

| Phiên bản | Ngày | Người sửa | Nội dung |
|---|---|---|---|
| 1.0 | 10/12/2026 | Tín (vùng 05) | Bản đầu: dự án, phiên bản, kiến trúc, lệnh, quy ước Odoo 19, bảo mật, Git |
| 1.1 | 20/12/2026 | Đức (vùng 01) | PR #17: mục 9 quy trình 9 bước, nhãn test theo tính năng (9.4), lỗi nhóm đã mắc (9.6); sửa dòng `pypdf` |
| 2.0 | 21/12/2026 | Đô (vùng 03) | Viết lại theo yêu cầu mentor buổi 6. Chuyển chủ sở hữu sang vùng 03. Thêm: bốn nguyên tắc bất biến; "làm việc dựa vào đâu" và chuỗi truy vết; gộp với mục 9 của Đức, thêm Definition of Done (9.5) và danh sách "hỏi trước" (9.3); bảng phụ trách; `docs/AGENTS.md` cho tài liệu; `CLAUDE.md` trỏ về tệp này |
| 2.1 | 22/12/2026 | Đô (vùng 03) | Khớp với `Quy_Trinh_Development.md` (HTA-55): kiểm tra ticket sẵn sàng (9.2 bước 1); lưu log test trước khi mở PR thay vì sau khi merge (9.2 bước 6, 9.5); phần 5 của mô tả PR, gắn reviewer theo vùng, cách gỡ xung đột (8); báo người đang chờ khi xong (9.2 bước 9). Thêm hai lỗi đã gặp vào 9.6. Bỏ hai câu lỗi thời về HTA-51 và HTA-57 |
| 2.2 | 22/12/2026 | Đô (vùng 03) | DEC-14: viết lại mục 3 theo kiến trúc hexagonal; cập nhật đường dẫn ở mục 2, 4, 9.4. |
| 2.3 | 23/12/2026 | Đức (vùng 01) | HTA-60, góp ý mentor 22/12: quy ước thông điệp commit cho commit thường, commit gộp `main` và commit merge PR, kèm hook `tools/git-hooks/commit-msg` (8); script `tools/run_tests.py` chạy đủ kiểm tra như CI trên mọi máy (5, 9.4) |
| 2.4 | 23/12/2026 | Đô (vùng 03) | HTA-28: quy tắc đặt khóa cho tên người (7); nhãn `hta_privacy`, tổng 118 ca (9.4) |
| 2.5 | 24/12/2026 | Đô (vùng 03) | HTA-62, DEC-15: cập nhật số ca `hta_chat` (19) và tổng (120) ở 9.4 |
| 2.6 | 24/12/2026 | Đô (vùng 03) | HTA-15: nhãn `hta_knowledge` (16 ca), tổng 189 ca gồm 32 ca vùng 04 của PR #16 (9.4) |
| 2.7 | 24/12/2026 | Đức (vùng 01) | HTA-23: nhãn `hta_draft` (7 ca), tổng 201 ca (9.4) |
| 2.8 | 24/12/2026 | Hiếu (vùng 04) | HTA-30: thêm nhãn `hta_cross_account` (7 ca), tổng 208 ca (9.4) |
| 2.9 | 24/12/2026 | Đô (vùng 03) | HTA-20: nhãn `hta_leave_conflict` (11 ca), tổng 219 ca (9.4) |
| 2.10 | 24/12/2026 | Đô (vùng 03) | HTA-64: công cụ cần hiện họ tên thì khai `direct_answer=True` (7, DEC-16); nhãn `hta_team_absences` (6 ca), tổng 225 ca (9.4) |
| 2.11 | 24/12/2026 | Đô (vùng 03) | HTA-26: nhãn `hta_approvals` (9 ca), tổng 234 ca (9.4) |
| 2.12 | 24/12/2026 | Đô (vùng 03) | HTA-72: `hta_chat` thành 25 ca, tổng 236 ca (9.4) |
| 2.13 | 25/12/2026 | Hiếu (vùng 04) | HTA-19: thêm nhãn `hta_leave_balance` (4 ca), cập nhật `hta_settings` (17 ca từ HTA-79), tổng 246 ca (9.4) |
| 2.14 | 25/12/2026 | Hiếu (vùng 04) | HTA-27: thêm nhãn `hta_approval_summary` (6 ca), bỏ ca `test_appr_02` cũ ở vùng 04 (31 ca), cập nhật `hta_settings` (17 ca từ HTA-79), tổng 251 ca (9.4) |
| 2.15 | 26/12/2026 | Đô (vùng 03) | HTA-29: quy tắc ghi nhật ký và ghi lỗi (7); nhãn `hta_log_privacy` (5 ca), tổng 264 ca (9.4) |
| 2.16 | 26/12/2026 | Đô (vùng 03) | HTA-53: nhãn `hta_log_views` (10 ca), tổng 274 ca (9.4) |
| 2.17 | 26/12/2026 | Đức (vùng 01) | HTA-67: nhãn `hta_card` (4 ca), tổng 255 ca (9.4). Bản 2.15, 2.16 dành cho PR #65, #66 |
| 2.18 | 26/12/2026 | Đô (vùng 03) | HTA-15, DEC-18: `hta_knowledge` thành 20 ca, tổng 259 ca (9.4) |
| 2.19 | 26/12/2026 | Đô (vùng 03) | HTA-74, DEC-19: chỗ nối khi cần làm thêm việc lúc có đơn mới (6.1); nhãn `hta_team_warning` (17 ca), tổng 291 ca (9.4) |
| 2.20 | 27/12/2026 | Khiêm (vùng 02) | HTA-16: thêm nhãn `hta_rag` (6 ca), tổng 297 ca (9.4) |
| 2.21 | 29/12/2026 | Tín (vùng 05) | HTA-24: nhãn `hta_confirm` (18 ca). Bổ sung nhãn `hta_my_requests` (4 ca, HTA-21) và `hta_vn_holidays` (8 ca, HTA-65) đã có trên main; tổng 327 ca (9.4) |
| 2.22 | 29/12/2026 | Đô (vùng 03) | HTA-78: `hta_settings` thành 29 ca, tổng 339 ca (9.4). |
| 2.23 | 29/12/2026 | Đô (vùng 03) | HTA-83: `hta_confirm` thành 22 ca, `hta_card` thành 5 ca, tổng 344 ca (9.4). |
| 2.24 | 29/12/2026 | Tín (vùng 05) | HTA-25: nhãn `hta_withdraw` (7 ca), tổng 351 ca (9.4). |
| 2.25 | 29/12/2026 | Đô (vùng 03) | HTA-72: công cụ trả lời về người khác phải khai `about_others=True` (7); nhãn `hta_identity` (3 ca), tổng 358 ca, gồm 4 ca giao diện của HTA-69 (9.4). |
| 2.26 | 29/12/2026 | Đô (vùng 03) | HTA-65, DEC-20: test tạo đơn trong tương lai dùng `future_monday()` vì đơn vào ngày lễ bị từ chối (9.4); `hta_vn_holidays` thành 19 ca, tổng 369 ca. |
| 2.27 | 30/12/2026 | Đô (vùng 03) | HTA-72: `hta_info_tools` thành 10 ca, tổng 370 ca (9.4). |
| 2.28 | 30/12/2026 | Đô (vùng 03) | HTA-65: `hta_vn_holidays` thành 20 ca, tổng 371 ca (9.4). |
| 2.29 | 31/12/2026 | Đức (vùng 01) | Hiếu nghỉ, Đức kiêm vùng 04 (8, 10). HTA-72: `hta_leave_balance` thành 5 ca, tổng 372 ca (9.4). |
| 2.30 | 31/12/2026 | Đô (vùng 03) | Sau demo cho mentor (HTA-14, 25, 53, 65, 72): nhãn `hta_configuration` (9 ca); `hta_documents` 23, `hta_withdraw` 17, `hta_log_views` 13, `hta_draft` 8 ca, tổng 412 ca (9.4). |
