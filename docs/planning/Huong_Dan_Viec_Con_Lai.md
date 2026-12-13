# Hướng dẫn hoàn thành các việc còn lại — Nhóm Hi5

| | |
|---|---|
| Ngày lập | 12/12/2026 |
| Hạn hoàn thành | **13/12/2026** (trước khi mentor duyệt Readiness Gate) |
| Trạng thái hiện tại | Bộ tài liệu MUST HAVE đã có bản nháp đầy đủ trên repo; slide thuyết trình đã xuất |

**Mục đích:** liệt kê rõ từng việc chưa xong, ai làm, làm thế nào, và bằng chứng hoàn thành là gì. Mỗi người đọc phần của mình và làm theo.

---

## Tổng quan: 7 việc còn lại

| # | Việc | Ai làm | Mức độ |
|---|---|---|---|
| 1 | ~~Chốt nhà cung cấp AI (DEC-02)~~ | Cả nhóm | **Đã chốt 12/12** — OpenAI |
| 2 | ~~Xác nhận đề xuất DEC-12 (vai trò gói leave_rules)~~ | Cả nhóm | **Đã chốt 12/12** |
| 3 | Chạy POC-14 bằng khóa API thật | Đô | Bắt buộc |
| 4 | Dựng Docker thử (POC-15) | Hiếu | Bắt buộc |
| 5 | ~~Nhập backlog vào Jira~~ | Đức | **Đã xong 13/12** — 49 ticket |
| 6 | Mỗi người tự đọc, sửa và commit tài liệu của mình | Cả nhóm | Bắt buộc |
| 7 | Báo cáo mentor trên Zalo | Đức | Bắt buộc |

---

## Việc 1 — Chốt nhà cung cấp AI (DEC-02)

**Người chịu trách nhiệm:** Đô (vùng 03), cả nhóm biểu quyết

**Tình trạng hiện tại:** DEC-02 đang ở trạng thái **Đề xuất**, chưa chốt. Đề xuất hiện tại là dùng OpenAI (gpt-6.2-sol cho trả lời và gọi công cụ, gpt-6-luna cho phân loại, text-embedding-3-small cho embedding). Claude được hỗ trợ qua cùng giao diện `LlmClient`.

**Vì sao phải chốt:** mọi tài liệu kỹ thuật (SDS, AGENTS.md, Dockerfile) đều phụ thuộc vào quyết định này. Chưa chốt thì chưa viết code được.

**Cách làm:**

1. Đô trình bày ngắn trên nhóm Zalo: OpenAI hay Claude, lý do (một khóa cho cả sinh văn bản và embedding với OpenAI; Claude cần thêm nhà cung cấp embedding riêng là Voyage).
2. Cả nhóm biểu quyết: đồng ý hay chọn khác.
3. Sau khi chốt, Đô cập nhật `docs/design/Decision_Log.md`: đổi trạng thái DEC-02 từ "Đề xuất" thành "Đã chốt", ghi ngày chốt.

**Bằng chứng hoàn thành:** DEC-02 trong Decision_Log.md có trạng thái "Đã chốt", commit của Đô.

---

## Việc 2 — Xác nhận đề xuất DEC-12 (vai trò gói leave_rules)

**Người chịu trách nhiệm:** Đô (vùng 03), cả nhóm xác nhận

**Tình trạng hiện tại:** DEC-12 đang ở trạng thái **Đề xuất**. Nội dung: gói `services/leave_rules` mà Đô đã viết (Python thuần, tính ngày lễ VN và phép năm) sẽ giữ hai vai trò:
- **Nguồn dữ liệu ngày lễ Việt Nam** để nạp vào bảng `resource.calendar.leaves` của Odoo.
- **Bộ kiểm tra chéo** con số của Odoo trong test.

Số dư và số ngày trả cho người dùng vẫn lấy từ Odoo. Gói leave_rules không thay thế Odoo.

**Vì sao phải xác nhận:** nếu không thống nhất, đến lúc code sẽ có hai nơi tính số dư, lệch nhau và vi phạm yêu cầu "khớp 100% với màn hình Time Off".

**Cách làm:**

1. Đô đọc lại DEC-12 trong `docs/design/Decision_Log.md`.
2. Nếu đồng ý: Đô commit, đổi trạng thái thành "Đã chốt".
3. Nếu muốn sửa: thảo luận trên nhóm, sửa nội dung rồi chốt.

**Bằng chứng hoàn thành:** DEC-12 trong Decision_Log.md có trạng thái "Đã chốt", commit của Đô.

---

## Việc 3 — Chạy POC-14 bằng khóa API thật

**Người chịu trách nhiệm:** Đô (vùng 03)

**Tình trạng hiện tại:** Script `tools/poc/poc14_tool_calling.py` đã có trên repo. Script đã được test qua mock server và chạy được, nhưng chưa gọi API thật vì chưa có khóa.

**Vì sao phải làm:** POC-14 chứng minh đường đi từ chatbot đến gọi hàm Odoo thông qua mô hình AI. Đây là bằng chứng kỹ thuật quan trọng nhất cho mentor.

**Cách làm:**

1. Đăng ký tài khoản OpenAI (hoặc Claude, tùy DEC-02 chốt gì) và lấy khóa API.
2. Đặt khóa vào biến môi trường:
   ```bash
   export OPENAI_API_KEY="sk-..."
   # hoặc
   export ANTHROPIC_API_KEY="sk-ant-..."
   ```
3. Chạy script:
   ```bash
   cd hr-timeoff-assistant
   python tools/poc/poc14_tool_calling.py --provider openai --model gpt-6.2-sol
   ```
4. Chụp ảnh hoặc copy kết quả đầu ra.
5. Cập nhật `docs/research/Feasibility_POC.md`: ghi kết quả POC-14 (PASS/FAIL), ngày chạy, mô hình dùng, kết quả cụ thể.
6. Commit và push.

**Bằng chứng hoàn thành:** POC-14 trong Feasibility_POC.md ghi PASS kèm ngày và mô hình, commit của Đô.

**Lưu ý quan trọng:** KHÔNG commit khóa API vào repo. Khóa chỉ nằm trong biến môi trường hoặc file `.env` (đã có trong `.gitignore`).

---

## Việc 4 — Dựng Docker thử (POC-15)

**Người chịu trách nhiệm:** Hiếu (vùng 05)

**Tình trạng hiện tại:** File `Dockerfile` và `docker-compose.yml` đã có trên repo. Chưa ai chạy thử trên máy thật.

**Vì sao phải làm:** mentor sẽ hỏi "cài trên máy sạch có chạy không". Nếu chưa thử thì không trả lời được.

**Cách làm:**

1. Clone repo về máy có Docker:
   ```bash
   git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
   cd hr-timeoff-assistant
   ```
2. Tạo file `.env` từ mẫu:
   ```bash
   cp .env.example .env
   # Mở .env, điền mật khẩu DB (tự đặt) và khóa API (nếu có)
   ```
3. Chạy Docker Compose:
   ```bash
   docker compose up -d
   ```
4. Kiểm tra:
   - Mở `http://localhost:8069` — phải thấy màn hình Odoo.
   - Nếu lỗi, ghi lại lỗi cụ thể.
5. Nếu thành công, gọi thử Chroma từ `odoo shell` (module chưa có `__manifest__.py` nên chưa cài được, việc đó thuộc HTA-03):
   ```bash
   docker compose run --rm odoo odoo shell -d hta
   ```
   Trong cửa sổ Python: `import chromadb`, `c = chromadb.HttpClient(host="chroma", port=8000)`, `c.heartbeat()`. Trả về một con số là đạt. Cơ sở dữ liệu `hta` tạo bằng `docker compose run --rm odoo odoo -d hta -i base --stop-after-init`. Các bước đầy đủ nằm trong file hướng dẫn riêng của Hiếu.
6. Cập nhật `docs/research/Feasibility_POC.md`: ghi kết quả POC-15 (PASS/FAIL/có điều kiện), ngày chạy, hệ điều hành, phiên bản Docker, lỗi gặp phải (nếu có) và cách sửa.
7. Nếu phát hiện lỗi trong `Dockerfile` hoặc `docker-compose.yml`, sửa và commit.

**Bằng chứng hoàn thành:** POC-15 trong Feasibility_POC.md có kết quả, commit của Hiếu.

---

## Việc 5 — Nhập backlog vào Jira — ĐÃ XONG 13/12

**Người chịu trách nhiệm:** Đức (vùng 01)

Dự án `HTA` tại `phantahuuduc.atlassian.net` hiện có **49 ticket**:

| Nhóm | Mã Jira | Nội dung |
|---|---|---|
| 7 Epic | HTA-36 → HTA-42 | Sprint 0 đến Sprint 5 và Release, mỗi epic có mô tả và khoảng buổi |
| 35 Story | HTA-1 → HTA-35 | Đúng 35 việc trong `backlog.csv`, mã Jira trùng số thứ tự (HTA-1 = HTA-01) |
| 7 ticket tài liệu | HTA-43 → HTA-49 | Các tài liệu đã nộp, nằm dưới Epic Sprint 0, trạng thái **Done** |

**Phân bổ Story theo epic**

| Epic | Story | Buổi |
|---|---|---|
| Sprint 1 — Nền móng module | HTA-1 → HTA-8 | 5–6 |
| Sprint 2 — Khung hội thoại | HTA-9 → HTA-13 | 7–8 |
| Sprint 3 — Kho tri thức | HTA-14 → HTA-17 | 9–10 |
| Sprint 4 — Công cụ nghiệp vụ | HTA-18 → HTA-25 | 11–13 |
| Sprint 5 — Hỗ trợ phê duyệt và kiểm thử | HTA-26 → HTA-32 | 14–17 |
| Release — Đóng gói và bảo vệ | HTA-33 → HTA-35 | 18–19 |

**Người phụ trách đã gán theo đúng vùng trong `backlog.csv`**

| Người | Tài khoản Jira | Số việc | Mã |
|---|---|---|---|
| Đô (vùng 03) | Nguyễn Anh Đô | 18 | HTA-4, 5, 6, 9→12, 15, 16, 18→26 |
| Tín (vùng 04) | Chi Tin Nguyen | 7 | HTA-8, 13, 28→32 |
| Hiếu (vùng 05) | hieu side | 6 | HTA-1, 2, 3, 7, 33, 34 |
| Khiêm (vùng 02) | Khiêm Tấn | 3 | HTA-14, 17, 27 |
| Đức (vùng 01) | phantahuuduc | 1 | HTA-35 |

**Còn thiếu trong Jira:** phần mô tả chi tiết (DoD) của 35 Story chưa nhập — nội dung đầy đủ nằm ở cột "Kết quả mong đợi" trong `backlog.csv` và trong `Backlog_Plan.md`. Mỗi người có thể tự dán vào ticket của mình khi bắt đầu làm.

**Việc tiếp theo của Đức:** tạo Sprint trên board và kéo HTA-1 → HTA-8 vào Sprint 1 khi bắt đầu buổi 5.

---

## Việc 6 — Mỗi người tự đọc, sửa và commit tài liệu

**Người chịu trách nhiệm:** tất cả 5 thành viên

**Tình trạng hiện tại:** mọi tài liệu MUST HAVE đã có bản nháp trên repo. Bản nháp được tạo từ nội dung kiểm chứng trên Odoo 19 thật, nhưng mỗi người cần đọc lại phần của mình để hiểu và nhận.

**Vì sao phải làm:** mentor có thể hỏi bất kỳ ai về bất kỳ dòng nào trong tài liệu, và "AI viết" không phải câu trả lời hợp lệ. Lịch sử Git cũng phải cho thấy đóng góp của từng người, không chỉ một người push.

### Đức (vùng 01 — Điều phối)

Đọc và nhận các file:

| File | Đường dẫn |
|---|---|
| README | `README.md` |
| Backlog & kế hoạch | `docs/planning/Backlog_Plan.md` |
| Phân công vai trò | `docs/planning/PhanCong_VaiTro_Hi5.md` |

**Làm gì:** đọc kỹ, nếu thấy sai thì sửa, rồi commit bằng tài khoản GitHub của mình. Dù không sửa gì cũng nên commit một thay đổi nhỏ (thêm ngày xác nhận chẳng hạn) để có dấu trong lịch sử Git.

### Khiêm (vùng 02 — Nghiệp vụ)

| File | Đường dẫn |
|---|---|
| Project Brief | `docs/requirements/Project_Brief.md` |
| Business Analysis | `docs/business/Business_Analysis.md` |
| Phạm vi MVP | `docs/planning/MVP_Scope.md` |
| SRS | `docs/requirements/SRS_HR_TimeOff_Assistant.md` |

**Làm gì:** đọc kỹ phần nghiệp vụ. Đặc biệt chú ý: swimlane đã đầy đủ nhánh ngoại lệ chưa? Ma trận MVP có phản ánh đúng những gì nhóm sẽ làm không? Sửa nếu cần, commit.

### Đô (vùng 03 — Kiến trúc)

| File | Đường dẫn |
|---|---|
| Odoo Technical Research | `docs/research/Odoo_Technical_Research.md` |
| AI Chatbot Research | `docs/research/AI_Chatbot_Research.md` |
| Feasibility & POC | `docs/research/Feasibility_POC.md` |
| SDS | `docs/design/SDS_HR_TimeOff_Assistant.md` |
| Decision Log | `docs/design/Decision_Log.md` |
| Luật ngày lễ VN | `docs/business/rule-ngay-le-va-phep-nam.md` |

**Làm gì:**
- Đọc lại mã nguồn Odoo 19 để xác nhận những gì tài liệu ghi. Chạy lại ít nhất 1 script POC trong `docs/research/evidence/` để tự kiểm chứng.
- Chốt DEC-02 và DEC-12 (việc 1 và 2 ở trên).
- Chạy POC-14 (việc 3 ở trên).
- Kiểm tra lại file `rule-ngay-le-va-phep-nam.md`: số hiệu "52/2026/QH16" chưa tìm thấy nguồn chính thức — nếu tìm được thì cập nhật, nếu không thì xóa hoặc ghi rõ là chưa kiểm chứng.
- Commit tất cả.

### Tín (vùng 04 — Chất lượng)

| File | Đường dẫn |
|---|---|
| Testing Strategy | `docs/testing/Testing_Strategy.md` |
| SRS (phần tiêu chí chấp nhận) | `docs/requirements/SRS_HR_TimeOff_Assistant.md` |

**Làm gì:**
- Đọc Testing Strategy, đối chiếu từng ca test với tiêu chí chấp nhận trong SRS. Nếu có tiêu chí nào chưa có ca test tương ứng, bổ sung.
- Đặc biệt chú ý T-SEC-02 và T-SEC-03 (kiểm thử chéo tài khoản) và T-FUNC-08 (đối chiếu số liệu giữa leave_rules và Odoo).
- Sửa nếu cần, commit.

### Hiếu (vùng 05 — Module & Triển khai)

| File | Đường dẫn |
|---|---|
| AGENTS.md | `AGENTS.md` |
| Dockerfile | `Dockerfile` |
| docker-compose.yml | `docker-compose.yml` |
| .env.example | `.env.example` |

**Làm gì:**
- Đọc AGENTS.md, kiểm tra các lệnh trong mục 5 có chạy được không.
- Chạy Docker (việc 4 ở trên).
- Nếu phát hiện lỗi, sửa và commit.

### Cách commit cho ai chưa quen Git

```bash
# 1. Clone repo (nếu chưa có)
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant

# 2. Tạo nhánh riêng
git checkout -b review/ten-ban      # ví dụ: review/do, review/tin

# 3. Sửa file bằng bất kỳ trình soạn thảo nào

# 4. Xem mình đã sửa gì
git status
git diff

# 5. Thêm file đã sửa
git add docs/design/Decision_Log.md   # thêm từng file cụ thể

# 6. Commit
git commit -m "review: Đô xác nhận DEC-02 và DEC-12, cập nhật POC-14"

# 7. Push lên GitHub
git push -u origin review/ten-ban

# 8. Vào GitHub, tạo Pull Request từ nhánh của mình vào main
#    Đức sẽ review và merge.
```

---

## Việc 7 — Báo cáo mentor trên Zalo

**Người chịu trách nhiệm:** Đức (vùng 01)

**Khi nào:** sau khi việc 1–6 xong, trước hạn 13/12.

**Nội dung báo cáo:**

```
Nhóm Hi5 — HR & Time Off Assistant
Repo: https://github.com/phantahuuduc/hr-timeoff-assistant

Tài liệu đã có (13 file):
1. Project Brief
2. SRS v1.1
3. Business Analysis
4. Odoo Technical Research
5. AI Chatbot Research
6. Feasibility & POC (17 POC, 15 đã chạy)
7. SDS v1.1
8. Decision Log (12 quyết định)
9. MVP Scope
10. Backlog Plan (35 task)
11. Testing Strategy
12. AGENTS.md
13. Phân công vai trò

Jira: phantahuuduc.atlassian.net, dự án HTA

Slide thuyết trình: [link slide MUST HAVE trên claude.ai]

Câu hỏi mở:
- [ghi câu hỏi nếu có, ví dụ: POC-15 gặp lỗi X, đang sửa]
```

---

## Checklist tổng hợp

Mỗi người tự đánh dấu khi xong:

- [x] **Đức:** Nhập backlog vào Jira — xong 13/12, 49 ticket
- [ ] **Đức:** Đọc và commit README, Backlog_Plan, PhanCong
- [ ] **Đức:** Báo cáo Zalo cho mentor
- [ ] **Khiêm:** Đọc và commit Project_Brief, Business_Analysis, MVP_Scope, SRS
- [x] **Đô:** Chốt DEC-02 (nhà cung cấp AI) — OpenAI, chốt 12/12
- [x] **Đô:** Xác nhận DEC-12 (vai trò leave_rules) — chốt 12/12
- [ ] **Đô:** Chạy POC-14 bằng khóa API thật, ghi kết quả
- [ ] **Đô:** Đọc và commit tài liệu kiến trúc + nghiên cứu
- [ ] **Tín:** Đọc và commit Testing_Strategy, đối chiếu SRS
- [ ] **Hiếu:** Chạy Docker (POC-15), ghi kết quả
- [ ] **Hiếu:** Đọc và commit AGENTS.md, Dockerfile, docker-compose.yml

---

## Thứ tự ưu tiên

Nếu không đủ thời gian làm hết, ưu tiên theo thứ tự:

1. **Chốt DEC-02** — không chốt thì các tài liệu kỹ thuật đều thiếu.
2. **Mỗi người commit ít nhất 1 file** — để lịch sử Git có đóng góp của tất cả.
3. **POC-14** — bằng chứng kỹ thuật quan trọng nhất.
4. **POC-15** — chứng minh hệ thống chạy được.
5. **Jira** — dễ làm, mất khoảng 30 phút.
6. **Báo cáo Zalo** — việc cuối cùng, khi mọi thứ đã xong.
