# HR & Time Off Assistant

**Module Odoo 19.0 Community — trợ lý hội thoại cho nghiệp vụ nghỉ phép**

Đồ án Chuyên đề Python · Kiến Vua × ITC · **Nhóm Hi5**

---

## Bài toán

Trong một doanh nghiệp vừa, quy chế nghỉ phép nằm rải rác ở file Word trên ổ chung, email thông báo và quy định miệng của từng phòng ban. Nhân viên muốn biết "nghỉ cưới được mấy ngày, có phải báo trước không, có bị trừ phép năm không" thì phải hỏi HR; HR trả lời lặp đi lặp lại cùng một câu hỏi. Khi cần nộp đơn, nhân viên phải tự mở menu Time Off, chọn đúng loại phép, tự kiểm tra số dư và tự đoán ngày mình chọn có trùng với đồng nghiệp hay không.

Hệ quả: đơn sai loại phép, đơn vượt số dư, đơn trùng lịch nhóm — và HR trở thành điểm nghẽn.

## Giải pháp

`hr_timeoff_assistant` là một addon Odoo bổ sung lớp giao tiếp bằng tiếng Việt đặt phía trên nghiệp vụ nghỉ phép sẵn có:

- **Tra cứu chính sách có trích dẫn** — truy hồi tri thức (RAG) trên kho tài liệu do HR nạp lên; mỗi câu trả lời kèm tên tài liệu và số trang để người đọc tự kiểm chứng.
- **Thao tác dữ liệu bằng hội thoại** — các công cụ nghiệp vụ cho phép trợ lý đọc số dư phép, kiểm tra xung đột lịch, lập đơn nghỉ, tra trạng thái và rút đơn đang chờ duyệt, luôn trong phạm vi quyền của chính người đang đăng nhập.
- **Con người quyết định** — trợ lý chỉ lập bản nháp và trình bày; mọi hành vi ghi dữ liệu đều phải có người bấm xác nhận, và mọi quyết định phê duyệt vẫn diễn ra trên giao diện Odoo chuẩn.

## Ranh giới với Odoo Community

| Hạng mục | Odoo 19 Community đã có | Nhóm Hi5 xây thêm |
|---|---|---|
| Loại phép, cấp phép, đơn nghỉ, quy trình duyệt | Có đầy đủ (`hr_holidays`) | Không sửa — chỉ đọc và ghi qua ORM bằng quyền người dùng |
| Kiểm tra vượt số dư, trùng ngày, quyền duyệt | Có (đã chạy thử, xem `docs/research/Feasibility_POC.md`) | Không viết lại; chỉ diễn giải lỗi sang tiếng Việt |
| Tra cứu quy chế bằng ngôn ngữ tự nhiên | Không có | Kho tài liệu + chỉ mục vector + hỏi đáp có trích dẫn |
| Giao tiếp hội thoại tiếng Việt trong Odoo | Không có | Widget OWL ở systray |
| Thao tác nghiệp vụ qua hội thoại | Không có | Công cụ gọi bằng Function Calling, có bước xác nhận |
| Tóm tắt ngữ cảnh cho người duyệt | Không có | Bốn chỉ số tính bằng ORM, đăng vào chatter của đơn |
| Nhật ký và kiểm soát chi phí AI | Không có | Nhật ký từng lượt gọi, hạn mức tần suất |

Toàn bộ dữ liệu nghiệp vụ vẫn nằm trong bảng chuẩn của `hr_holidays`; gỡ module ra thì dữ liệu nghỉ phép còn nguyên.

## Kiến trúc

```
┌────────────────────────────────────────────────────────┐
│  Odoo Web Client                                        │
│  └── Chatbot Widget (OWL)                               │
└───────────────────────┬────────────────────────────────┘
                        │ route type='jsonrpc', auth='user'
┌───────────────────────▼────────────────────────────────┐
│  ChatController                                         │
│  └── Orchestrator                                       │
│        ├── IntentRouter    (quy chế / dữ liệu / ngoài phạm vi)
│        ├── RagService ─────► embedding, ChromaDB (dịch vụ riêng)
│        ├── ToolRegistry ───► Odoo ORM  (hr, hr_holidays)│
│        └── LlmClient ──────► DeepSeek API               │
└───────────────────────┬────────────────────────────────┘
                        │
┌───────────────────────▼────────────────────────────────┐
│  PostgreSQL — dữ liệu nghiệp vụ, hội thoại, nhật ký     │
└────────────────────────────────────────────────────────┘
```

Một lượt hội thoại: phân loại ý định → nhánh tri thức hoặc nhánh công cụ → truy hồi hoặc gọi hàm → nếu cần ghi dữ liệu thì dừng ở thẻ xác nhận → người dùng bấm xác nhận → tạo bản ghi `hr.leave` ở trạng thái chờ duyệt.

## Công nghệ

| Vai trò | Lựa chọn | Phiên bản |
|---|---|---|
| Nền tảng | Odoo Community | 19.0 (ảnh `odoo:19.0`; không dùng `latest` vì đang là 20.0) |
| Ngôn ngữ | Python | 3.12 trong ảnh Docker; Odoo 19 hỗ trợ 3.10–3.14 |
| Cơ sở dữ liệu | PostgreSQL | 16 |
| Giao diện | OWL + SCSS | đi kèm Odoo 19 |
| Mô hình ngôn ngữ | DeepSeek (chat) | theo DEC-15 trong `docs/design/Decision_Log.md` |
| Embedding | `intfloat/multilingual-e5-small` chạy trong Docker (Text Embeddings Inference), không cần khóa | 384 chiều, theo DEC-18 |
| Vector store | ChromaDB (máy chủ) + `chromadb-client` | 1.5.9 |
| Đọc tài liệu | `python-docx` (DOCX); `pypdf` có sẵn trong Odoo (PDF) | 1.2.0 |
| Đóng gói | Docker Compose + `Dockerfile` kế thừa `odoo:19.0` | |

## Yêu cầu hệ thống

- Docker Engine và Docker Compose v2
- Một khóa API DeepSeek cho phần chat (DEC-15). Phần tra quy chế không cần khóa (DEC-18). Mỗi nhóm tự đăng ký, tự chịu chi phí
- 5 GB RAM trống cho bốn container (dịch vụ `embedding` dùng khoảng 1,2 GB)
- Lần đầu tải thêm khoảng 730 MB cho dịch vụ `embedding`: ảnh Docker 240 MB, mô hình 490 MB

## Cài đặt

> Đã dựng thử trên Docker Desktop (Windows 11) ngày 15/12/2026: ảnh build được, `db`, `chroma`, `odoo` chạy, Odoo tại `localhost:8069` (POC-15, `docs/research/Feasibility_POC.md`). Phần cài module chờ HTA-03. Nếu một bước dưới đây không chạy, ghi lỗi vào Jira và báo vùng 05.

### 1. Lấy mã nguồn

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
```

### 2. Cấu hình biến môi trường

```bash
cp .env.example .env
```

Mở `.env`, điền `DB_PASSWORD` và `DEEPSEEK_API_KEY`, để `AI_PROVIDER=deepseek`. Không cần `OPENAI_API_KEY`. Máy Mac chip M điền thêm `EMBED_IMAGE_TAG=cpu-arm64-1.10`. Tệp `.env` nằm trong `.gitignore`, không bao giờ commit.

**Đã có `.env` từ trước:** sửa `AI_PROVIDER=openai` thành `AI_PROVIDER=deepseek`, thêm dòng `DEEPSEEK_API_KEY=`, rồi chạy `docker compose up -d` để container nhận giá trị mới.

Thử khóa (dùng được cả trong PowerShell lẫn Terminal của macOS, Linux):

```bash
docker compose run --rm --no-deps -v "${PWD}/tools:/mnt/tools" odoo python3 /mnt/tools/thu_deepseek_that.py
```

Dòng cuối là `ĐẠT` thì khóa dùng được.

### 3. Khởi động

```bash
docker compose up -d --build
```

Bốn container: `odoo` (cổng 8069), `db` (PostgreSQL 16), `chroma` (cổng 8000), `embedding` (tạo vector, không mở cổng ra ngoài).

Lần đầu, `embedding` cần vài phút để tải mô hình; Odoo và phần chat dùng được ngay trong lúc chờ. Kiểm tra phần này (không cần khóa nào):

```bash
docker compose run --rm --no-deps -v "${PWD}/tools:/mnt/tools" odoo python3 /mnt/tools/thu_embedding.py
```

Script tự chờ mô hình tải xong, rồi thử 50 câu hỏi vàng trên quy chế mẫu. Dòng cuối là `ĐẠT` thì phần tra quy chế chạy đúng trên máy bạn.

### 4. Tạo cơ sở dữ liệu và cài module

1. Mở `http://localhost:8069`, tạo cơ sở dữ liệu mới.
2. Vào **Settings → Users & Companies → Companies**, đổi **Country** của công ty thành **Vietnam** (dữ liệu mẫu của Odoo để United States). Vào lịch làm việc của công ty, đổi múi giờ thành **Asia/Ho_Chi_Minh**. Thiếu một trong hai thì ngày lễ không tự nạp. Đổi quốc gia **trước khi tạo loại phép**: xem lỗi bên dưới.
3. Vào **Apps**, bấm **Update Apps List**, tìm **HR & Time Off Assistant**, bấm **Install**. Module tự cài `hr_holidays` theo `depends`.

Hoặc bằng dòng lệnh:

```bash
docker compose run --rm odoo odoo -d hta -i hr_timeoff_assistant --stop-after-init
```

Cài bằng dòng lệnh, hoặc đã cài rồi mới đổi quốc gia và múi giờ: vào **Time Off → Configuration → Public Holidays**, bấm **Nạp ngày lễ Việt Nam**, hoặc cập nhật module (`-u hr_timeoff_assistant`).

**Odoo báo "The company country cannot be changed while time off leaves or allocations with the country exist".** Loại phép tạo lúc công ty còn ở United States được Odoo gắn luôn quốc gia đó. Khi loại phép ấy đã có đơn nghỉ hoặc đã cấp phép thì Odoo không cho đổi quốc gia công ty. Cách xử lý, không mất đơn hay số phép nào:

1. Bỏ quốc gia trên các loại phép đang gắn với quốc gia hiện tại của công ty. Lệnh chạy được trên PowerShell, Git Bash và macOS; thay `hta` bằng tên cơ sở dữ liệu của bạn:

   ```bash
   echo "env['hr.leave.type'].with_context(active_test=False).search([('country_id', '=', env.company.country_id.id)]).write({'country_id': False}); env.cr.commit()" | docker compose run --rm -T odoo odoo shell -d hta --no-http
   ```

2. Đổi **Country** của công ty thành **Vietnam** như bước 2.
3. Bấm **Nạp ngày lễ Việt Nam** như trên.

Loại phép để trống quốc gia vẫn dùng bình thường.

Kiểm tra: tạo đơn nghỉ ngày 01/01/2027 phải bị từ chối. Nếu vẫn tạo được, mở **Settings → Nhân viên → Trợ lý nghỉ phép**: trang này báo công ty đang thiếu bước nào.

### 5. Cấu hình trợ lý

Vào **Settings → Trợ lý nghỉ phép**: nhà cung cấp, khóa API (nếu không đặt trong `.env`), mô hình, temperature, số token đầu ra tối đa, ngưỡng tương đồng (nên giữ mức đề xuất hiện ngay bên dưới ô), hạn mức mỗi người mỗi giờ (mặc định 60), ngưỡng cảnh báo nhiều người cùng phòng nghỉ một ngày (mặc định 30%). Bấm **Kiểm tra kết nối**.

### 6. Nạp tài liệu quy chế

Vào **Nhân sự → Cấu hình → Tài liệu chính sách**, tạo bản ghi, đính kèm tệp **DOCX** (tối đa 20 MB), bấm **Lập chỉ mục**. Có thể thử bằng `tools/eval/fixtures/quy_che_mau.docx`. PDF chỉ dùng khi đã xem trước các đoạn tách ra: thử nghiệm cho thấy PDF tiếng Việt có thể bị vỡ dấu khi trích văn bản (POC-13).

## Sử dụng

| Ai | Hỏi | Trợ lý làm gì |
|---|---|---|
| Nhân viên | "Nghỉ cưới được mấy ngày?" | Trích quy chế kèm tên tài liệu, mục, trang; không có căn cứ thì nói không có |
| Nhân viên | "Tôi còn bao nhiêu phép?" | Số dư theo từng loại phép, lấy từ chính hàm của Odoo nên khớp màn hình Time Off |
| Nhân viên | "Thứ hai tuần sau nghỉ phép năm 2 ngày" | Kiểm tra trùng lịch, ngày lễ; lập thẻ xác nhận; đơn chỉ được tạo khi bấm **Xác nhận** |
| Nhân viên | "Đơn của tôi duyệt chưa?" | Danh sách đơn kèm trạng thái |
| Quản lý | "Có đơn nào chờ tôi duyệt không?" | Đơn của cấp dưới kèm bốn chỉ số; duyệt vẫn làm trên form đơn của Odoo |
| Bất kỳ ai | "Lương tháng này bao nhiêu?" | Từ chối lịch sự — ngoài phạm vi |

## Cấu trúc kho mã

```
hr-timeoff-assistant/
├── README.md
├── AGENTS.md                  # quy tắc cho tác tử lập trình AI và người mới (docs/AGENTS.md cho tài liệu)
├── CLAUDE.md                  # Claude Code đọc tệp này; chỉ nạp lại AGENTS.md
├── Dockerfile                 # odoo:19.0 + thư viện của module
├── docker-compose.yml
├── .env.example
├── docs/
│   ├── requirements/          # Project Brief, SRS
│   ├── business/              # Business Analysis & Workflow
│   ├── research/              # Odoo, AI, Feasibility & POC, evidence/
│   ├── design/                # SDS (kiến trúc + tích hợp AI), Decision Log
│   ├── planning/              # MVP & Scope, Backlog & Plan, backlog.csv, phân công
│   └── testing/               # Testing Strategy
├── report/                    # thuyết trình: Hi5_Thuyet_trinh.pptx, MUST_HAVE_Hi5 (.md, .docx, _slides.pdf, _slides.pptx)
├── tools/poc/                 # script thử nghiệm (không thuộc module)
└── hr_timeoff_assistant/      # module Odoo — khung module dựng từ buổi 5
    ├── controllers/, models/, security/, views/, static/   # phần Odoo bắt buộc để ở gốc module
    └── services/              # kiến trúc hexagonal (DEC-14), xem docs/design/Huong_Dan_Hexagonal.md
        ├── domain/            # luật nghiệp vụ, Python thuần (leave_rules, date_normalizer…)
        ├── ports/             # cổng: lõi cần gì từ bên ngoài
        ├── application/       # các bước xử lý một lượt hỏi, công cụ của trợ lý
        ├── adapters/          # cài đặt cổng bằng Odoo, AI, kho vector
        └── bootstrap.py       # nơi duy nhất lắp cổng với cài đặt
```

## Kiểm thử

Một lệnh chạy đủ ba phần như CI — `ruff`, test thuần Python, test trong Odoo — trên Windows, macOS hay Linux:

```bash
python tools/run_tests.py --setup   # lần đầu: tạo .venv, cài ruff, bật hook kiểm tra commit
python tools/run_tests.py           # các lần sau; thêm --fast nếu chưa mở Docker
```

Trên Windows có thể bấm đúp `tools\run_tests.cmd`. Cần Python 3.10 trở lên (nhóm dùng 3.12) và Docker Desktop cho phần Odoo. Chạy riêng từng phần, hoặc riêng một nhóm test (`--tags hta_audit`), xem `AGENTS.md` mục 9.4.

Chạy tay phần lõi Python thuần (không cần Docker), đúng như script làm:

```bash
cd hr_timeoff_assistant && python -m unittest discover -s services/tests -t .
cd hr_timeoff_assistant/services/domain && python -m unittest discover -s leave_rules/tests -t .
```

Kiểm thử tự động dùng `FakeLlmClient`, không gọi API thật, không tốn token. Chiến lược đầy đủ ở `docs/testing/Testing_Strategy.md`.

## Tài liệu và chủ sở hữu

| Tài liệu | Đường dẫn | Vùng chủ sở hữu | Thành viên |
|---|---|---|---|
| Project Brief | `docs/requirements/Project_Brief.md` | 02 — Business & Product | Khiêm |
| SRS | `docs/requirements/SRS_HR_TimeOff_Assistant.md` | 02 — Business & Product | Khiêm |
| Business Analysis & Workflow | `docs/business/Business_Analysis.md` | 02 — Business & Product | Khiêm |
| Rule ngày lễ và phép năm | `docs/business/rule-ngay-le-va-phep-nam.md` | 03 — Architecture | Đô |
| Odoo Technical Research | `docs/research/Odoo_Technical_Research.md` | 03 — Architecture | Đô |
| AI & Chatbot Research | `docs/research/AI_Chatbot_Research.md` | 03 — Architecture | Đô |
| Technical Feasibility & POC | `docs/research/Feasibility_POC.md` | 03 — Architecture | Đô |
| Solution Architecture + AI Integration Design | `docs/design/SDS_HR_TimeOff_Assistant.md` | 03 — Architecture | Đô |
| Decision Log | `docs/design/Decision_Log.md` | 03 — Architecture | Đô |
| MVP & Scope | `docs/planning/MVP_Scope.md` | 02 — Business & Product | Khiêm |
| Backlog & Project Plan | `docs/planning/Backlog_Plan.md` | 01 — Team Leader & Delivery | Đức |
| Quy trình Development (nhận task → Done) | `docs/planning/Quy_Trinh_Development.md` | 01 — Team Leader & Delivery | Đức (Đô soạn) |
| Testing Strategy | `docs/testing/Testing_Strategy.md` | 04 — Quality & Verification | Đức |
| Hướng dẫn cho AI | `AGENTS.md`, `docs/AGENTS.md`, `CLAUDE.md` | 03 — Architecture | Đô |
| README, môi trường | `README.md`, `Dockerfile`, `docker-compose.yml` | 05 — Odoo Module & Release | Tín |

**Trước khi nhận task đầu tiên, mọi thành viên đọc `docs/planning/Quy_Trinh_Development.md`**: chín bước từ lúc nhận ticket trên Jira đến lúc ticket sang Done, mẫu mô tả Pull Request, Definition of Done.

Mỗi tài liệu có bản `.docx` cùng tên trong cùng thư mục để in và nộp. Chủ sở hữu là người chịu trách nhiệm chính và trả lời mentor về tài liệu đó; mọi thành viên vẫn viết mã và review chéo.

## Lộ trình

| Buổi | Mục tiêu |
|---|---|
| 1–4 | Nghiên cứu, yêu cầu, thiết kế, kế hoạch — nộp trước 13/12/2026 |
| 5–6 | Khung module, model, phân quyền, CI |
| 7–8 | Widget hội thoại, controller, phân loại ý định |
| 9–10 | Tài liệu quy chế, chỉ mục, hỏi đáp có trích dẫn |
| 11–13 | Công cụ nghiệp vụ, luồng xác nhận — MVP chạy đầu cuối |
| 14–15 | Hỗ trợ phê duyệt, lọc dữ liệu, nhật ký |
| 16–17 | Kiểm thử chéo tài khoản, đánh giá chất lượng, đường lỗi |
| 18 | Đóng gói, cài trên máy sạch |
| 19 | Demo và bảo vệ |

## Nhóm Hi5

| Vùng trách nhiệm | Thành viên |
|---|---|
| 01 — Team Leader & Delivery | Đức (trưởng nhóm) |
| 02 — Business & Product | Khiêm |
| 03 — Architecture | Đô |
| 04 — Quality & Verification | Đức (kiêm). Hiếu phụ trách tới 12/2026 |
| 05 — Odoo Module, Deployment & Release | Tín |

## Phạm vi loại trừ

Tự động duyệt hoặc từ chối đơn; hủy đơn đã duyệt qua trợ lý; chấm công, tính lương; tích hợp hệ thống nhân sự khác; ứng dụng di động riêng; giọng nói; huấn luyện mô hình riêng; tính năng Odoo Enterprise.

## Giấy phép

LGPL-3.0 — tương thích với giấy phép của Odoo Community.
