# HR & Time Off Assistant

**Module Odoo Community 17 — trợ lý hội thoại cho nghiệp vụ nghỉ phép**

Đồ án Chuyên đề Python · Kiến Vua × ITC · **Nhóm Hi5**

---

## Bài toán

Trong một doanh nghiệp vừa, quy chế nghỉ phép nằm rải rác ở file Word trên ổ chung, email thông báo và quy định miệng của từng phòng ban. Nhân viên muốn biết "nghỉ cưới được mấy ngày, có phải báo trước không, có bị trừ phép năm không" thì phải hỏi HR; HR trả lời lặp đi lặp lại cùng một câu hỏi. Khi cần nộp đơn, nhân viên phải tự mở menu Time Off, chọn đúng loại phép, tự kiểm tra số dư và tự đoán ngày mình chọn có trùng với đồng nghiệp hay không.

Hệ quả: đơn sai loại phép, đơn vượt số dư, đơn trùng lịch nhóm — và HR trở thành điểm nghẽn.

## Giải pháp

`hr_timeoff_assistant` là một addon Odoo bổ sung lớp giao tiếp bằng tiếng Việt đặt phía trên nghiệp vụ nghỉ phép sẵn có:

- **Tra cứu chính sách có trích dẫn** — truy hồi tri thức (RAG) trên kho tài liệu do HR nạp lên; mỗi câu trả lời kèm tên tài liệu và số trang để người đọc tự kiểm chứng.
- **Thao tác dữ liệu bằng hội thoại** — 11 công cụ nghiệp vụ cho phép trợ lý đọc số dư phép, kiểm tra xung đột lịch, lập đơn nghỉ và tra trạng thái đơn, luôn trong phạm vi quyền của chính người đang đăng nhập.
- **Con người quyết định** — trợ lý chỉ lập bản nháp và trình bày; mọi hành vi ghi dữ liệu đều phải có người bấm xác nhận, và mọi quyết định phê duyệt vẫn diễn ra trên giao diện Odoo chuẩn.

## Ranh giới với Odoo Community

Đây là câu hỏi đầu tiên mọi người đặt ra, nên trả lời ngay:

| Hạng mục | Odoo Community 17 đã có | Nhóm Hi5 xây thêm |
|---|---|---|
| Loại phép, phân bổ, đơn nghỉ, quy trình duyệt | Có đầy đủ (`hr_holidays`) | Không sửa — chỉ đọc và ghi qua ORM |
| Calendar, dashboard phép còn lại | Có | Không sửa |
| Tra cứu chính sách bằng ngôn ngữ tự nhiên | Không có | Kho tài liệu + lập chỉ mục vector + hỏi đáp có trích dẫn |
| Giao tiếp hội thoại tiếng Việt trong Odoo | Không có | Widget OWL ở systray |
| Thao tác nghiệp vụ qua hội thoại | Không có | 11 công cụ gọi bằng Function Calling, có bước xác nhận |
| Tóm tắt ngữ cảnh cho người duyệt | Không có | Bốn chỉ số tính bằng ORM, đăng vào chatter của đơn |
| Nhật ký và kiểm soát chi phí AI | Không có | Log từng lượt gọi, hạn mức tần suất, ngân sách token |

Nguyên tắc xuyên suốt: **không thay thế Odoo, mà làm cho Odoo dùng được bởi người không quen phần mềm.** Toàn bộ dữ liệu nghiệp vụ vẫn nằm trong bảng chuẩn của `hr_holidays`; gỡ module ra thì dữ liệu nghỉ phép còn nguyên.

## Kiến trúc

```
┌────────────────────────────────────────────────────────┐
│  Odoo Web Client                                        │
│  └── Chatbot Widget (OWL 2)                             │
└───────────────────────┬────────────────────────────────┘
                        │ RPC type='json', auth='user'
┌───────────────────────▼────────────────────────────────┐
│  ChatController                                         │
│  └── Orchestrator                                       │
│        ├── IntentRouter    (policy / data / ngoài phạm vi)
│        ├── RagService ─────► ChromaDB  (vector store)   │
│        ├── ToolRegistry ───► Odoo ORM  (hr, hr_holidays)│
│        └── LlmClient ──────► Google Gemini API          │
└───────────────────────┬────────────────────────────────┘
                        │
┌───────────────────────▼────────────────────────────────┐
│  PostgreSQL — dữ liệu nghiệp vụ, hội thoại, nhật ký     │
└────────────────────────────────────────────────────────┘
```

Luồng một lượt hội thoại: phân loại ý định → chọn nhánh tri thức hoặc nhánh công cụ → truy hồi hoặc gọi hàm → nếu hành động ghi dữ liệu thì dừng lại ở thẻ xác nhận → người dùng bấm xác nhận → tạo bản ghi `hr.leave`.

## Công nghệ

| Vai trò | Lựa chọn |
|---|---|
| Nền tảng | Odoo Community 17.0 |
| Ngôn ngữ | Python 3.10+ |
| Cơ sở dữ liệu | PostgreSQL 14+ |
| Giao diện | Odoo OWL 2 + SCSS |
| Điều phối AI | LangChain |
| Mô hình ngôn ngữ | Google Gemini (`gemini-1.5-flash`) |
| Embedding | Google `text-embedding-004`, 768 chiều |
| Vector store | ChromaDB 0.4+ |
| Đọc tài liệu | `pypdf`, `python-docx` |
| Đóng gói | Docker Compose |

## Yêu cầu hệ thống

- Docker Engine 24+ và Docker Compose v2, hoặc một bản Odoo 17 cài sẵn kèm PostgreSQL 14+
- Một khóa API Google Gemini (tạo miễn phí tại Google AI Studio)
- 4 GB RAM trống cho ba container

## Cài đặt

### 1. Lấy mã nguồn

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
```

### 2. Cấu hình biến môi trường

```bash
cp .env.example .env
```

Mở `.env` và điền `DB_PASSWORD`. Tệp `.env` đã nằm trong `.gitignore`, không bao giờ commit nó.

### 3. Khởi động

```bash
docker compose up -d
```

Ba container sẽ chạy: `odoo` (cổng 8069), `db` (PostgreSQL), `chroma` (cổng 8000).

### 4. Tạo cơ sở dữ liệu và cài module

1. Mở `http://localhost:8069`, tạo cơ sở dữ liệu mới.
2. Vào **Apps**, cài module **Time Off** (`hr_holidays`).
3. Bấm **Update Apps List**, tìm **HR & Time Off Assistant** và bấm **Install**.

Biểu tượng trợ lý xuất hiện ở thanh systray góc phải trên.

### 5. Cấu hình trợ lý

Vào **Settings → Nhân sự → Trợ lý nghỉ phép**:

| Tham số | Khuyến nghị |
|---|---|
| API key | Khóa Gemini của bạn |
| Mô hình | `gemini-1.5-flash` |
| Temperature | `0.3` — đủ tự nhiên mà vẫn bám sát ngữ cảnh |
| Hạn mức mỗi người mỗi giờ | `60` |
| Ngân sách token tháng | Tùy quy mô triển khai |

Bấm **Kiểm tra kết nối** để xác nhận cấu hình đúng trước khi mở cho người dùng.

### 6. Nạp tài liệu chính sách

Vào **Nhân sự → Cấu hình → Tài liệu chính sách**, tạo bản ghi mới, đính kèm tệp PDF hoặc DOCX (tối đa 20 MB, phải có lớp văn bản — bản scan ảnh không đọc được), rồi bấm **Lập chỉ mục**. Khi trạng thái chuyển sang `Đã lập chỉ mục` và `Số đoạn` lớn hơn 0 là tài liệu đã sẵn sàng.

## Sử dụng

### Nhân viên

| Hỏi | Trợ lý làm gì |
|---|---|
| "Nghỉ cưới được mấy ngày?" | Trích dẫn quy chế kèm tên tài liệu và số trang |
| "Tôi còn bao nhiêu phép?" | Bảng số dư theo từng loại phép, khớp với màn hình Time Off |
| "Tuần sau tôi nghỉ thứ hai đến thứ tư có sao không?" | Số ngày làm việc thực tế, ngày lễ trong khoảng, đồng nghiệp nghỉ trùng |
| "Tạo đơn nghỉ phép năm ngày 20 đến 22/12" | Lập thẻ xác nhận; đơn chỉ được tạo khi bạn bấm **Xác nhận gửi** |
| "Đơn của tôi duyệt chưa?" | Danh sách đơn kèm trạng thái và người đang chờ duyệt |
| "Lương tháng này bao nhiêu?" | Từ chối lịch sự — nằm ngoài phạm vi hỗ trợ |

### Quản lý

Khi một đơn chuyển sang chờ duyệt, hệ thống tự đăng vào chatter của đơn bốn chỉ số: số dư còn lại sau đơn, số lần nghỉ trong 90 ngày gần nhất, số đồng nghiệp cùng phòng nghỉ trùng ngày, và cảnh báo báo trước nếu có. Bốn chỉ số này tính bằng truy vấn ORM chứ không qua mô hình ngôn ngữ, nên con số luôn chính xác.

Hỏi trợ lý "Có đơn nào chờ tôi duyệt không?" để lấy danh sách. Việc phê duyệt thực hiện trên form đơn của Odoo — trợ lý không có và sẽ không bao giờ có chức năng duyệt hộ.

### Cán bộ nhân sự

Quản lý vòng đời tài liệu chính sách, xem báo cáo sử dụng (số lượt hỏi, phân bố ý định, tỷ lệ câu trả lời có nguồn), và rà soát các câu hỏi bị xếp ngoài phạm vi để phát hiện khoảng trống chính sách.

## Cấu trúc kho mã

Phần `docs/` và các tệp cấu hình đã có. Cây thư mục `hr_timeoff_assistant/` dưới đây là cấu trúc đích, được dựng dần qua Sprint 1 đến Sprint 5 theo lộ trình ở cuối trang.

```
hr-timeoff-assistant/
├── README.md
├── docker-compose.yml
├── .env.example
├── .gitignore
│
├── docs/
│   ├── SRS_HR_TimeOff_Assistant.docx    # Đặc tả yêu cầu phần mềm
│   ├── SRS_HR_TimeOff_Assistant.md
│   ├── SDS_HR_TimeOff_Assistant.docx    # Đặc tả thiết kế phần mềm
│   └── SDS_HR_TimeOff_Assistant.md
│
└── hr_timeoff_assistant/
    ├── __manifest__.py
    ├── models/          # định nghĩa dữ liệu và ràng buộc
    ├── services/        # toàn bộ logic AI
    │   └── tools/       # 11 công cụ nghiệp vụ
    ├── controllers/     # endpoint JSON
    ├── security/        # ACL và record rule
    ├── views/           # form, list, settings, menu
    ├── data/            # cron, dữ liệu công cụ, dữ liệu demo
    ├── static/src/      # component OWL, SCSS, template
    └── tests/           # TransactionCase và HttpCase
```

Ba thư mục `models/`, `services/`, `controllers/` tách bạch có chủ đích: `models/` chỉ chứa định nghĩa dữ liệu, `services/` chứa logic AI và không import view hay controller, `controllers/` chỉ nhận và trả dữ liệu. Nhờ vậy lớp AI kiểm thử được độc lập bằng đối tượng giả lập, và toàn bộ bộ test chạy không cần internet.

## Nguyên tắc thiết kế

1. **Odoo là nguồn sự thật duy nhất** — không tạo bảng song song lưu số dư phép hay bản sao đơn nghỉ.
2. **AI đề xuất, con người quyết định** — mọi lệnh ghi vào `hr.leave` đi qua đúng một điểm vào, và điểm đó chỉ chạy khi người dùng bấm nút.
3. **Không có căn cứ thì nói không có** — khi độ tin cậy truy hồi dưới ngưỡng, hệ thống dừng trước bước sinh văn bản thay vì để mô hình tự xoay xở.
4. **Quyền của trợ lý là quyền của người dùng** — mọi truy vấn chạy qua `self.env` của người đang đăng nhập, không dùng `sudo()` để đọc dữ liệu nhân sự.
5. **Dịch vụ ngoài có thể chết bất cứ lúc nào** — mọi lệnh gọi mạng có thời gian chờ cứng và một câu trả lời dự phòng cụ thể; Gemini hay ChromaDB sập thì Odoo vẫn chạy.
6. **Logic AI tách khỏi logic Odoo** — xem phần cấu trúc kho mã ở trên.
7. **Mọi lượt gọi đều để lại dấu vết** — nhưng nhật ký không lưu thông tin định danh cá nhân.

## Kiểm thử

```bash
docker compose exec odoo odoo -d <tên_db> \
  -i hr_timeoff_assistant --test-enable --stop-after-init
```

Bộ kiểm thử dùng một `FakeLlmClient` thay cho Gemini nên chạy nhanh, không tốn token và không cần internet. Các nhóm ca quan trọng nhất:

- `test_security.py` — kiểm thử chéo tài khoản: người dùng A không đọc được bất cứ thứ gì của B qua mọi đường dẫn.
- `test_draft_flow.py` — gọi xác nhận hai lần chỉ tạo đúng một đơn; bản nháp quá 15 phút bị từ chối.
- `test_tools.py` — số liệu trợ lý trả về khớp 100% với màn hình Time Off.
- `test_rag.py` — dưới ngưỡng tin cậy thì không gọi mô hình sinh văn bản.

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [SRS](docs/SRS_HR_TimeOff_Assistant.docx) | 58 yêu cầu chức năng thuộc 11 EPIC, 8 use case chi tiết, 20 yêu cầu phi chức năng định lượng, 12 quy tắc nghiệp vụ, ma trận truy vết, tiêu chí nghiệm thu, quản trị rủi ro |
| [SDS](docs/SDS_HR_TimeOff_Assistant.docx) | Kiến trúc 5 lớp, thiết kế model và cơ sở dữ liệu tới từng cột, pipeline AI, thiết kế giao diện, bảo mật và mô hình đe dọa, xử lý lỗi, triển khai, thiết kế kiểm thử |

Cả hai tài liệu có kèm bản Markdown trong cùng thư mục để xem trực tiếp trên GitHub.

## Lộ trình

| Sprint | Tuần | Mục tiêu | Trạng thái |
|---|---|---|---|
| Sprint 0 | 1 | Khởi tạo, dựng môi trường, chốt backlog, SRS | Hoàn thành |
| Sprint 1 | 2–3 | Khung module, 8 model, ACL và record rule | Đang làm |
| Sprint 2 | 4–5 | Widget hội thoại, controller, phân loại ý định | Chưa bắt đầu |
| Sprint 3 | 6–7 | Quản trị tài liệu, lập chỉ mục, truy hồi tri thức | Chưa bắt đầu |
| Sprint 4 | 8–9 | 11 công cụ nghiệp vụ, luồng xác nhận hai bước | Chưa bắt đầu |
| Sprint 5 | 10–11 | Hỗ trợ phê duyệt, nhật ký, báo cáo, tối ưu | Chưa bắt đầu |
| Sprint Release | 12 | Kiểm thử toàn diện, đóng gói, nghiệm thu | Chưa bắt đầu |

## Phạm vi loại trừ

Chấm công và tính lương; tự động phê duyệt đơn (loại trừ có chủ đích, không phải hạn chế kỹ thuật); tích hợp hệ thống nhân sự bên thứ ba; ứng dụng di động riêng; ngôn ngữ ngoài tiếng Việt và tiếng Anh; fine-tuning mô hình riêng.

## Nhóm Hi5

| Vai trò | Phụ trách |
|---|---|
| Trưởng nhóm, Backend Odoo | Khung module, model, phân quyền, công cụ nghiệp vụ |
| AI Engineer | Phân loại ý định, pipeline RAG, Function Calling, prompt |
| Frontend & Integration | Widget OWL, thẻ xác nhận, hỗ trợ phê duyệt, đóng gói |
| Dữ liệu & QA | Quản trị tài liệu, bộ câu hỏi kiểm thử, nghiệp vụ nghỉ phép, báo cáo |

## Giấy phép

LGPL-3.0 — tương thích với giấy phép của Odoo Community.
