# Chuẩn bị D6 — Mentor Quiz theo Task Jira

Mentor sẽ chọn ngẫu nhiên task trên Jira và hỏi trực tiếp người được giao. Tập trung Sprint 1 và 2.

**7 câu hỏi mentor sẽ hỏi cho mỗi task:**

1. Mục đích của task và chức năng nghiệp vụ liên quan
2. Những công việc cụ thể cần thực hiện
3. Hướng tiếp cận và giải pháp kỹ thuật dự kiến
4. Cơ sở để đưa ra Estimation và Story Points
5. Sự phụ thuộc giữa task của mình với các task khác
6. Kết quả đầu ra và tiêu chí xác định hoàn thành (Acceptance Criteria)
7. Cách kiểm tra, xác minh kết quả

---

## TÍN — Sprint 1: HTA-01, HTA-02, HTA-03, HTA-07

---

### HTA-01: Dựng môi trường Docker Compose (3 SP)

**1. Mục đích:**
Tạo file `docker-compose.yml` để cả nhóm chạy dự án trên máy bất kỳ mà không cần cài Odoo, PostgreSQL, ChromaDB thủ công. Đây là bước nền móng đầu tiên — không có Docker thì không ai chạy được module.

**2. Công việc cụ thể:**
- Viết `docker-compose.yml` với 3 service: `odoo` (ảnh `odoo:19.0`), `db` (PostgreSQL 16), `chroma` (ChromaDB 1.5.9).
- Cấu hình volume để mã nguồn module được mount vào container Odoo (sửa code xong reload được).
- Cấu hình network để 3 container nói chuyện được với nhau.
- Viết phần hướng dẫn trong README: lệnh `docker compose up -d` để khởi động.
- Tạo file `.env.example` với các biến môi trường mẫu (mật khẩu DB, API key — không có giá trị thật).

**3. Hướng tiếp cận kỹ thuật:**
- Dùng ảnh `odoo:19.0` (không phải `odoo:latest` vì latest là 20.0, khác phiên bản).
- PostgreSQL 16 vì Odoo 19 hỗ trợ tốt nhất phiên bản này.
- ChromaDB chạy service riêng (không nhúng trong Odoo) vì cần giữ dữ liệu embedding tách biệt, dễ mở rộng.
- Mount thư mục `hr_timeoff_assistant/` vào `/mnt/extra-addons` trong container Odoo.

**4. Cơ sở ước lượng 3 SP:**
- Cần nghiên cứu cấu hình ảnh `odoo:19.0` (entrypoint, biến môi trường).
- Thử nhiều lần để 3 service kết nối đúng (network, health check).
- Viết tài liệu hướng dẫn.
- 1 SP ≈ 1–2 giờ làm tập trung → 3 SP ≈ khoảng 4–6 giờ.

**5. Phụ thuộc:**
- Không phụ thuộc task nào (là task đầu tiên).
- Nhưng HTA-02, HTA-03, HTA-07 đều phụ thuộc vào HTA-01 (cần Docker chạy trước).

**6. Acceptance Criteria:**
- `docker compose up` trên máy sạch (máy chưa cài gì ngoài Docker): Odoo 19.0 + PostgreSQL 16 + ChromaDB 1.5.9 chạy được.
- Lệnh khởi động ghi trong README.

**7. Cách kiểm tra:**
- Clone repo trên máy sạch, chạy `docker compose up -d`, mở `http://localhost:8069` thấy Odoo.
- Kiểm tra `docker compose ps` — cả 3 container đều `running`.
- Vào container Odoo thử `import chromadb` → không lỗi (phải qua HTA-02 mới có, nhưng kiểm tra kết nối mạng tới Chroma service thì được).

---

### HTA-02: Dockerfile kế thừa odoo:19.0 (2 SP)

**1. Mục đích:**
Ảnh `odoo:19.0` gốc không có các thư viện Python mà module cần (chromadb-client, python-docx, SDK AI). Task này tạo Dockerfile riêng để cài thêm, đảm bảo module chạy được trong Docker.

**2. Công việc cụ thể:**
- Viết `Dockerfile` bắt đầu bằng `FROM odoo:19.0`.
- Cài thêm: `chromadb-client==1.5.9`, `python-docx`, `openai`, `anthropic`.
- Pin phiên bản để build lại sau vẫn giống nhau (`openai==3.66.0`, `anthropic==2.19.0`).
- Dùng `--break-system-packages` vì Python trong ảnh Odoo là system Python.
- Sửa `docker-compose.yml` để dùng ảnh build từ Dockerfile thay vì ảnh gốc.

**3. Hướng tiếp cận kỹ thuật:**
- `FROM odoo:19.0` → `RUN pip install --break-system-packages ...`
- Dùng `--ignore-installed` để tránh xung đột với thư viện có sẵn trong ảnh Odoo (đã gặp lỗi khi thử POC-15).
- Không cài `pypdf` riêng vì Odoo 19 đã có `PyPDF2` cho Python < 3.13.

**4. Cơ sở ước lượng 2 SP:**
- Việc khá đơn giản nhưng cần thử build, xử lý xung đột phiên bản.
- 2 SP ≈ 2–4 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-01 (cần Docker Compose chạy trước).
- HTA-07 (Settings page) và các task AI sau này cần Dockerfile này.

**6. Acceptance Criteria:**
- Ảnh Docker build xong, cài xong `chromadb-client`, `python-docx`, SDK AI.
- Vào `odoo shell` trong container, chạy `import chromadb` → thành công, không lỗi.

**7. Cách kiểm tra:**
- `docker compose build` → không lỗi.
- `docker compose run --rm odoo python3 -c "import chromadb; import docx; import openai; print('OK')"` → in ra `OK`.

---

### HTA-03: Khung module __manifest__.py (2 SP)

**1. Mục đích:**
Tạo bộ khung tối thiểu để Odoo nhận ra module `hr_timeoff_assistant`: manifest, `__init__.py`, và test cài đặt. Đây là "bộ xương" để các thành viên khác bắt đầu thêm model, controller, service.

**2. Công việc cụ thể:**
- Tạo file `__manifest__.py` với thông tin: name, version `19.0.1.0.0`, depends `['base', 'hr', 'hr_holidays', 'mail', 'web']`, license `LGPL-3`.
- Tạo cây thư mục: `models/`, `controllers/`, `services/`, `tests/`, `static/`, `views/`, `security/`.
- Tạo `__init__.py` ở mỗi thư mục cần thiết.
- Viết 1 test cài đặt: kiểm tra module cài được và gỡ được trên DB trống.

**3. Hướng tiếp cận kỹ thuật:**
- Phiên bản `19.0.1.0.0` theo chuẩn Odoo: `<odoo_version>.<major>.<minor>.<patch>`.
- `depends` gồm `hr_holidays` (module nghỉ phép gốc mà mình mở rộng), `mail` (cho chatter), `web` (cho widget OWL).
- `data: []` tạm rỗng — sẽ thêm file security, views khi có.
- `application: True` vì đây là ứng dụng riêng biệt.
- Gỡ module không xóa bản ghi `hr.leave` (đơn nghỉ của người dùng) vì module chỉ thêm trường/model mới.

**4. Cơ sở ước lượng 2 SP:**
- Cấu trúc tương đối đơn giản nhưng cần đảm bảo đúng chuẩn Odoo 19.
- Viết test cài đặt và chạy thử.
- 2 SP ≈ 2–4 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-01 (cần Docker để test cài module).
- HTA-04, HTA-05, HTA-06, HTA-07 đều phụ thuộc HTA-03 (cần manifest trước khi thêm model, ACL, settings).

**6. Acceptance Criteria:**
- Manifest version `19.0.1.0.0`.
- Cài và gỡ module trên database trống: không lỗi.
- Gỡ module không xóa bản ghi `hr.leave` hiện có.

**7. Cách kiểm tra:**
- `docker compose run --rm odoo odoo -d hta -i hr_timeoff_assistant --stop-after-init` → không lỗi.
- Gỡ module qua giao diện hoặc lệnh, kiểm tra `hr.leave` vẫn còn.
- Chạy test: `--test-enable --test-tags /hr_timeoff_assistant`.

---

### HTA-07: Trang cấu hình trong Settings (3 SP)

**1. Mục đích:**
Cho quản trị viên nhập khóa API (OpenAI/Claude), chọn tên mô hình, và điều chỉnh các ngưỡng (ví dụ ngưỡng tương đồng RAG) qua giao diện Settings của Odoo. Không cần sửa code để đổi cấu hình.

**2. Công việc cụ thể:**
- Tạo model `res.config.settings` kế thừa (inherit) để thêm các trường cấu hình.
- Các trường: API key, tên mô hình chat, tên mô hình embedding, ngưỡng tương đồng (mặc định 0.62), URL ChromaDB.
- Lưu vào `ir.config_parameter` (bảng tham số hệ thống của Odoo).
- Tạo view XML cho trang Settings: thêm mục "Trợ lý nghỉ phép" trong Settings.
- Khóa API không hiển thị lại dạng rõ ràng (ẩn sau khi lưu — hiện dạng `***`).

**3. Hướng tiếp cận kỹ thuật:**
- Kế thừa `res.config.settings` bằng `_inherit`.
- Dùng `config_parameter` trên từng trường để tự động đọc/ghi `ir.config_parameter`.
- Trường API key dùng widget `password` để ẩn giá trị.
- View kế thừa template Settings có sẵn bằng XPath.

**4. Cơ sở ước lượng 3 SP:**
- Cần viết cả model Python và view XML.
- Xử lý ẩn khóa API cần thêm logic.
- Test cấu hình lưu đúng.
- 3 SP ≈ 4–6 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-03 (cần module manifest).
- HTA-09 (LlmClient) dùng cấu hình này để kết nối API AI.

**6. Acceptance Criteria:**
- Nhập khóa API, tên mô hình, ngưỡng qua Settings → lưu vào `ir.config_parameter`.
- Khóa API không hiển thị lại dạng rõ (ẩn sau khi lưu).

**7. Cách kiểm tra:**
- Vào Settings > Trợ lý nghỉ phép, nhập giá trị, bấm Lưu.
- Kiểm tra `ir.config_parameter` có key tương ứng với giá trị đúng.
- Mở lại trang Settings: khóa API hiện `***`, các trường khác hiện giá trị đã lưu.

---

## ĐÔ — Sprint 1: HTA-04, HTA-05, HTA-06 / Sprint 2: HTA-09 (xong), HTA-10, HTA-11, HTA-12

---

### HTA-04: Model hội thoại, tin nhắn, bản nháp, nhật ký (3 SP) — ĐÃ MERGE

**1. Mục đích:**
Tạo 4 bảng (model) trong cơ sở dữ liệu để lưu dữ liệu của trợ lý: phiên hội thoại, tin nhắn, bản nháp đơn nghỉ, và nhật ký gọi AI. Đây là nền tảng dữ liệu — không có 4 bảng này thì không lưu được gì.

**2. Công việc cụ thể:**
Tạo 4 model Odoo (đã code xong, đã merge PR #10):

- `hr.timeoff.assistant.conversation`: phiên hội thoại, có user_id, employee_id (tính tự động từ user), tiêu đề (60 ký tự đầu tin nhắn đầu tiên), trạng thái open/closed, last_activity.
- `hr.timeoff.assistant.message`: tin nhắn, có role (user/assistant), content, intent (3 nhãn: policy_query, data_action, out_of_scope), confidence, tool_calls (JSON), token_in/out, latency_ms. Override `create` để cập nhật `last_activity` của conversation.
- `hr.timeoff.assistant.draft`: bản nháp đơn nghỉ, có thông tin loại phép, ngày, số ngày, cảnh báo (JSON), trạng thái pending/submitted/cancelled/expired, hết hạn sau 15 phút, ràng buộc `UNIQUE(leave_id)`.
- `hr.timeoff.assistant.log`: nhật ký, có 5 loại (tool/llm/embed/rate_limited/provider_error), operation, arguments (JSON đã lọc), success, error_code, duration_ms, token.

**3. Hướng tiếp cận kỹ thuật:**
- Dùng `models.Constraint('UNIQUE(leave_id)', ...)` thay vì `_sql_constraints` (Odoo 19 bỏ qua `_sql_constraints`, đã kiểm chứng POC-09).
- `ondelete="cascade"` cho quan hệ conversation → message (xóa phiên = xóa tin nhắn).
- `ondelete="set null"` cho draft → leave (xóa đơn nghỉ không xóa bản nháp, để còn lịch sử).
- `fields.Json` cho tool_calls, arguments, warnings — lưu dữ liệu linh hoạt.
- `_order` phù hợp: conversation mới nhất trước, message theo thứ tự thời gian.

**4. Cơ sở ước lượng 3 SP:**
- 4 model, nhiều trường, quan hệ chặt giữa các bảng.
- Cần viết test (13 test cases).
- 3 SP ≈ 4–6 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-03 (manifest, để Odoo biết module có model).
- HTA-05 (ACL) phải theo ngay sau vì không có ACL → Odoo cảnh báo "no access rules".

**6. Acceptance Criteria:**
- 4 bảng tạo đúng trong PostgreSQL.
- `UNIQUE(leave_id)` có trong `pg_constraint` (kiểm tra bằng SQL).
- Dùng `models.Constraint`, không dùng `_sql_constraints`.

**7. Cách kiểm tra:**
- Cài module, vào PostgreSQL: `\d hr_timeoff_assistant_conversation` — thấy các cột.
- `SELECT conname FROM pg_constraint WHERE conname LIKE '%leave_id%';` — thấy UNIQUE constraint.
- Chạy 13 test: `--test-enable --test-tags /hr_timeoff_assistant`.

---

### HTA-05: ACL và record rule (2 SP)

**1. Mục đích:**
Phân quyền truy cập cho 4 model vừa tạo. Nếu không có ACL, Odoo sẽ cảnh báo lỗi và không ai truy cập được model. Record rule đảm bảo người dùng chỉ thấy hội thoại của mình, không xem được của người khác.

**2. Công việc cụ thể:**
- Tạo file `security/ir.model.access.csv`: mỗi model 1 dòng, cho phép nhóm `base.group_user` đọc/ghi.
- Tạo record rule bằng XML: giới hạn `conversation` và `message` chỉ hiện cho `user_id = uid`.
- Thêm nhóm quyền riêng cho quản trị viên (nếu cần xem nhật ký).

**3. Hướng tiếp cận kỹ thuật:**
- File CSV theo chuẩn Odoo: `id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink`.
- Record rule: `<record model="ir.rule">` với domain `[('user_id', '=', user.id)]`.
- Nhóm quyền mới: dùng `privilege_id` (cách Odoo 19 làm) thay vì `category_id` trực tiếp.

**4. Cơ sở ước lượng 2 SP:**
- 4 model → 4 dòng ACL, cộng vài record rule.
- Cần test để đảm bảo phân quyền đúng.
- 2 SP ≈ 2–4 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-04 (phải có model trước mới phân quyền được).
- Nên làm ngay sau HTA-04 để tắt cảnh báo "no access rules".

**6. Acceptance Criteria:**
- Mỗi model có dòng ACL trong `ir.model.access.csv`.
- Người dùng A không đọc được hội thoại của người dùng B (yêu cầu T-SEC-02 trong Testing Strategy).

**7. Cách kiểm tra:**
- Đăng nhập user A, tạo conversation. Đăng nhập user B, truy vấn → không thấy conversation của A.
- Test tự động: tạo 2 user, kiểm tra `search` trả kết quả rỗng khi env là user khác.

---

### HTA-06: Trường assistant_origin trên hr.leave (1 SP)

**1. Mục đích:**
Thêm trường Boolean `assistant_origin` vào model `hr.leave` để đánh dấu đơn nghỉ nào được tạo qua trợ lý (thay vì qua giao diện Odoo thông thường). Dùng cho thống kê và lọc.

**2. Công việc cụ thể:**
- Tạo file model kế thừa `hr.leave` bằng `_inherit`.
- Thêm 1 trường: `assistant_origin = fields.Boolean(default=False)`.
- Không ghi đè `create`, `write`, `action_approve` hay bất kỳ phương thức nào của `hr.leave`.

**3. Hướng tiếp cận kỹ thuật:**
- Dùng `_inherit = "hr.leave"` (kế thừa, không tạo model mới).
- Tên trường `assistant_origin` (không dùng `x_` vì `x_` dành cho trường tạo thủ công từ giao diện).
- Chỉ thêm trường, không override phương thức → đảm bảo không phá logic nghỉ phép gốc.

**4. Cơ sở ước lượng 1 SP:**
- Rất đơn giản: 1 file, 1 trường, không logic.
- 1 SP ≈ 1–2 giờ (gồm viết test).

**5. Phụ thuộc:**
- Phụ thuộc HTA-03 (cần manifest).
- Không chặn task nào khác.

**6. Acceptance Criteria:**
- Trường Boolean `assistant_origin` có trên `hr.leave`.
- Không ghi đè `create`, `write`, `action_approve`.

**7. Cách kiểm tra:**
- Vào `odoo shell`, chạy `self.env['hr.leave']._fields['assistant_origin']` → thấy trường.
- Kiểm tra file Python: không có `def create`, `def write`, `def action_approve`.

---

### HTA-09: LlmClient và FakeLlmClient (3 SP) — ĐÃ XONG

**1. Mục đích:**
Lớp trung gian gọi API AI (OpenAI hoặc Claude). Toàn bộ module chỉ gọi AI qua lớp này — không import SDK AI ở chỗ khác. `FakeLlmClient` để test mà không cần API key thật.

**2. Công việc cụ thể (đã hoàn thành):**
- `LlmClient`: 3 phương thức `generate`, `classify`, `embed`. Timeout 20 giây.
- `FakeLlmClient`: trả kết quả giả lập, dùng cho test.
- 59 test cases đều xanh.

**3. Hướng tiếp cận kỹ thuật:**
- Dùng pattern Strategy: `LlmClient` là interface, có thể đổi provider (OpenAI → Claude) chỉ bằng sửa cấu hình.
- Đọc API key và tên mô hình từ `ir.config_parameter` (do HTA-07 cấu hình).
- Timeout cứng 20 giây để tránh treo khi API chậm/chết.

**4-7:** Đã xong, 59 test xanh. Điểm cần nhớ: DEC-02 (Decision Log) chốt dùng OpenAI (gpt-6.2-sol, gpt-6-luna, text-embedding-3-small), nhưng kiến trúc cho phép đổi sang Claude qua cấu hình.

---

### HTA-10: Controller chat/send, chat/history (3 SP)

**1. Mục đích:**
Tạo 2 endpoint API để widget chat giao tiếp với backend: `chat/send` (gửi tin nhắn, nhận trả lời) và `chat/history` (lấy lịch sử hội thoại). Đây là "cầu nối" giữa giao diện OWL và logic AI phía sau.

**2. Công việc cụ thể:**
- Tạo file `controllers/main.py` với 2 route:
  - `/hr_timeoff_assistant/chat/send` — nhận tin nhắn, gọi Orchestrator xử lý, trả kết quả.
  - `/hr_timeoff_assistant/chat/history` — trả danh sách tin nhắn của phiên hội thoại.
- Route dùng `type='jsonrpc'` và `auth='user'`.
- Trả JSON format thống nhất: `{status: "ok"/"error", data: {...}, error: {...}}`.
- Controller chỉ nhận, kiểm tra kiểu dữ liệu, gọi service — không gọi trực tiếp LLM hay ORM nghiệp vụ.

**3. Hướng tiếp cận kỹ thuật:**
- `@http.route(..., type='jsonrpc', auth='user')` — chuẩn Odoo 19 (không dùng `type='json'` vì đã lỗi thời).
- Kiểm tra input: conversation_id hợp lệ, nội dung không rỗng.
- Bắt exception, trả lỗi thân thiện bằng tiếng Việt.
- Test bằng `HttpCase` (test HTTP thật, không giả lập).

**4. Cơ sở ước lượng 3 SP:**
- 2 endpoint, cần validation, error handling, test HTTP.
- 3 SP ≈ 4–6 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-04 (model) — cần bảng conversation, message để lưu.
- HTA-11 (Widget OWL) gọi đến controller này.

**6. Acceptance Criteria:**
- Route dùng `type='jsonrpc'`, `auth='user'`.
- Trả JSON `{status, data/error}`.
- Test HttpCase xanh.

**7. Cách kiểm tra:**
- Chạy test HttpCase.
- Hoặc thủ công: đăng nhập Odoo, dùng trình duyệt gọi endpoint, kiểm tra JSON trả về.

---

### HTA-11: Widget OWL ở systray (5 SP)

**1. Mục đích:**
Tạo nút chat ở thanh công cụ trên cùng (systray) của Odoo. Người dùng bấm vào → mở cửa sổ chat, gõ câu hỏi, nhận trả lời. Widget này là giao diện duy nhất người dùng tương tác với trợ lý.

**2. Công việc cụ thể:**
- Tạo component OWL (framework JavaScript của Odoo 19) đăng ký vào systray.
- Giao diện: ô nhập tin nhắn, khu vực hiển thị lịch sử chat, nút gửi.
- Gọi controller `chat/send` khi gửi tin nhắn, `chat/history` khi mở widget.
- Hiển thị lỗi thân thiện bằng tiếng Việt khi API lỗi.
- File JS đặt trong `static/src/`, khai báo trong manifest `assets`.

**3. Hướng tiếp cận kỹ thuật:**
- OWL 2 (phiên bản trong Odoo 19): component class, template XML, SCSS.
- Đăng ký systray bằng `registry.category("systray")`.
- Gọi API bằng `jsonrpc` service của Odoo (tích hợp sẵn auth).
- Reactive state: `useState` cho danh sách tin nhắn, trạng thái loading.

**4. Cơ sở ước lượng 5 SP:**
- Task lớn nhất Sprint 2: vừa JS, vừa XML template, vừa CSS.
- Cần hiểu OWL 2 (framework riêng của Odoo, ít tài liệu bên ngoài).
- Xử lý UX: loading, lỗi, scroll, focus.
- 5 SP ≈ 8–10 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-10 (Controller) — cần API backend.
- Không chặn task khác (widget là lớp ngoài cùng).

**6. Acceptance Criteria:**
- Mở widget từ mọi màn hình Odoo (vì nằm ở systray).
- Gửi và nhận tin nhắn thành công.
- Hiển thị lỗi thân thiện bằng tiếng Việt khi lỗi xảy ra.

**7. Cách kiểm tra:**
- Đăng nhập Odoo, bấm icon chat ở systray → mở widget.
- Gõ câu hỏi, bấm Gửi → thấy trả lời (hoặc câu dự phòng nếu chưa có AI).
- Tắt container ChromaDB, gửi tin nhắn → thấy thông báo lỗi tiếng Việt.

---

### HTA-12: Phân loại ý định ba nhãn (3 SP)

**1. Mục đích:**
Khi người dùng gõ câu hỏi, hệ thống cần biết họ muốn gì để định tuyến đúng: hỏi quy chế (→ RAG), thao tác dữ liệu như xin nghỉ (→ Function Calling), hay ngoài phạm vi (→ từ chối lịch sự).

**2. Công việc cụ thể:**
- Viết `IntentRouter` trong `services/intent_router.py`.
- Gọi mô hình AI nhỏ (gpt-6-luna hoặc tương đương) để phân loại tin nhắn thành 1 trong 3 nhãn:
  - `policy_query`: "Quy định nghỉ phép bao nhiêu ngày?"
  - `data_action`: "Cho tôi xin nghỉ ngày mai."
  - `out_of_scope`: "Thời tiết hôm nay thế nào?"
- Trả JSON: `{intent: "policy_query", confidence: 0.95}`.
- Soạn 30 câu mẫu để kiểm tra độ chính xác ≥ 90%.

**3. Hướng tiếp cận kỹ thuật:**
- Dùng `LlmClient.classify()` (đã có từ HTA-09).
- Prompt classification: gửi câu hỏi + mô tả 3 nhãn → mô hình trả JSON.
- Confidence threshold: nếu confidence < ngưỡng → xử lý như `out_of_scope`.

**4. Cơ sở ước lượng 3 SP:**
- Viết prompt phân loại, chỉnh sửa cho chính xác.
- Soạn 30 câu mẫu test.
- 3 SP ≈ 4–6 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-09 (LlmClient) — cần có phương thức `classify`.
- HTA-16 (RAG) và HTA-18 (Function Calling) dùng kết quả phân loại để định tuyến.

**6. Acceptance Criteria:**
- Mô hình nhỏ trả JSON `{intent, confidence}`.
- 30 câu mẫu: đúng ≥ 90% (tức ít nhất 27/30 đúng).

**7. Cách kiểm tra:**
- Chạy 30 câu mẫu qua `IntentRouter`, đếm số câu phân loại đúng.
- Test tự động bằng `FakeLlmClient` cho logic code (không cần API thật).
- Test thủ công bằng API thật để kiểm tra prompt.

---

## HIẾU — Sprint 1: HTA-08 / Sprint 2: HTA-13

---

### HTA-08: Bộ test nền và CI (3 SP)

**1. Mục đích:**
Dựng hạ tầng test tự động: class base cho các test khác kế thừa, và cấu hình GitHub Actions chạy tự động trên mỗi Pull Request. Mục tiêu: mỗi PR phải qua kiểm tra mã (ruff) và test trước khi merge.

**2. Công việc cụ thể:**
- Tạo `tests/common.py`: class `AssistantCase(TransactionCase)` với sẵn dữ liệu mẫu (nhân viên, quản lý, loại phép, user test).
- Tạo file `.github/workflows/ci.yml`: chạy `ruff check` và `--test-enable` trên mỗi PR.
- Đảm bảo CI dùng ảnh Dockerfile của dự án (HTA-02) để test đúng môi trường.

**3. Hướng tiếp cận kỹ thuật:**
- `TransactionCase` chạy mỗi test trong 1 transaction rồi rollback → nhanh, không ảnh hưởng DB.
- `common.py` chuẩn bị: 2 employee (nhân viên thường + quản lý), 1 hr user, 1 leave type. Các test khác kế thừa class này.
- GitHub Actions: container chạy từ ảnh Docker project, cài module, chạy test.
- Ruff kiểm tra code style.

**4. Cơ sở ước lượng 3 SP:**
- Cấu hình CI trên GitHub Actions cần thử nhiều lần (Docker in Docker, service containers).
- Viết class base test tốt giúp các Sprint sau tiết kiệm thời gian.
- 3 SP ≈ 4–6 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-03 (cần module manifest để test).
- HTA-02 (Dockerfile) nên có trước để CI dùng.
- Các test ở Sprint sau (HTA-30, 31, 32) đều kế thừa `AssistantCase`.

**6. Acceptance Criteria:**
- `TransactionCase` chạy được bằng `--test-enable`.
- GitHub Actions chạy `ruff` và test trên mỗi PR — CI xanh.

**7. Cách kiểm tra:**
- Push PR lên GitHub → Actions tab → thấy workflow chạy, kết quả xanh.
- Cố tình viết code sai chuẩn ruff → CI đỏ.
- Xem `common.py`: có class `AssistantCase`, có setUp tạo dữ liệu mẫu.

---

### HTA-13: Câu trả lời dự phòng (2 SP)

**1. Mục đích:**
Khi hệ thống AI gặp lỗi (API timeout, Chroma chết, rate limit...), người dùng vẫn nhận được câu trả lời hữu ích bằng tiếng Việt thay vì lỗi kỹ thuật khó hiểu. Đây là "lưới an toàn" cho trải nghiệm người dùng.

**2. Công việc cụ thể:**
- Viết module `services/fallback.py`: mapping mỗi loại lỗi → câu trả lời tiếng Việt cụ thể.
- Các loại lỗi (tham khảo AI Research mục 7.2):
  - API timeout → "Hệ thống đang phản hồi chậm, vui lòng thử lại sau ít phút."
  - Rate limit → "Hệ thống đang xử lý nhiều yêu cầu, vui lòng thử lại sau."
  - ChromaDB không khả dụng → "Chức năng tra cứu quy chế tạm thời không khả dụng."
  - API key sai → "Cấu hình hệ thống chưa hoàn tất, vui lòng liên hệ quản trị viên."
  - Lỗi không xác định → "Đã xảy ra lỗi, vui lòng thử lại hoặc liên hệ bộ phận hỗ trợ."
- Test bằng `FakeLlmClient` ném từng loại exception → kiểm tra câu trả lời đúng.

**3. Hướng tiếp cận kỹ thuật:**
- Dictionary mapping exception type → message.
- `FakeLlmClient` có thể cấu hình để ném exception cụ thể (timeout, rate limit...).
- Hàm `get_fallback_response(error)` trả chuỗi tiếng Việt.

**4. Cơ sở ước lượng 2 SP:**
- Logic đơn giản (mapping lỗi → câu trả lời).
- Phần lớn thời gian viết test cho từng loại lỗi.
- 2 SP ≈ 2–4 giờ.

**5. Phụ thuộc:**
- Phụ thuộc HTA-09 (LlmClient) — cần biết các loại exception mà LlmClient ném.
- HTA-32 (kiểm thử đường lỗi, Sprint 6) sẽ test toàn diện hơn.

**6. Acceptance Criteria:**
- Mỗi loại lỗi trong AI Research mục 7.2 có câu trả lời tiếng Việt riêng.
- Test bằng `FakeLlmClient` xanh.

**7. Cách kiểm tra:**
- Test tự động: `FakeLlmClient` ném timeout → kiểm tra response đúng câu tiếng Việt.
- Test thủ công: tắt container ChromaDB, gửi câu hỏi → trả lời dự phòng thay vì crash.

---

## KHIÊM, ĐỨC — Sprint 1–2: Không có task code

Khiêm và Đức không có task code trong Sprint 1–2. Tuy nhiên mentor vẫn có thể hỏi về hiểu biết chung:

### Khiêm (vùng 02 — Business & Product):
- Sprint 3 mới bắt đầu code: HTA-14 (nạp DOCX), HTA-17 (bộ câu hỏi vàng).
- Cần nắm: nghiệp vụ nghỉ phép trong SRS, luồng RAG sẽ hoạt động thế nào (SDS chương 5), quy chế phép năm và ngày lễ (Business Analysis).

### Đức (vùng 01 — Team Leader & Delivery):
- Không có task code riêng (vai trò quản lý).
- Cần nắm: tổng quan Sprint 1–2 đang làm gì, ai làm gì, phụ thuộc giữa các task, timeline tổng thể.

---

## KIẾN THỨC CHUNG CẢ NHÓM CẦN NẮM

1. **Odoo 19 khác bản cũ ở đâu?**
   - `models.Constraint` thay vì `_sql_constraints`.
   - `type='jsonrpc'` thay vì `type='json'` cho controller.
   - `hr.leave` không có state `draft` (mặc định là `confirm`).
   - Rút đơn chờ duyệt bằng `unlink()`, không dùng `_action_user_cancel`.
   - View dùng `<list>` thay vì `<tree>`.

2. **7 nguyên tắc thiết kế (SDS chương 1.2):**
   - Odoo là nguồn sự thật duy nhất.
   - AI đề xuất, con người quyết định.
   - Không có câu trả lời thì nói không có.
   - Quyền trợ lý = quyền người dùng.
   - Dịch vụ ngoài có thể chết bất cứ lúc nào.
   - Logic AI tách khỏi logic Odoo.
   - Mọi lượt gọi đều để lại dấu vết.

3. **Kiến trúc 5 lớp:**
   Widget OWL → Controller → Orchestrator → Services (IntentRouter, RAG, Tools) → Odoo ORM.

4. **3 nhãn ý định:** policy_query (hỏi quy chế), data_action (thao tác dữ liệu), out_of_scope (ngoài phạm vi).

5. **Quyết định công nghệ (Decision Log):**
   - DEC-02: dùng OpenAI (gpt-6.2-sol chat, gpt-6-luna classify, text-embedding-3-small embed).
   - Có thể đổi sang Claude qua cấu hình (LlmClient hỗ trợ cả hai).

6. **Estimate dùng Story Point (Fibonacci: 1/2/3/5/8), 1 SP ≈ 1–2 giờ làm tập trung.**
