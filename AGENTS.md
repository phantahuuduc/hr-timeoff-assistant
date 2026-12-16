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
| Đọc tài liệu | `python-docx` (DOCX); `pypdf` có sẵn trong Odoo cho PDF |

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

## 9. Cách tác tử AI làm việc trong repo này

1. Đọc yêu cầu và mã liên quan, nêu kế hoạch ngắn trước khi sửa.
2. Chỉ sửa trong phạm vi được giao; không đổi định dạng hàng loạt, không đổi tên ngoài phạm vi.
3. Không thêm thư viện mới khi chưa được nhóm đồng ý.
4. Viết hoặc cập nhật test cho mọi thay đổi hành vi; chạy test trước khi báo xong.
5. Khi xong, giải thích đã đổi gì và vì sao, nêu điều chưa chắc chắn.
6. Nếu thay đổi làm tài liệu trong `docs/` sai đi, cập nhật tài liệu trong cùng Pull Request.
