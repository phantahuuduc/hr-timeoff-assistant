# Bộ kiểm thử HR & Time Off Assistant (Nhóm Hi5, vùng 04)

Sản phẩm triển khai từ `Testing_Strategy.docx` v1.0 (10/12/2026).

| Mục trong tài liệu | Sản phẩm | Vị trí |
|--------------------|----------|--------|
| 2. Các cấp kiểm thử, 4. Kiểm chứng từng tính năng | 38 ca test tự động (Unit / Model / API) | `hr_timeoff_assistant/tests/` |
| 3. Dữ liệu kiểm thử | `nv_a`, `nv_b`, `ql`, `hr`, hai loại phép, dữ liệu tự tạo trong `setUpClass` | `tests/common.py` |
| 1. Nguyên tắc (không gọi API thật) | `FakeLlmClient` | `tests/fake_llm.py` |
| 4. Ca chạy tay và ca cần môi trường thật | Kịch bản tay, script cài/gỡ | `docs/testing/E2E_Scenarios.md`, `tools/scripts/` |
| 5. Đánh giá chất lượng AI | 50 câu vàng, 20 câu từ chối, 20 câu gọi công cụ, 30 câu ý định, script chạy và chấm | `tools/eval/` |
| 6. Kịch bản đầu cuối | 4 kịch bản E2E có bảng bước và ảnh | `docs/testing/E2E_Scenarios.md` |
| 7. Điều kiện vào / ra | Checklist và sheet theo dõi | `docs/testing/Entry_Exit_Checklist.md` |
| 8. Quản lý lỗi | Mẫu Bug Jira, mức độ, quy trình | `docs/testing/Bug_Report_Template.md` |
| Theo dõi kết quả | Ma trận 38 ca + tổng hợp + đánh giá AI + E2E + điều kiện ra | `docs/testing/Test_Case_Matrix.xlsx` |
| Báo cáo buổi 16–17 | Mẫu báo cáo | `docs/testing/Test_Report_Template.md` |

## Cách dùng

### 1. Test Odoo (mục 2)
Chép thư mục `hr_timeoff_assistant/tests/` vào module `hr_timeoff_assistant` (đã có `__init__.py` import sẵn), rồi:

```bash
odoo-bin -d test_hta -i hr_timeoff_assistant --test-enable --test-tags /hr_timeoff_assistant --stop-after-init
```

Chạy hai lần như T-OPS-02: lần một có mạng, lần hai chặn mạng ra ngoài. Cả hai lần phải xanh.

### 2. Đánh giá AI (mục 5), chạy tay
```bash
# kiểm script, không tốn tiền
python tools/eval/run_eval.py --suite all --backend mock --out-dir /tmp/eval_mock

# chạy thật vào Odoo đang chạy
export ODOO_URL=http://localhost:8069 ODOO_DB=<db> ODOO_LOGIN=nv_a ODOO_PASSWORD=<mật khẩu>
python tools/eval/run_eval.py --suite all --backend odoo --model-name <tên mô hình> --max-calls 130 --max-cost-usd 5
python tools/eval/run_eval.py --import-grades docs/testing/evidence/grades_golden_<thời điểm>.csv   # sau khi hai người chấm
pytest tools/eval/tests      # kiểm chính script chấm và dataset
```
Kết quả JSON ghi vào `docs/testing/evidence/` kèm tên mô hình và ngày chạy. Lệnh thoát khác 0 nếu có bộ chưa đạt ngưỡng.

### 3. Cài / gỡ (T-CORE-01)
`ODOO_BIN=./odoo-bin ADDONS=... tools/scripts/t_core_01_install_uninstall.sh`

## Trạng thái kiểm chứng của gói này

**Đã chạy và đạt:** `pytest tools/eval/tests` (12 test: kích thước dataset, nguồn của 50 câu vàng có trong quy chế mẫu, các hàm chấm, ngưỡng, giới hạn chi phí, chạy mock đầu-cuối); `Test_Case_Matrix.xlsx` tính lại không lỗi công thức; `py_compile` toàn bộ file test; `bash -n` script cài/gỡ.

**Chưa chạy được:** các test Odoo trong `hr_timeoff_assistant/tests/` và script cài/gỡ, vì môi trường làm việc không có Odoo 19, PostgreSQL server, Chroma hay mã nguồn module. Cần chạy một lượt trên máy có module và sửa theo kết quả thật.

## Các giả định cần đối chiếu với mã module

Tài liệu không nêu tên model, hàm hay endpoint cụ thể nên toàn bộ tên giả định được gom ở **khối "ĐIỂM NỐI" đầu `tests/common.py`**. Khi mã thật đặt tên khác, chỉ sửa ở đó:

- Model: `hta.conversation`, `hta.message`, `hta.document`, `hta.log` (trường `kind`, `tool_name`, `result`), `hta.leave.draft` (`expires_at`, `leave_id`, `action_confirm()`), `hta.config`; dịch vụ `hta.chat.service.send()`.
- Route: `/hr_timeoff_assistant/chat/send`, `/hr_timeoff_assistant/chat/confirm`.
- Python: `services.llm.get_client`, `tools.registry` (`TOOLS`, `tool()`, `dispatch()`, `declarations()`), `services.privacy` (`FORBIDDEN_KEYS`), `services.chunker.split_document()`, `services.leave_rules.evaluate_leave_request()` (trả `days`, `remaining_after`), `services.vector_store` (`collection_name`, `query`, `get_chunks`, `is_retrievable`, `embed_in_batches`).
- Công cụ: `get_leave_balance`, `check_leave_conflicts` (tên đoán), `prepare_leave_request`, `get_my_leave_requests`, `get_pending_approvals`.
- Hình dạng kết quả công cụ (`balances`, `conflicts`, `requests`, `draft_id`) và phản hồi chat (`status`, `reply`, `sources`, `tool_calls`, `intent`, `route`).
- Bốn chỉ số tóm tắt ở chatter (T-APPR-02) là đoán: số ngày xin, số dư, đồng nghiệp trùng, đơn đang chờ.
- Câu dự phòng tiếng Việt (T-CHAT-02): dict `FALLBACKS` trong `test_chat_intent_docs_rag.py`, sửa cho khớp bản vùng 02 chốt.
- Odoo 19: trường nhóm của `res.users` là `group_ids`; `hr.leave.allocation.action_validate()`; hình dạng `get_allocation_data` theo Odoo 17–19.

## Lưu ý về dữ liệu đánh giá

- `fixtures/quy_che_mau.*` là quy chế **mẫu tự soạn** (số liệu giả định, bám Bộ luật Lao động ở các mục thai sản, nghỉ ốm). Bộ 50 câu vàng và 20 câu không có căn cứ viết dựa trên quy chế mẫu này; mục tiêu là có bộ chạy được ngay. Tài liệu gốc nói vùng 02 soạn các bộ này, nên cần vùng 02 soát lại hoặc thay bằng quy chế thật (cột `status` ghi `draft_for_zone_02_review`).
- Các câu ngày tháng trong bộ gọi công cụ dùng ngày tuyệt đối năm 2027 để kết quả ổn định giữa các lần chạy.
- Bộ gọi công cụ: tài liệu nói 20 câu "đã có trong `tools/poc/poc14_tool_calling.py`". File đó không có trong gói, nên mình soạn 20 câu tương đương; nếu file PoC là bản chuẩn thì đồng bộ lại.
- Chấm bộ câu vàng tự động chỉ là sơ bộ; kết luận cuối theo mục 5 là hai người chấm độc lập.
- Ngày lễ trong test (T-FUNC-08) tự nạp hai ngày 1/9 và 2/9/2027 để ra đúng 4 ngày trừ phép như ví dụ trong tài liệu.
