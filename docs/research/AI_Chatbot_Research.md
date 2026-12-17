# AI & Chatbot Research — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đô — vùng 03, Architecture (phối hợp với Khiêm, vùng 02, về nội dung câu trả lời) |
| Phiên bản | 1.0 — 10/12/2026 |
| Baseline môn học | OpenAI hoặc Claude API (D3 slide 7) |
| Ngày tra cứu tài liệu nhà cung cấp | 10/12/2026 |
| Tác giả | Đô (vùng 03) |
| Người đóng góp | Khiêm (vùng 02) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 10/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Gắn DEC-02, DEC-06, trỏ tới D3 slide 7, tài liệu chính thức nhà cung cấp ở mục 9 |
| **Understandable** | ✔ | Bảng "LLM làm gì / Odoo làm gì" rõ ràng, so sánh nhà cung cấp bằng bảng |
| **Actionable** | ✔ | Chốt mô hình cụ thể, cách gọi, bảng lỗi và phản ứng, giới hạn token |
| **Verifiable** | ✔ | Giá có ngày tra, mô hình có tên phiên bản, bảng lỗi có mã cụ thể |
| **Maintainable** | ✔ | Ghi rõ "giá có thể đổi, trước khi nạp tiền phải xem lại", chủ sở hữu rõ |

Tài liệu trả lời câu hỏi của D3: việc nào thật sự cần mô hình ngôn ngữ, việc nào phải để Python và Odoo làm, chọn nhà cung cấp nào, gọi công cụ ra sao, và khi mô hình sai hoặc dịch vụ hỏng thì hệ thống phản ứng thế nào. Số liệu về nhà cung cấp lấy từ trang tài liệu chính thức ở mục 9, ghi rõ ngày tra. Giá có thể đổi; trước khi nạp tiền phải xem lại.

## 1. Việc nào cần LLM, việc nào không

Nguyên tắc: mô hình chỉ làm phần cần hiểu ngôn ngữ. Mọi thứ có câu trả lời đúng duy nhất — số dư, số ngày, quyền — do Odoo tính.

| Việc | Ai làm | Lý do |
|---|---|---|
| Hiểu câu hỏi tiếng Việt, xếp vào nhóm `policy_query` / `data_action` / `out_of_scope` | LLM (mô hình nhỏ) | Câu hỏi tự do, nhiều cách nói |
| Rút ngày tháng, loại phép từ câu nói ("thứ hai tuần sau nghỉ 2 hôm") | LLM điền tham số công cụ | Ngôn ngữ tự nhiên |
| Chuẩn hóa ngày tương đối thành ngày cụ thể | Python, theo múi giờ người dùng | LLM hay tính sai thứ trong tuần |
| Tính số dư phép | Odoo `get_allocation_data()` | Có quy tắc cộng dồn, hết hạn (Odoo Research mục 2.2) |
| Tính số ngày nghỉ theo lịch làm việc, trừ lễ | Odoo khi tạo `hr.leave` | `_get_durations()` |
| Kiểm tra vượt số dư, trùng lịch | Odoo `_check_validity`, `_check_date` | Đã có sẵn và đã chạy thử (POC-04, POC-05) |
| Kiểm tra quyền | Odoo ACL và record rule | Mô hình không được quyết định quyền |
| Trả lời câu hỏi quy chế | LLM, **chỉ dựa trên đoạn tài liệu truy hồi được** | Cần diễn đạt lại, nhưng không được bịa |
| Quyết định có trả lời hay từ chối khi tài liệu không đủ | Python, theo ngưỡng tương đồng | Không để mô hình tự đánh giá độ chắc chắn |
| Ghi dữ liệu (tạo, rút đơn) | Python sau khi người dùng bấm xác nhận | Human-in-the-Loop |
| Phê duyệt đơn | Con người, trên giao diện Odoo | Ngoài phạm vi trợ lý (BR-01) |

## 2. So sánh hai nhà cung cấp trong baseline

### 2.1. Mô hình và giá

| | OpenAI | Anthropic (Claude) |
|---|---|---|
| Mô hình cân bằng, dùng cho câu trả lời và chọn công cụ | `gpt-6.2-sol`: 2 USD / 10 USD mỗi triệu token vào/ra, ngữ cảnh 1,05 triệu token | `claude-sonnet-5-5`: 2 USD / 10 USD, ngữ cảnh 1 triệu token |
| Mô hình nhỏ, dùng phân loại ý định | `gpt-6-luna`: 0,10 USD / 0,50 USD | `claude-haiku-5-5`: từ 0,10 USD / 0,50 USD |
| Độ dài đầu ra tối đa | 128 nghìn token | 128 nghìn token |
| Embedding | Có: `text-embedding-3-small` (1536 chiều, tối đa 8192 token đầu vào) | **Không có**. Tài liệu Anthropic giới thiệu Voyage AI (`voyage-4`, `voyage-4-lite`…) — một nhà cung cấp và một khóa API khác |
| Chi phí ẩn khi gọi công cụ | Định nghĩa công cụ tính vào token đầu vào | Định nghĩa công cụ tính vào token đầu vào, cộng thêm prompt hệ thống cho tool use: 286 token (`tool_choice` auto) hoặc 406 token (any/tool) với dòng mô hình 5.5 |

Giá embedding `text-embedding-3-small`: trang tài liệu chỉ ghi khoảng 62.500 trang mỗi USD với giả định 800 token/trang, tức khoảng 0,02 USD mỗi triệu token. Con số này do nhóm tự quy đổi.

### 2.2. Gọi công cụ (Function Calling / Tool Use)

| | OpenAI (Responses API) | Claude (Messages API) |
|---|---|---|
| Khai báo | `type: "function"`, `name`, `description`, `parameters` (JSON Schema), `strict` | `name`, `description`, `input_schema` (JSON Schema), `strict` |
| Mô hình yêu cầu gọi | Phần tử `type: "function_call"` có `call_id`, `arguments` **là chuỗi JSON** phải tự parse | `stop_reason = "tool_use"`, khối `tool_use` có `id`, `name`, `input` **là object** |
| Trả kết quả | Phần tử `function_call_output` với `call_id`, `output` | Khối `tool_result` với `tool_use_id`, `content` trong lượt `user` |
| Ép gọi / cấm gọi | `tool_choice`: `auto`, `required`, `none`, một hàm cụ thể, `allowed_tools` | `tool_choice`: `auto`, `any`, `tool`, `none` |
| Tắt gọi song song | `parallel_tool_calls: false` | `disable_parallel_tool_use: true` trong `tool_choice` |
| Bảo đảm đúng schema | `strict: true`; mọi object phải có `additionalProperties: false`, mọi trường phải nằm trong `required`, trường tùy chọn khai báo kiểu `["string", "null"]` | `strict: true` |

Hai nhà cung cấp có cơ chế tương đương. Khác biệt chủ yếu nằm ở định dạng, nên thiết kế dùng một lớp `LlmClient` với hai cài đặt `OpenAIClient` và `ClaudeClient`; phần còn lại của module không biết đang dùng nhà cung cấp nào.

Tài liệu Anthropic lưu ý mô hình không phải lúc nào cũng điền đủ tham số bắt buộc, nhất là khi câu hỏi mơ hồ. Đây là lý do phía máy chủ vẫn kiểm tra tham số dù đã bật `strict` (mục 6).

### 2.3. Đề xuất (DEC-02, chờ nhóm xác nhận)

Đề xuất dùng **OpenAI**: một khóa API dùng chung cho cả sinh câu trả lời lẫn embedding. Chọn Claude thì vẫn cần thêm một nhà cung cấp embedding, tức hai khóa, hai tài khoản thanh toán và hai chỗ có thể hỏng. Về giá và khả năng gọi công cụ, hai bên ngang nhau ở mức mô hình nhóm định dùng.

Điều chưa biết: chất lượng tiếng Việt và độ ổn định khi điền tham số của hai mô hình **chưa được chạy thử**, vì máy làm POC không có khóa API. Thử nghiệm POC-14 trong `Feasibility_POC.md` phải chạy xong trước khi chốt. Nếu Claude cho kết quả tốt hơn rõ rệt trên bộ câu hỏi mẫu, nhóm đổi lựa chọn và chấp nhận thêm khóa embedding. Nhờ lớp `LlmClient`, đổi nhà cung cấp chỉ là đổi cấu hình.

## 3. Thiết kế prompt

Ba prompt tách riêng, lưu thành tệp trong `services/prompts/` để review được trong Pull Request.

| Prompt | Mô hình | Đầu vào | Đầu ra |
|---|---|---|---|
| Phân loại ý định | nhỏ | Câu hỏi hiện tại + 2 lượt gần nhất | Một trong ba nhãn, dạng JSON có schema |
| Trả lời quy chế (RAG) | cân bằng | Tối đa 5 đoạn tài liệu kèm tên tệp, số trang | Câu trả lời ngắn + danh sách trích dẫn |
| Điều phối công cụ | cân bằng | Lịch sử rút gọn + danh sách công cụ người dùng được phép dùng | Lời gọi công cụ hoặc câu trả lời |

Các ràng buộc ghi cứng trong prompt hệ thống: chỉ dùng thông tin trong ngữ cảnh được cung cấp; không có căn cứ thì nói không có căn cứ; không hứa phê duyệt; không suy đoán số dư hay số ngày; xưng hô "anh/chị".

Ngày hiện tại và múi giờ người dùng được chèn vào prompt điều phối mỗi lượt, vì mô hình không biết hôm nay là ngày nào.

## 4. Luồng hội thoại và trạng thái

| Thành phần | Lưu ở đâu | Gửi cho mô hình |
|---|---|---|
| Phiên hội thoại | Model `hr.timeoff.assistant.conversation` | Không |
| Tin nhắn | Model `hr.timeoff.assistant.message` | 6 tin gần nhất, đã lọc khóa nhạy cảm |
| Bản nháp đơn chờ xác nhận | Model `hr.timeoff.assistant.draft`, hết hạn sau 15 phút | Chỉ mã bản nháp và tóm tắt |
| Kết quả công cụ | Không lưu nguyên văn | Có, sau khi lọc |

Mô hình không giữ trạng thái giữa các lần gọi; mỗi lượt module gửi lại phần lịch sử cần thiết. Phiên tự đóng sau 24 giờ không hoạt động.

## 5. Ngữ cảnh gửi đi và không gửi đi

Được gửi: câu hỏi của người dùng, đoạn tài liệu quy chế, tên loại phép, ngày, số ngày, trạng thái đơn.

Không bao giờ gửi: họ tên đầy đủ, email, số điện thoại, `identification_id`, `ssnid`, `passport_id`, `bank_account_ids`, `primary_bank_account_id`, `wage`, lý do nghỉ (`private_name`). Hàm `sanitize()` lọc trên mọi kết quả công cụ trước khi đưa vào prompt (SDS mục 5.5). Tên trường đã đối chiếu với Odoo 19 (Odoo Research mục 2.4).

Chính sách lưu giữ dữ liệu của nhà cung cấp chưa được nhóm đọc và đối chiếu; vì vậy nhóm không gửi dữ liệu nhân sự thật, toàn bộ dữ liệu demo là dữ liệu giả.

## 6. Kiểm soát lời gọi công cụ phía máy chủ

Mô hình chỉ **đề nghị**. Trình tự trong `Orchestrator`:

1. Chỉ khai báo cho mô hình những công cụ đang bật **và** người dùng có quyền dùng.
2. Nhận lời gọi, kiểm tra tham số bằng JSON Schema (kể cả khi đã bật `strict`).
3. Công cụ chạy bằng `env` của người dùng đang đăng nhập; cấm `sudo()` khi đọc dữ liệu cá nhân. Odoo trả `AccessError` nếu vượt quyền.
4. Công cụ ghi dữ liệu không ghi ngay: trả thẻ xác nhận, dừng vòng gọi mô hình.
5. Người dùng bấm xác nhận → endpoint riêng thực hiện ghi, kiểm tra bản nháp chưa dùng và chưa hết hạn.
6. Tối đa 3 lượt gọi mô hình cho một tin nhắn, gọi tuần tự (tắt gọi song song) để nhật ký dễ đọc.

## 7. Giới hạn, độ trễ, chi phí, sự cố

### 7.1. Ước tính chi phí

Giả định (chưa đo thực tế, sẽ thay bằng số đo ở POC-14):

| Loại lượt hỏi | Token vào | Token ra | Chi phí ước tính mỗi lượt (mô hình 2/10 USD) |
|---|---|---|---|
| Quy chế (RAG): prompt 600 + 5 đoạn × 400 + lịch sử 500 + câu hỏi | ~3.200 | ~250 | ~0,009 USD |
| Công cụ: 2 lượt gọi, mỗi lượt ~2.500 token (định nghĩa 11 công cụ + lịch sử) | ~5.000 | ~300 | ~0,013 USD |
| Phân loại ý định (mô hình 0,10/0,50 USD) | ~400 | ~10 | dưới 0,0001 USD |

Cả kỳ phát triển, kiểm thử và demo, nếu khoảng 3.000 lượt hỏi thì chi phí vào khoảng 30–40 USD cho cả nhóm. Hạn mức theo người dùng (REQ-CORE-05) và ngân sách tháng (REQ-OBS-03) là hai chốt chặn.

### 7.2. Phản ứng khi hỏng

| Sự cố | Phát hiện | Phản ứng |
|---|---|---|
| Hết thời gian chờ (20 giây) | Ngoại lệ timeout của SDK | Thử lại 1 lần, sau đó câu trả lời dự phòng |
| Khóa sai, hết tiền | Lỗi xác thực / thanh toán | Không thử lại; báo người dùng dùng menu Time Off; ghi nhật ký cho quản trị |
| Vượt hạn mức tần suất | Lỗi 429 | Tạm dừng gọi, báo thử lại sau |
| Mô hình gọi công cụ không tồn tại hoặc tham số sai | Kiểm tra schema | Gửi lại mô tả lỗi cho mô hình 1 lần, vẫn sai thì dự phòng |
| Mô hình trả lời quy chế không kèm trích dẫn | Kiểm tra đầu ra | Không hiển thị, thay bằng câu "chưa có căn cứ" |
| Kho vector không truy cập được | Ngoại lệ client | Nhánh quy chế dự phòng; nhánh công cụ vẫn chạy |

## 8. Khi nào hỏi lại, khi nào chuyển cho người

- Thiếu loại phép hoặc ngày: hỏi lại, không tự chọn.
- Ngày tương đối mơ hồ ("đầu tháng"): hỏi lại ngày cụ thể.
- Muốn duyệt, từ chối, hủy đơn đã duyệt: không làm; gửi liên kết mở form đơn trong Odoo.
- Câu hỏi quy chế dưới ngưỡng tương đồng: nói rõ chưa có căn cứ và gợi ý liên hệ bộ phận nhân sự.
- Ngoài phạm vi nghỉ phép: từ chối lịch sự, nêu những gì trợ lý làm được.

## 9. Nguồn tham khảo

| Nguồn | Nội dung dùng |
|---|---|
| platform.claude.com/docs/en/about-claude/models/overview | Mã mô hình, giá, ngữ cảnh Claude |
| platform.claude.com/docs/en/agents-and-tools/tool-use/overview | Định dạng tool use, `strict`, `disable_parallel_tool_use`, token prompt hệ thống |
| platform.claude.com/docs/en/build-with-claude/embeddings | Anthropic không có mô hình embedding riêng |
| developers.openai.com/api/docs/models | Mã mô hình, giá, ngữ cảnh OpenAI |
| developers.openai.com/api/docs/guides/function-calling | Định dạng function calling, `strict`, `parallel_tool_calls` |
| developers.openai.com/api/docs/guides/embeddings | Mô hình embedding, số chiều, giới hạn đầu vào |
