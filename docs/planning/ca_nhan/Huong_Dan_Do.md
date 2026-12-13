# Hướng dẫn cho Đô — vùng 03, Kiến trúc

| | |
|---|---|
| Nhóm | Hi5 — HR & Time Off Assistant |
| Việc bắt buộc | 1. Chạy POC-14 với khóa API thật · 2. Đọc và kiểm lại tài liệu của mình · 3. Đưa lên GitHub |

---

## Việc 1 — Chạy POC-14

POC-14 kiểm tra mô hình có chọn đúng công cụ và điền đúng ngày khi người dùng nói tiếng Việt không. Script `tools/poc/poc14_tool_calling.py` có 3 công cụ và 20 câu hỏi có đáp án sẵn.

**Kết quả mong muốn:** từ 17/20 ca đạt trở lên, p95 dưới 6 giây, file JSON kết quả nằm trong `docs/research/evidence/`, và `Feasibility_POC.md` ghi kết quả.

**Bước 1. Lấy mã nguồn và cài thư viện**

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
pip install openai==3.66.0
```

Bản `3.66.0` là bản ghim trong Dockerfile. Chỉ cần thêm `pip install anthropic==2.19.0` nếu muốn chạy thêm Claude để so sánh (không bắt buộc, vì DEC-02 đã chọn OpenAI).

**Bước 2. Đặt khóa API vào biến môi trường của cửa sổ dòng lệnh đang mở**

| Hệ điều hành | Lệnh |
|---|---|
| macOS, Linux, Git Bash | `export OPENAI_API_KEY="sk-..."` |
| Windows PowerShell | `$env:OPENAI_API_KEY="sk-..."` |
| Windows cmd | `set OPENAI_API_KEY=sk-...` |

Script chỉ đọc biến môi trường, không tự đọc file `.env`. Không dán khóa vào chat nhóm, vào file nào trong repo, hay vào lệnh commit.

**Bước 3. Chạy**

```bash
python tools/poc/poc14_tool_calling.py --provider openai --model gpt-6.2-sol
```

Hai tham số `--provider` và `--model` là bắt buộc. Nếu quên khóa, script dừng ngay với thông báo `Missing credentials`; đặt khóa rồi chạy lại.

**Bước 4. Đọc kết quả**

Dòng cuối có dạng `N/20 dat, p95 = X giay -> docs/research/evidence/POC-14_openai_gpt-6.2-sol.json`.

- **Đạt** khi N ≥ 17 và p95 dưới 6 giây (ngưỡng ghi trong Feasibility_POC.md).
- Mở file JSON, tìm các dòng có `"pass": false`. Mỗi dòng cho biết câu hỏi, công cụ mong đợi, công cụ mô hình chọn, tham số mong đợi và tham số nhận được. Ghi lại các câu sai.
- Nếu **cả 20 ca đều sai** và trường `"error"` có nội dung (sai khóa, sai tên mô hình, hết hạn mức, không có mạng), đây là lỗi môi trường chứ không phải kết quả của mô hình. Sửa nguyên nhân rồi chạy lại, đừng ghi là không đạt.

**Bước 5. Ghi kết quả vào `docs/research/Feasibility_POC.md`, ba chỗ**

1. Bảng "Tổng hợp", dòng POC-14: thay chữ "Chưa thử" bằng kết quả (ví dụ "Đạt 18/20, p95 3,1 giây") và sửa cột "Ảnh hưởng tới thiết kế" cho khớp.
2. Mục "POC-14: gọi công cụ bằng tiếng Việt": đổi tiêu đề bỏ chữ "Chưa thử"; thêm phần **Bằng chứng** (tên file JSON, ngày chạy, tên mô hình, số ca đạt, p95, các câu sai) và phần **Quyết định**.
3. Câu "chưa gọi API thật" trong mục Cách thử không còn đúng, sửa lại.

Phần Quyết định viết theo kết quả. Đạt thì giữ DEC-02 là OpenAI. Dưới 17/20 thì làm đúng như tài liệu đã ghi: thêm bước Python chuẩn hóa ngày trước khi gọi mô hình (đã có sẵn ticket HTA-22) và đưa các câu sai vào bộ kiểm thử.

**Bước 6.** Commit file JSON và file `Feasibility_POC.md`. Trước khi commit chạy `git diff` và `git status`, chắc chắn không có chuỗi bắt đầu bằng `sk-` ở bất kỳ đâu.

---

## Việc 2 — Đọc và kiểm lại tài liệu của mình

| File | Đường dẫn |
|---|---|
| Odoo Technical Research | `docs/research/Odoo_Technical_Research.md` |
| AI Chatbot Research | `docs/research/AI_Chatbot_Research.md` |
| Feasibility & POC | `docs/research/Feasibility_POC.md` |
| SDS | `docs/design/SDS_HR_TimeOff_Assistant.md` |
| Decision Log | `docs/design/Decision_Log.md` |
| Luật ngày lễ và phép năm | `docs/business/rule-ngay-le-va-phep-nam.md` |

Đọc từng file, rồi làm ba việc kiểm sau:

**a. Chạy bộ test của gói `leave_rules` (không cần Odoo, không cần internet)**

```bash
cd hr_timeoff_assistant/services
python -m unittest discover -s leave_rules/tests -t .
```

Kết quả mong đợi: `Ran 26 tests ... OK`. Nếu khác, ghi lại lỗi và báo nhóm.

**b. Đối chiếu một POC với bằng chứng**

Mở `docs/research/evidence/poc_tool_balance_result.json` và mục POC-17 trong Feasibility_POC.md. Số liệu trong file phải khớp với câu chữ trong tài liệu (cấp 5 ngày, chờ duyệt 2 ngày, còn 3 ngày). Các script `poc_*.py` chạy trong `odoo shell` trên một cơ sở dữ liệu mẫu nên chưa chạy lại được trên máy thường; chỉ cần đọc và đối chiếu.

**c. Số hiệu luật "52/2026/QH16"**

Đã tìm thấy: Luật số 52/2026/QH16 (sửa đổi Bộ luật Lao động, Luật Lưu trữ, Luật Bình đẳng giới, Luật Hoạt động chữ thập đỏ và Luật Việc làm), thông qua ngày 21/11/2026, hiệu lực 01/3/2027; ba trang độc lập (thuvienphapluat.vn, luatvietnam.vn, baohiemxahoidientu.vn) cùng ghi số hiệu và ngày này. File `rule-ngay-le-va-phep-nam.md` đã được sửa theo, kèm ba đường dẫn nguồn. Việc của bạn: mở ít nhất một trong ba đường dẫn, tự xác nhận số hiệu, ngày thông qua và ngày hiệu lực khớp với những gì file ghi. Cả ba đều là cơ sở dữ liệu hoặc cổng tin, chưa phải bản Công báo; nếu muốn chắc hơn thì tìm thêm bản Công báo hoặc cổng Quốc hội và ghi vào file.

---

## Việc 3 — Đưa lên GitHub

```bash
git config user.name "Tên của bạn"
git config user.email "email đã đăng ký GitHub"
git checkout -b review/do
git status
git add docs/research/Feasibility_POC.md docs/research/evidence/POC-14_openai_gpt-6.2-sol.json
git commit -m "POC-14: kết quả gọi công cụ tiếng Việt với gpt-6.2-sol"
git push -u origin review/do
```

Sau đó vào trang repo trên GitHub, bấm **Compare & pull request**, nhánh đích là `main`. Nếu `git push` báo không có quyền, cần được thêm làm cộng tác viên của repo trước. Mỗi lần sửa thêm file, `git add` đúng file đó, không dùng `git add .`.

