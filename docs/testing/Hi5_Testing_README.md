# Bộ kiểm thử HR & Time Off Assistant (Nhóm Hi5, vùng 04)

Sản phẩm triển khai từ `Testing_Strategy.md` (nhóm Hi5, vùng 04).

| Mục trong tài liệu | Sản phẩm | Vị trí |
|--------------------|----------|--------|
| 2. Các cấp kiểm thử, 4. Kiểm chứng từng tính năng | 38 ca test tự động (Unit / Model / API) | `hr_timeoff_assistant/tests/` |
| 3. Dữ liệu kiểm thử | `AssistantCase` + `HtaCommon` (`nv_a`, `nv_b`, `ql`, `hr`, hai loại phép) | `hr_timeoff_assistant/tests/common.py` |
| 1. Nguyên tắc (không gọi API thật) | `FakeLlmClient` | `hr_timeoff_assistant/services/adapters/fake_llm.py` |
| 4. Ca chạy tay và ca cần môi trường thật | Kịch bản tay, script cài/gỡ | `docs/testing/E2E_Scenarios.md`, `tools/scripts/` |
| 5. Đánh giá chất lượng AI | 50 câu vàng, 20 câu từ chối, 20 câu gọi công cụ, 30 câu ý định, script chạy và chấm | `tools/eval/` |
| 6. Kịch bản đầu cuối | 4 kịch bản E2E có bảng bước và ảnh | `docs/testing/E2E_Scenarios.md` |
| 7. Điều kiện vào / ra | Checklist và sheet theo dõi | `docs/testing/Entry_Exit_Checklist.md` |
| 8. Quản lý lỗi | Mẫu Bug Jira, mức độ, quy trình | `docs/testing/Bug_Report_Template.md` |
| Theo dõi kết quả | Ma trận 38 ca + tổng hợp + đánh giá AI + E2E + điều kiện ra | `docs/testing/Test_Case_Matrix.xlsx` |
| Báo cáo buổi 16–17 | Mẫu báo cáo | `docs/testing/Test_Report_Template.md` |

## Cách dùng

### 1. Test Odoo 19 và mã Python (mục 2)
Chạy đủ 3 phần như CI (`ruff`, test thuần Python, test trong Odoo 19 qua Docker):

```bash
python tools/run_tests.py
```

Hoặc chạy trực tiếp trong Docker:

```bash
docker compose run --rm odoo odoo -d hta_test -i hr_timeoff_assistant --test-enable --test-tags /hr_timeoff_assistant --stop-after-init
```

### 2. Đánh giá AI (mục 5), chạy tay
```bash
# tự kiểm script chấm điểm và dataset (chỉ dùng unittest chuẩn Python)
python -m unittest discover -s tools/eval/tests -v

# kiểm script đầu-cuối, không tốn tiền
python tools/eval/run_eval.py --suite all --backend mock --out-dir /tmp/eval_mock

# chạy thật vào Odoo đang chạy
export ODOO_URL=http://localhost:8069 ODOO_DB=hta ODOO_LOGIN=nv_a ODOO_PASSWORD=<mật khẩu>
python tools/eval/run_eval.py --suite all --backend odoo --model-name <tên mô hình> --max-calls 130 --max-cost-usd 5
python tools/eval/run_eval.py --import-grades docs/testing/evidence/grades_golden_<thời điểm>.csv   # sau khi hai người chấm
```
Kết quả JSON ghi vào `docs/testing/evidence/` kèm tên mô hình và ngày chạy. Không commit kết quả `mock`.

### 3. Cài / gỡ (T-CORE-01)
```bash
ODOO_BIN=./odoo-bin ADDONS=... tools/scripts/t_core_01_install_uninstall.sh
```

## Trạng thái kiểm chứng

- **Đã chạy và đạt trên Odoo 19 + CI:** bộ test Odoo 19 trong `hr_timeoff_assistant/tests/` đã chạy xanh trên `main` (`139` ca, `0 failed, 0 error(s)`, `ruff` sạch). Các ca phụ thuộc tính năng chưa merge (HTA-07, HTA-14..16, HTA-19..27) được gắn `unittest.skipUnless` theo đúng đường dẫn SDS 3.2 và tự động kích hoạt khi tính năng vào `main`.
- **Đã chạy và đạt phía Python (`tools/eval`):** `python -m unittest discover -s tools/eval/tests -v` (**13/13** ca đạt); `ruff check hr_timeoff_assistant tools/eval` (**0 lỗi**); chạy mock đầu-cuối đạt cả 4 bộ.

## Đối chiếu điểm nối với kiến trúc hexagonal (SDS 3.2, DEC-14)

Toàn bộ tên model, route và đường dẫn Python của bộ test vùng 04 được gom ở khối **"ĐIỂM NỐI"** trong `hr_timeoff_assistant/tests/common.py`:

- **Model thật:** `hr.timeoff.assistant.conversation`, `hr.timeoff.assistant.message`, `hr.timeoff.assistant.draft` (`UNIQUE(leave_id)`), `hr.timeoff.assistant.log` (`kind`, `operation`, `success`).
- **Route:** `/hr_timeoff_assistant/chat/send`, `/hr_timeoff_assistant/chat/history`, `/hr_timeoff_assistant/chat/confirm`.
- **Python (hexagonal):** `controllers.chat_controller.ChatController._llm_client`, `services.adapters.fake_llm.FakeLlmClient`, `services.application.orchestrator.Orchestrator`, `services.application.tools.registry`, `services.application.prompt_builder` (`FORBIDDEN_KEYS`, `sanitize`), `services.adapters.odoo_call_log.OdooCallLog`, `services.adapters.odoo_leave.OdooLeave`, `services.domain.leave_rules.leave_policy.evaluate_leave_request`, `services.adapters.chroma_index` (chờ HTA-15), `services.domain.approval_summary` (chờ HTA-26).
- **Công cụ (SDS 5.4.2):** `get_leave_balance`, `check_leave_conflict`, `prepare_leave_request` (tham số `leave_type_name`), `get_my_leave_requests`, `get_pending_approvals`.
- **Odoo 19:** trường nhóm của `res.users` là `group_ids`; `hr.leave.type.requires_allocation` là `Boolean` (`True`/`False`); `hr.leave.allocation.action_approve()`.

## Lưu ý về dữ liệu đánh giá

- `tools/eval/fixtures/quy_che_mau.*` là quy chế **mẫu tự soạn**; bộ 50 câu vàng và 20 câu từ chối sẽ được đồng bộ với bản chính thức của vùng 02 (HTA-17) trước khi chạy đánh giá thật.
- Nhãn trong `intent_labeled.jsonl` khớp 3 nhãn của `INTENT_LABELS`: `policy_query`, `data_action`, `out_of_scope`.
- Ngưỡng đánh giá giữ theo SRS và `Testing_Strategy.md` mục 5: `≥ 80%` câu vàng (NFR-06), `≥ 95%` câu từ chối (NFR-07), `≥ 17/20` gọi công cụ, `≥ 90%` phân loại ý định.
- Ngày lễ trong test T-FUNC-08 dùng Quốc khánh 2/9 và 3/9/2027 (khớp `vn_holidays.py`, cho đúng 4 ngày trừ phép trong khoảng 30/8–06/9/2027).
