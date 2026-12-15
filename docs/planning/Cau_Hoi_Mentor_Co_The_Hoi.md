# Câu hỏi chuyên sâu Mentor có thể hỏi — và đáp án

| | |
|---|---|
| Nhóm | Hi5 |
| Mục đích | Luyện tập trả lời các câu hỏi mà mentor có thể hỏi khi đánh giá tài liệu |
| Ngày | 15/12/2026 |

---

## 1. Về SRS (Đặc tả yêu cầu phần mềm)

### C1. Tại sao có 58 yêu cầu mà MVP chỉ làm 34?

**Đáp án:** 58 yêu cầu được phân thành ba mức theo MoSCoW: 34 Must, 17 Should, 7 Could. MVP chỉ cam kết 34 Must vì đây là những tính năng thiết yếu để sản phẩm hoạt động được. 17 Should và 7 Could được lên kế hoạch làm sau khi hoàn thành MVP nếu còn thời gian. Danh sách phân loại chi tiết ở `MVP_Scope.md` mục 2 và 3.

### C2. SRS ghi "Odoo Community 17" ở hai chỗ — đây là lỗi hay chủ đích?

**Đáp án:** Đây là lỗi còn sót. Toàn bộ dự án đã chuyển sang Odoo 19.0 từ phiên bản SDS 1.1 (ngày 10/12/2026). Hai chỗ ghi "17" nằm ở dòng 54 (phần phạm vi) và dòng 788 (phần triển khai) của SRS, cần sửa thành "19". Nhóm đã ghi nhận trong file câu hỏi cho mentor.

### C3. Sprint roadmap trong SRS có bảy Sprint từ buổi 5 đến buổi 19 — liệu có thực tế không khi mỗi Sprint chỉ 2 buổi?

**Đáp án:** Mỗi Sprint kéo dài 2 buổi học. Sprint 0 (buổi 3–4) chỉ làm tài liệu và POC. Sprint 1 (buổi 5–6) bắt đầu code: dựng khung module, models, cấu hình, CI. Sprint 2–3 lần lượt làm RAG và Function Calling. Sprint 4–5 làm giao diện và tích hợp. Sprint 6 (buổi 15–16) ổn định và kiểm thử. Buổi 17 nghiệm thu, 18–19 trình bày. Rủi ro lớn nhất là Sprint 1 trễ sẽ dồn toàn bộ — Backlog Plan đã liệt kê 4 rủi ro và phương án dự phòng (cắt Should/Could, tái dùng mã mẫu từ POC).

### C4. Ma trận truy vết (Chương 10 SRS) dùng mã `TC-CORE-01x`, còn Testing Strategy dùng `T-CORE-01` — tại sao khác nhau?

**Đáp án:** Mã `T-CORE-01` trong Testing Strategy là mã kiểm chứng ở mức tính năng. Mã `TC-CORE-01x` trong ma trận truy vết của SRS là mã ca kiểm thử cụ thể, hậu tố `x` là số thứ tự do Hiếu (vùng 04) đánh khi viết test chi tiết. Ví dụ `T-SEC-02` (hội thoại riêng tư) có thể tương ứng với `TC-SEC-021` (truy vấn ORM) và `TC-SEC-022` (gọi API). Quy ước này ghi ở Testing Strategy mục 1 dòng 16.

---

## 2. Về SDS (Đặc tả thiết kế phần mềm)

### C5. SDS nêu 7 nguyên tắc thiết kế — nguyên tắc nào quan trọng nhất và tại sao?

**Đáp án:** Nguyên tắc 4 — "Trợ lý không bao giờ duyệt, từ chối hay hủy đơn đã duyệt" — là quan trọng nhất vì nó liên quan đến an toàn nghiệp vụ. Nếu AI tự duyệt đơn, sai sót có thể ảnh hưởng đến lương, bảo hiểm và quyền lợi nhân viên. Nguyên tắc này được hiện thực hóa bằng: sổ đăng ký công cụ không có công cụ nào gọi `action_approve`, `action_refuse` hay `_action_validate`; ca kiểm thử T-SEC-06 duyệt sổ đăng ký để bảo đảm điều này; và mọi công cụ ghi dữ liệu đều có `requires_confirmation = True`.

### C6. Tại sao dùng bảng `draft` riêng thay vì tạo thẳng `hr.leave` ở trạng thái nháp?

**Đáp án:** Vì Odoo 19 không có trạng thái `draft` trên `hr.leave` — đơn tạo ra mặc định ở `confirm` (đã gửi). Điều này được xác nhận qua POC-02. Nếu tạo thẳng `hr.leave` thì đơn tự động vào hàng đợi duyệt, dù nhân viên chưa đồng ý. Bảng `draft` cho phép hiển thị thẻ xác nhận (gồm số dư trước/sau, cảnh báo) để nhân viên xem lại trước khi chính thức gửi. Bản nháp hết hạn sau 15 phút để tránh đơn treo.

### C7. Ràng buộc `UNIQUE(leave_id)` trên bảng `draft` giải quyết vấn đề gì cụ thể?

**Đáp án:** Chống tạo đơn trùng khi người dùng bấm xác nhận hai lần (ví dụ trình duyệt gửi lại request, hoặc bấm nhanh hai lần). Luồng bảo vệ có hai lớp: (1) ở tầng Python, kiểm tra `state == 'pending'` trước khi tạo đơn; (2) ở tầng PostgreSQL, ràng buộc `UNIQUE(leave_id)` chặn bản ghi thứ hai kể cả khi hai request đồng thời vượt qua kiểm tra Python. Đây là bài học từ POC-09 về cách viết ràng buộc đúng trong Odoo 19 (phải dùng `models.Constraint`, không dùng `_sql_constraints`).

### C8. Chiến lược "xóa hết rồi nạp lại" khi lập chỉ mục tài liệu mới — tại sao không cập nhật từng đoạn?

**Đáp án:** Khi HR tải lên phiên bản mới của tài liệu, nội dung có thể thay đổi hoàn toàn — đoạn bị xóa, đoạn mới thêm, đoạn cũ bị sửa. Việc so sánh từng đoạn để tìm thay đổi phức tạp và dễ sai (đoạn bị dịch chuyển vị trí thì khác index nhưng cùng nội dung). Chiến lược xóa-tái nạp đơn giản hơn: gọi `VectorStore.delete` với `metadata.document_id`, sau đó nạp lại toàn bộ chunk mới. Bản cũ cùng danh mục được chuyển `active = False` (T-DOC-02). Chi phí embedding cho một tài liệu vài chục trang là không đáng kể so với chi phí sửa lỗi đồng bộ.

### C9. Tại sao không dùng LangChain mà tự viết lớp trừu tượng?

**Đáp án:** Quyết định DEC-06 trong Decision Log. Lý do: LangChain thêm nhiều lớp trung gian (chain, agent, memory) mà dự án này không cần — chỉ cần phân loại ý định, truy hồi RAG và gọi công cụ. Tự viết `LlmClient`, `RagService`, `ToolRegistry` cho phép kiểm soát chặt chẽ prompt, giảm phụ thuộc bên ngoài, và quan trọng nhất là dễ viết `FakeLlmClient` để toàn bộ test chạy không cần internet (NFR-16).

### C10. Ngưỡng tương đồng 0,62 ở RAG — con số này đến từ đâu?

**Đáp án:** Chroma trả khoảng cách cosine (distance), không trả độ tương đồng (similarity). Công thức chuyển: `score = 1 - distance`. Ngưỡng 0,62 similarity tương đương khoảng cách ≤ 0,38. Con số này được xác nhận qua POC-12. Ở SDS Chương 5 mục 5.3.3, bảng tra ngưỡng: dưới 0,62 thì không gọi mô hình sinh văn bản và trả "chưa tìm thấy căn cứ"; 0,62–0,79 thì trả lời kèm lưu ý "quy định tìm được có thể chưa bao quát hết"; từ 0,80 trở lên thì trả lời bình thường. Giá trị cấu hình được qua `ir.config_parameter`, có thể điều chỉnh sau khi triển khai.

### C11. Tại sao dùng ORM để tạo tóm tắt ngữ cảnh cho quản lý (công cụ `summarize_leave_request`) thay vì gọi LLM?

**Đáp án:** Công cụ `summarize_leave_request` trả 4 chỉ số (số dư còn lại, lịch sử nghỉ gần đây, số đồng nghiệp nghỉ trùng, số ngày báo trước). Đây là dữ liệu cấu trúc, lấy trực tiếp từ ORM cho chính xác 100%. Nếu gọi LLM để tóm tắt: (1) tốn thêm token và thời gian; (2) LLM có thể diễn đạt sai số liệu; (3) quản lý cần số liệu chính xác để ra quyết định duyệt. Tóm tắt được đẩy vào chatter của `hr.leave` dưới dạng thông điệp có cấu trúc (REQ-APPR-01).

### C12. Bộ lọc `sanitize()` hoạt động thế nào và danh sách khóa cấm gồm những gì?

**Đáp án:** Hàm `sanitize()` ở `services/prompt_builder.py` nhận kết quả trả về từ công cụ (dict hoặc list) và loại bỏ đệ quy mọi khóa nằm trong `FORBIDDEN_KEYS` trước khi đưa vào prompt gửi mô hình. Danh sách gồm: `employee_name`, `full_name`, `work_email`, `private_email`, `mobile_phone`, `identification_id` (CMND/CCCD), `passport_id`, `ssnid` (mã số bảo hiểm), `bank_account_ids`, `primary_bank_account_id`, `wage`, `salary`, `private_name` (lý do nghỉ trên hr.leave). Tên các trường khớp với định nghĩa trong mã nguồn Odoo 19 (`hr_employee.py`). Ca kiểm thử T-SEC-04 cố tình trả dict chứa đủ các khóa này và khẳng định prompt cuối không chứa khóa nào.

---

## 3. Về Business Analysis (Phân tích nghiệp vụ)

### C13. 4 vấn đề (pain point) trong phân tích — làm sao biết đây là vấn đề thật chứ không phải nhóm tự nghĩ ra?

**Đáp án:** 4 vấn đề được xác định từ phân tích quy trình hiện tại (mục 2 Business Analysis): (1) kiến thức phân mảnh — quy chế nằm rải rác trong nhiều văn bản, nhân viên không biết tra ở đâu; (2) HR là nút thắt — mọi câu hỏi về phép đều phải hỏi HR, HR mất thời gian trả lời đi trả lời lại; (3) đơn sai — nhân viên nộp đơn sai loại phép, sai ngày, thiếu ngày báo trước vì không nắm rõ quy chế; (4) duyệt thiếu ngữ cảnh — quản lý duyệt đơn chỉ thấy tên-ngày-loại, không biết số dư còn lại hay ai trong nhóm đang nghỉ. Đây là bốn vấn đề phổ biến ở các doanh nghiệp Việt Nam có quy mô vừa, dựa trên quan sát thực tế và tài liệu tham khảo.

### C14. 9 trường hợp ngoại lệ (exception case) gồm những gì? Có được xử lý hết trong SDS không?

**Đáp án:** 9 trường hợp ngoại lệ trong Business Analysis gồm: (1) nhân viên chưa có hồ sơ nhân sự; (2) loại phép không tồn tại; (3) số dư không đủ; (4) nghỉ trùng với chính mình; (5) nhiều đồng nghiệp cùng phòng nghỉ trùng; (6) đơn quá sát ngày; (7) bấm xác nhận hai lần; (8) bản nháp hết hạn; (9) Odoo từ chối đơn. Tất cả đều có mã lỗi tương ứng trong Phụ lục A của SDS: `NO_EMPLOYEE`, `INVALID_ARGUMENTS`, `LEAVE_VALIDATION_FAILED`, kiểm tra xung đột trong `check_leave_conflict`, cảnh báo `TEAM_OVERLAP` trên thẻ xác nhận, `DRAFT_EXPIRED`, `DRAFT_ALREADY_PROCESSED`, và xử lý `ValidationError` từ Odoo.

### C15. 15 quy tắc nghiệp vụ (BR-01 đến BR-15) — BR nào khó triển khai nhất?

**Đáp án:** BR-09 (chống tạo đơn trùng) và BR-13/BR-14 (ngày lễ và phép năm khớp giữa gói `leave_rules` và Odoo) là phức tạp nhất. BR-09 cần hai lớp bảo vệ (Python + ràng buộc UNIQUE ở PostgreSQL). BR-13/BR-14 cần đảm bảo số ngày trừ phép mà gói `leave_rules` tính khớp với số mà Odoo tính qua `hr.leave.new()` — ca kiểm thử T-FUNC-08 chạy ví dụ 30/8–06/9/2027 để đối chiếu (8 ngày lịch, 4 ngày trừ phép, 4 ngày không trừ gồm 2 ngày lễ 2/9 và 3/9, 2 ngày cuối tuần 4/9 và 5/9). Nếu hai phía lệch thì là lỗi cấu hình ngày lễ.

---

## 4. Về Feasibility POC (Khả thi kỹ thuật)

### C16. POC-14 và POC-15 vẫn ghi "Chưa thử" — có rủi ro gì không?

**Đáp án:** POC-14 (Function Calling với OpenAI/Claude) và POC-15 (Docker build + Chroma kết nối từ Odoo shell) là hai POC trực tiếp liên quan đến kiến trúc cốt lõi. Chưa chạy được vì cần API key (POC-14) và Docker (POC-15) trên máy thật. Rủi ro: nếu kết quả POC-14 dưới 17/20 thì phải đổi mô hình hoặc sửa prompt; nếu POC-15 thất bại thì phải sửa Dockerfile hoặc cấu hình Compose. Tuy nhiên, kiến trúc được thiết kế dựa trên 13 POC đã chạy thành công (POC-00 đến POC-13 trừ 14 và 15), nên rủi ro ở mức trung bình. Script POC-14 đã viết sẵn ở `tools/poc/poc14_tool_calling.py` với 20 ca thử, chỉ cần chạy.

### C17. POC-14 yêu cầu gì cụ thể? Tiêu chí đạt là gì?

**Đáp án:** POC-14 chạy 20 trường hợp gọi công cụ (3 công cụ: `get_leave_balance`, `prepare_leave_request`, `get_my_leave_requests`) qua provider OpenAI hoặc Claude. Lệnh chạy: `python tools/poc/poc14_tool_calling.py --provider openai --model gpt-6.2-sol`. Tiêu chí đạt: ≥ 17/20 đúng công cụ và đúng tham số, và p95 latency < 6 giây. Kết quả lưu JSON vào `docs/research/evidence/POC-14_<provider>_<model>.json`. Mỗi ca lỗi ghi vào trường `error` trong JSON (nên khóa API sai sẽ cho 0/20 với 20 error, không phải crash).

### C18. Ngưỡng tương đồng 0,62 (POC-12) — đã thử với bao nhiêu câu hỏi?

**Đáp án:** POC-12 kiểm tra ChromaDB trả khoảng cách cosine (distance), không phải similarity. Conversion: `similarity = 1 - distance`. Ngưỡng 0,38 distance = 0,62 similarity. Số lượng câu hỏi thử nghiệm cụ thể phụ thuộc vào khi chạy POC thực tế. Bộ đánh giá chính thức ở Testing Strategy mục 5 sẽ dùng 50 câu vàng (ngưỡng đạt ≥ 80%) và 20 câu không có căn cứ (ngưỡng ≥ 95%).

### C19. POC-13 về đọc PDF tiếng Việt có vấn đề gì?

**Đáp án:** POC-13 kiểm tra `pypdf` đọc PDF tiếng Việt. Vấn đề: một số PDF tạo bằng phần mềm cũ có thể mất dấu tiếng Việt khi trích xuất text (ví dụ "nghỉ phép" thành "nghi phep" hoặc ký tự lạ). Đây là giới hạn của font embedding trong PDF. Fallback: nếu PDF không đọc được thì hệ thống đặt trạng thái tài liệu là `failed` với `error_message`, HR thấy thông báo lỗi và có thể tải lên bản DOCX thay thế (SDS Chương 9: thử lại tối đa 3 lần, sau đó dừng).

---

## 5. Về Decision Log (Nhật ký quyết định)

### C20. DEC-02 chọn OpenAI — nếu chi phí API quá cao thì sao?

**Đáp án:** DEC-02 chọn OpenAI làm mặc định (gpt-6.2-sol cho trả lời và gọi công cụ, gpt-6-luna cho phân loại, text-embedding-3-small cho embedding), nhưng Claude cũng được hỗ trợ qua cùng `LlmClient` abstraction. Thiết kế có nhiều cơ chế tiết kiệm: (1) phân loại ý định dùng mô hình nhỏ hơn (gpt-6-luna); (2) giới hạn 3 lượt gọi mô hình mỗi tin nhắn; (3) `BudgetGuard` theo dõi ngân sách token tháng, khi vượt thì chuyển "chế độ rút gọn" (tắt sinh văn bản, giữ nhánh công cụ); (4) hạn mức tần suất theo người dùng (60 tin/giờ); (5) MAX_RETRY = 1 (tránh dồn chi phí khi lỗi). Nếu OpenAI quá đắt, đổi sang Claude chỉ cần thay biến `AI_PROVIDER` trong `.env`.

### C21. DEC-12 — gói `leave_rules` là gì và tại sao cần kiểm tra chéo với Odoo?

**Đáp án:** DEC-12 (chốt 12/12/2026): gói `services/leave_rules` chứa dữ liệu ngày lễ Việt Nam và logic tính ngày phép theo Bộ luật Lao động. Khi nhân viên hỏi "nghỉ 30/8 đến 6/9 mất bao nhiêu ngày phép", trợ lý dùng gói này để tách ngày lễ, cuối tuần và ngày làm việc. Nhưng con số cuối cùng khi tạo đơn phải khớp với số mà Odoo tính (vì Odoo quản lý số dư). Nên cần kiểm tra chéo: T-FUNC-08 so kết quả `leave_rules.evaluate_leave_request` với `hr.leave.new()` của Odoo trên cùng dữ liệu. Gói `leave_rules` hiện có 26 unit test đều pass. Lệch giữa hai phía là lỗi cấu hình (ngày lễ trong Odoo chưa nhập, hoặc lịch làm việc khác).

---

## 6. Về Testing Strategy (Chiến lược kiểm thử)

### C22. Toàn bộ test dùng `FakeLlmClient` — làm sao biết hệ thống hoạt động tốt với AI thật?

**Đáp án:** Có hai tầng kiểm thử: (1) Test tự động (CI) dùng `FakeLlmClient` để bảo đảm logic code đúng, không phụ thuộc mạng, chạy nhanh — đây là điều kiện bắt buộc (NFR-16); (2) Đánh giá chất lượng AI (Testing Strategy mục 5) dùng API thật: 50 câu vàng (≥ 80%), 20 câu từ chối (≥ 95%), 20 câu gọi công cụ (≥ 17/20). Bộ đánh giá chạy tay ở buổi 10, 13, 16, kết quả lưu JSON có tên mô hình và ngày. POC-14 cũng là kiểm thử với API thật cho Function Calling.

### C23. 38 mã test phủ 34 Must — có trường hợp nào một test phủ nhiều yêu cầu không?

**Đáp án:** Có. Ví dụ T-FUNC-08 phủ cả BR-13 (ngày lễ) và BR-14 (phép năm khớp hai phía) và liên quan đến DEC-12. T-SEC-07 phủ BR-09 (chống trùng) và POC-09 (cách viết ràng buộc Odoo 19). Ngược lại, một yêu cầu có thể cần nhiều test: REQ-SEC-01 (công cụ chạy bằng quyền người dùng) được kiểm bởi T-SEC-01 (quét mã không có sudo) và T-SEC-03 (schema từ chối tham số lạ). Ánh xạ đầy đủ nằm ở cột "Yêu cầu" trong bảng mục 4 Testing Strategy và Phụ lục B của SDS.

---

## 7. Về kiến trúc và triển khai

### C24. `AGENTS.md` mục 5 dùng `docker compose exec` — có vấn đề gì không?

**Đáp án:** `docker compose exec` chạy lệnh trong container đang chạy nhưng bỏ qua entrypoint. Ảnh Odoo chính thức dùng entrypoint để truyền thông tin kết nối database (HOST, USER, PASSWORD). Nên `exec odoo odoo -d hta ...` có thể không kết nối được database nếu thông tin chưa được đặt sẵn. Giải pháp an toàn hơn: dùng `docker compose run --rm odoo odoo shell -d hta` vì `run` đi qua entrypoint. Nhóm đã ghi nhận trong hướng dẫn `Huong_Dan_Viec_Con_Lai.md` (bước Docker).

### C25. Nếu ChromaDB chết, hệ thống xử lý thế nào?

**Đáp án:** SDS Chương 9 quy định: ChromaDB không khả dụng → ghi nhật ký lỗi → nhánh tri thức (hỏi quy chế) trả câu dự phòng "chưa tra cứu được kho quy định lúc này" → nhưng nhánh công cụ (tra số dư, tạo đơn, xem đơn) vẫn hoạt động bình thường vì chúng chỉ dùng ORM Odoo, không cần Chroma. Kịch bản E2E-04 trong Testing Strategy kiểm tra chính xác điều này: tắt Chroma → hỏi quy chế → ra câu dự phòng; hỏi số dư → vẫn trả đúng. Đây là lý do tách rời hai nhánh xử lý.

### C26. CI workflow ghi "chưa chạy thử" — rủi ro gì?

**Đáp án:** CI workflow trong SDS Chương 10 mục 10.4 chạy trong container `odoo:19.0` trên GitHub Actions. Phần chưa xác nhận là đường dẫn addons trong ảnh — HTA-08 (buổi 6) sẽ kiểm tra `$GITHUB_WORKSPACE` được mount đúng và `--addons-path` tìm thấy module. Nếu sai đường dẫn, CI sẽ báo lỗi "Module not found" — dễ sửa nhưng phải thử trước khi dựa vào CI.

---

## 8. Về Backlog Plan và quản lý dự án

### C27. 35 item trong 15 buổi — làm sao phân chia công việc?

**Đáp án:** 35 item HTA-01 đến HTA-35 được phân vào 7 Sprint, mỗi Sprint 2 buổi. Phân công theo 5 vùng: Đức (delivery, tích hợp), Khiêm (nghiệp vụ, dữ liệu test), Đô (kiến trúc, pipeline AI), Hiếu (kiểm thử), Tín (module Odoo, Docker, CI). Sprint 0 chỉ tài liệu. Sprint 1–2 là nền tảng (models, services). Sprint 3–4 là tính năng (RAG, tools, UI). Sprint 5–6 là ổn định. Backlog Plan liệt kê 4 rủi ro chính: trễ Sprint 1, API key không có, mô hình không đạt chất lượng, và Docker trên máy thành viên.

### C28. Quy ước nhánh Git ghi "không commit thẳng lên main" — nhưng hiện tại có commit trên main?

**Đáp án:** Giai đoạn Sprint 0 (tài liệu) nhóm commit trên main để tiện làm việc vì chưa có code. Từ Sprint 1 (buổi 5) trở đi, áp dụng nhánh `feature/HTA-xx-...` và `fix/HTA-xx-...`, PR cần CI xanh và ít nhất 1 review. Quy ước ở AGENTS.md mục 8. Hai commit gần nhất trên main là commit tài liệu Sprint 0, chưa push.

---

## 9. Về pháp lý và dữ liệu

### C29. Luật số 52/2026/QH16 là gì và ảnh hưởng gì đến dự án?

**Đáp án:** Luật số 52/2026/QH16 được Quốc hội thông qua ngày 21/11/2026, có hiệu lực từ 01/3/2027, do Chủ tịch Quốc hội Trần Thanh Mẫn ký. Luật này sửa đổi Bộ luật Lao động, Luật Lưu trữ, Luật Bình đẳng giới, Luật Hoạt động chữ thập đỏ và Luật Việc làm. Với dự án: gói `leave_rules` cần được cập nhật nếu luật mới thay đổi ngày lễ hoặc chế độ phép. Số hiệu luật đã được xác nhận qua ba nguồn: thuvienphapluat.vn, luatvietnam.vn, baohiemxahoidientu.vn. File `docs/business/rule-ngay-le-va-phep-nam.md` đã cập nhật thông tin này.

---

## 10. Câu hỏi tổng hợp liên tài liệu

### C30. Trợ lý xử lý một câu hỏi của nhân viên qua bao nhiêu bước? Mô tả luồng đầy đủ.

**Đáp án:** Ví dụ nhân viên hỏi "Tôi còn bao nhiêu phép năm?":

1. Widget OWL gửi JSON-RPC đến `/chat/send` (Controller)
2. Controller kiểm tra: đăng nhập, chuỗi không rỗng, ≤ 2000 ký tự, hạn mức chưa vượt, phiên thuộc người dùng
3. Controller gọi `Orchestrator.handle()`
4. Orchestrator gọi `IntentRouter.classify()` → gọi `LlmClient.classify()` (mô hình nhỏ gpt-6-luna) → trả `{"intent": "data_action", "confidence": 0.95}`
5. Vì `data_action` + confidence ≥ 0,8 → chỉ chạy nhánh công cụ
6. Orchestrator gọi `LlmClient.generate()` với khai báo các công cụ nhân viên được dùng → mô hình trả `tool_call: get_leave_balance`
7. `ToolRegistry` kiểm tra JSON Schema tham số → đúng → kiểm tra quyền (nhân viên thuộc `base.group_user`) → đúng
8. Chạy `get_leave_balance(env)` → gọi `hr.leave.type.get_allocation_data(employee, today)` → trả dict
9. `LogService.record(kind='tool', ...)` ghi nhật ký
10. Kết quả qua `sanitize()` lọc khóa cấm
11. Đưa kết quả vào prompt, gọi `LlmClient.generate()` lần 2 để diễn đạt bằng tiếng Việt
12. Controller trả JSON `{status: "ok", data: {answer: "...", citations: [], pending_action: null}}`
13. Widget hiển thị tin nhắn trợ lý

Tổng cộng: 2 lượt gọi mô hình (phân loại + diễn đạt), 1 lượt gọi công cụ. Nếu confidence < 0,8 (câu hỏi vừa tra dữ liệu vừa hỏi quy định), sẽ thêm nhánh RAG (lượt 3).

### C31. Có bao nhiêu lớp bảo vệ khi tạo đơn nghỉ? Liệt kê theo thứ tự.

**Đáp án:** 6 lớp, theo thứ tự thực thi:

1. **Controller**: kiểm tra đăng nhập, hạn mức, phiên thuộc người dùng
2. **ToolRegistry**: kiểm tra JSON Schema tham số, kiểm tra quyền nhóm
3. **Công cụ `prepare_leave_request`**: chạy bằng `env` người dùng (không sudo), tạo bản nháp 15 phút, trả cảnh báo (vượt số dư, thiếu ngày báo trước, trùng lịch)
4. **Giao diện**: thẻ xác nhận hiển thị tóm tắt + cảnh báo, khóa ô nhập cho đến khi người dùng quyết định, không có nút mặc định
5. **Python logic (action_submit)**: kiểm tra `state == 'pending'`, `expires_at > now`, `user_id == env.user`
6. **PostgreSQL**: ràng buộc `UNIQUE(leave_id)` chặn tạo trùng ở mức database

Ngoài ra, đơn tạo ra ở `state = 'confirm'` (không phải draft), quản lý duyệt trên form Odoo tiêu chuẩn — trợ lý không tham gia bước duyệt.

### C32. Module gỡ ra thì chuyện gì xảy ra với dữ liệu nghỉ phép?

**Đáp án:** Mọi bản ghi `hr.leave` còn nguyên vì module không ghi đè `create`, `write`, `action_approve` hay `_action_validate` của `hr.leave` (Nguyên tắc 7 trong SDS). Hai trường mở rộng (`assistant_origin`, `assistant_conversation_id`) bị xóa cùng module, nhưng dữ liệu đơn vẫn đúng. Các bảng riêng (conversation, message, draft, document, chunk, log, feedback, tool) bị xóa. Hành vi nghiệp vụ gốc không thay đổi (NFR-18). Ca kiểm thử T-CORE-01 kiểm tra: cài trên DB trống, cài trên DB có dữ liệu, gỡ — số bản ghi `hr.leave` trước và sau gỡ bằng nhau.
