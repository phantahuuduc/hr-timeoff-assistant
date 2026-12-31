# Hướng dẫn kiểm thử cho cả nhóm — test ở đâu, ai viết, chạy thế nào

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đức — vùng 01, kiêm 04. Khi Đức vắng: Đô (vùng 03) |
| Phiên bản | 1.14 — 31/12/2026 (Đức kiêm vùng 04 thay Hiếu; bản 1.13 T-FUNC-08 thêm phần nạp và chặn đơn ngày lễ, HTA-65; bản 1.12 thêm T-SEC-10, HTA-72; bản 1.11 T-FUNC-10, 11, 12 đã có test, HTA-25; bản 1.10 thêm T-CHAT-07, HTA-83; bản 1.9 T-FUNC-04, 05, 06 và T-SEC-07 đã có test, HTA-24; bản 1.8 thêm T-LEAVE-03, HTA-74; bản 1.7 T-OBS-01 đã có đủ test, HTA-53; bản 1.6 T-SEC-04, T-SEC-05 đã có test, HTA-28, HTA-29; bản 1.5 thêm mục 3.1 thử tra quy chế trên máy mình, HTA-15; bản 1.4 thêm T-CHAT-04, T-CHAT-05, HTA-72; bản 1.3 T-APPR-01 đã có test, HTA-26; bản 1.2 thêm T-FUNC-15, HTA-64; bản 1.1 T-FUNC-02 đã có test, HTA-20) |
| Căn cứ | `docs/testing/Testing_Strategy.md` 1.9 (danh sách ca `T-…`), `AGENTS.md` mục 9.2 và 9.4, Jira dự án HTA ngày 24/12/2026 |
| Mục đích | Khi người kiểm thử vắng mặt, ai trong nhóm cũng biết: ca kiểm thử nằm ở đâu, ca nào đã có test tự động, ca nào mình phải viết, chạy bằng lệnh gì |

Tài liệu này không đặt ra ca kiểm thử mới. Định nghĩa từng ca (đầu vào, kết quả mong đợi) vẫn nằm ở Testing_Strategy mục 4. Ở đây chỉ chỉ đường và chia người.

## 1. Ba điều cần nhớ

1. **Ai làm ticket tính năng thì viết test của tính năng đó, trong cùng Pull Request** (`AGENTS.md` 9.2 bước 4). Không chờ người kiểm thử viết hộ. Bảng mục 4 ghi rõ ca `T-…` nào thuộc ticket nào, của ai.
2. **Trước khi mở Pull Request, chạy đủ bộ test như CI** bằng `tools/run_tests.py` (mục 3). Đỏ thì chưa xong.
3. **Ca chạy tay** (kịch bản đầu cuối, đánh giá AI thật) có người phụ trách riêng ở mục 5. Người kiểm thử vắng thì người thay ở cột "Khi vắng" chạy.

## 2. Test nằm ở đâu

| Loại | Thư mục | Cần Docker không | Viết bằng | Ghi chú |
|---|---|---|---|---|
| Định nghĩa ca kiểm thử (mã `T-…`) | `docs/testing/Testing_Strategy.md` mục 4 | — | — | Đọc trước khi viết test |
| Unit test luật nghiệp vụ | `hr_timeoff_assistant/services/domain/leave_rules/tests/` | Không | `unittest` | Ngày lễ, luật phép năm |
| Unit test lõi hexagonal | `hr_timeoff_assistant/services/tests/` | Không | `unittest`, cổng giả trong `fakes.py` | Mọi thứ trong `services/`: công cụ, vòng gọi, phân loại ý định, chuẩn hóa ngày, kiến trúc |
| Test trong Odoo | `hr_timeoff_assistant/tests/` | Có | `TransactionCase`, `HttpCase`, mỗi lớp một nhãn `hta_…` | Model, quyền, endpoint, adapter Odoo. Dữ liệu dùng chung ở `tests/common.py` |
| Đánh giá chất lượng AI | `tools/eval/` (chờ PR #41) | Không, nhưng cần khóa API | Script Python | Chạy tay, có giới hạn chi phí |
| Kịch bản đầu cuối | Testing_Strategy mục 6 | Có | Làm tay, chụp ảnh | E2E-01 đến E2E-04 |
| Bằng chứng | `docs/testing/evidence/HTA-xx_ket_qua_test.txt` | — | Chép từ `run_tests.log` | Mỗi ticket một tệp, nằm trong PR |

Số ca trên `main` ngày 24/12/2026: 26 ca luật nghiệp vụ, 207 ca lõi, 110 ca trong Odoo.

## 3. Chạy test

| Muốn làm | Lệnh (Windows) | Lệnh (macOS, Linux) |
|---|---|---|
| Lần đầu trên máy | `tools\run_tests.cmd --setup` | `sh tools/run_tests.sh --setup` |
| Chạy đủ như CI | Bấm đúp `tools\run_tests.cmd` | `sh tools/run_tests.sh` |
| Chưa mở Docker | `tools\run_tests.cmd --fast` | `sh tools/run_tests.sh --fast` |
| Chỉ một nhóm test Odoo | `tools\run_tests.cmd --tags hta_security` | `sh tools/run_tests.sh --tags hta_security` |
| Chỉ một ca thuần Python | `cd hr_timeoff_assistant` rồi `python -m unittest services.tests.test_fallback` | như Windows |

Danh sách nhãn `hta_…` và số ca của từng nhãn: `AGENTS.md` mục 9.4. Luôn so số ca đã chạy với bảng đó. Odoo chạy 0 ca mà vẫn báo thành công là lỗi môi trường (xem `AGENTS.md` 9.6), không phải test đạt.

### 3.1 Thử phần tra quy chế trên máy mình

Từ DEC-18, phần tạo vector chạy ngay trong Docker. Không ai cần khóa OpenAI. Các lệnh dưới đây giống nhau trên Windows (PowerShell), macOS và Linux, đứng ở thư mục repo.

**Bước 1. Lấy mã và bật dịch vụ.** Máy Mac chip M thêm dòng `EMBED_IMAGE_TAG=cpu-arm64-1.10` vào `.env` trước. Máy khác không phải sửa `.env`.

```bash
git pull
docker compose up -d --build
```

Lần đầu tải khoảng 730 MB, nên dùng mạng ổn định. Các lần sau không cần mạng.

**Bước 2. Chạy script kiểm tra.**

```bash
docker compose run --rm --no-deps -v "${PWD}/tools:/mnt/tools" odoo python3 /mnt/tools/thu_embedding.py
```

Script tự chờ mô hình tải xong. Kết quả mong đợi, giống nhau trên mọi máy (chỉ thời gian là khác):

```
1. Quy chế mẫu: 11 đoạn, vector 384 chiều, 1.3 giây
2. Tìm đúng điều khoản: đứng đầu 47/50, trong 5 đoạn đầu 50/50
3. Một câu hỏi: thường 41 ms, chậm nhất 93 ms
4. Ngưỡng 0.85: giữ 50/50 câu có đáp án, chặn 7/20 câu ngoài quy chế; …
ĐẠT
```

**Bước 3. Thử trong Odoo.** Đăng nhập bằng tài khoản HR, mở **Tài liệu chính sách**, tạo bản ghi, đính kèm `tools/eval/fixtures/quy_che_mau.docx`, bấm **Lập chỉ mục**. Trạng thái phải thành **Đã lập chỉ mục**, số đoạn là 11. Hỏi trợ lý về quy chế thì chờ HTA-16 (PR #52).

| Gặp | Làm |
|---|---|
| Script đứng lâu ở dòng "Đang chờ dịch vụ embedding" | `docker compose logs embedding`. Đang `Downloading` thì đợi. Mất mạng thì dịch vụ tự chạy lại |
| `docker compose ps -a` thấy `embedding` tắt với mã 137 | Docker thiếu RAM. Tắt bớt container của dự án khác, hoặc tăng bộ nhớ trong Docker Desktop lên ít nhất 5 GB, rồi `docker compose up -d` |
| Báo "Chưa cài thư viện openai" | Ảnh Odoo trên máy đã cũ. Chạy lại bước 1, nhớ có `--build`. Gói này chỉ dùng để gọi dịch vụ trong Docker, không gọi OpenAI |
| Mac chip M báo `no matching manifest` | Chưa thêm `EMBED_IMAGE_TAG` ở bước 1 |
| Odoo báo dịch vụ embedding chưa sẵn sàng | Chạy bước 2 cho tới khi `ĐẠT`, rồi bấm **Lập chỉ mục** lại |
| Số ở dòng 2 hoặc 4 khác bảng trên | Gửi nguyên kết quả cho Đô |

`tools/run_tests.py` và CI dùng embedding giả, không cần dịch vụ này.

## 4. Từng ca kiểm thử: đã có chưa, ở đâu, ai viết

Trạng thái:

- **Có**: test tự động đã nằm trên `main`.
- **Một phần**: đã kiểm một phần kết quả mong đợi; phần còn lại thuộc ticket ở cột cuối.
- **Chưa**: tính năng chưa làm. Người làm ticket viết test cùng lúc với mã.
- **Tay**: kiểm bằng kịch bản tay, không có test tự động.

### 4.1 Đã có test tự động

| Mã | Nội dung | Tệp test | Nhãn | Ticket, người viết |
|---|---|---|---|---|
| T-SEC-01 | Không `sudo()` khi đọc dữ liệu cá nhân | `services/tests/test_architecture.py` (`test_only_the_call_log_uses_sudo`) | thuần Python | DEC-14, Đô |
| T-SEC-02 | Hội thoại riêng tư | `tests/test_security.py` | `hta_security` | HTA-05, Đô |
| T-SEC-04 | Lọc dữ liệu gửi ra ngoài | `tests/test_outbound_filter.py`, `services/tests/test_prompt_builder.py` | `hta_privacy` | HTA-28, Đô |
| T-SEC-05 | Nhật ký không chứa định danh | `tests/test_log_privacy.py`, `services/tests/test_log_masking.py` | `hta_log_privacy` | HTA-29, Đô |
| T-SEC-06 | Không có công cụ duyệt | `services/tests/test_architecture.py` (`test_nothing_approves_or_refuses`) | thuần Python | DEC-14, Đô |
| T-SEC-09 | Quản trị đọc hội thoại thì ghi nhật ký | `tests/test_admin_read_audit.py` | `hta_audit` | HTA-52, Đức |
| T-SEC-10 | Không trả lời theo tên người khác | `services/tests/test_people_mention.py`, `services/tests/test_about_others.py`, `services/tests/test_orchestrator.py`, `tests/test_identity.py` | `hta_identity` | HTA-72, Đô |
| T-CHAT-01 | Gửi, nhận tin nhắn | `tests/test_chat_controller.py` | `hta_chat` | HTA-10, Đô |
| T-CHAT-02 | Câu dự phòng | `tests/test_chat_controller.py`, `services/tests/test_fallback.py` | `hta_chat` | HTA-13, Đức |
| T-CHAT-04, T-CHAT-05 | Câu hỏi nối tiếp, lọc lịch sử | `services/tests/test_follow_up.py`, `tests/test_chat_controller.py` | `hta_chat` | HTA-72, Đô |
| T-CHAT-07 | Thẻ hiện lại khi tải lại trang | `services/tests/test_leave_service.py`, `tests/test_leave_confirm.py`, `tests/test_confirmation_card.py` | `hta_confirm`, `hta_card` | HTA-83, Đô |
| T-INT-01 | Phân loại ý định (với nhãn giả) | `services/tests/test_intent_router.py` | thuần Python | HTA-12, Đô |
| T-INT-02 | Từ chối ngoài phạm vi | `services/tests/test_intent_router.py` | thuần Python | HTA-12, Đô |
| T-FUNC-02 | Xung đột lịch | `services/tests/test_leave_conflict.py`, `tests/test_leave_conflict.py` | `hta_leave_conflict` | HTA-20, Đô |
| T-FUNC-09 | Sổ đăng ký công cụ | `services/tests/test_tool_registry.py`, `tests/test_tool_dispatch.py` | `hta_tools` | HTA-18, Đô |
| T-FUNC-13 | Mô hình không tự gửi được đơn | `services/tests/test_tool_loop.py`, `tests/test_tool_dispatch.py` | `hta_tools` | HTA-18, Đô |
| T-FUNC-14 | Tra loại phép và ngày lễ | `services/tests/test_info_tools.py`, `tests/test_info_tools.py` | `hta_info_tools` | HTA-63, Đức |
| T-FUNC-04, 05, 06; T-SEC-07 | Xác nhận tạo đơn, bản nháp hết hạn, Odoo từ chối, chống tạo đơn trùng | `services/tests/test_leave_service.py`, `tests/test_leave_confirm.py` | `hta_confirm` | HTA-24, Tín |
| T-FUNC-10, 11, 12 | Rút đơn chờ duyệt, không rút đơn đã duyệt, không rút đơn người khác | `services/tests/test_cancel_request.py`, `services/tests/test_leave_service.py`, `tests/test_leave_withdraw.py` | `hta_withdraw` | HTA-25, Tín |
| T-FUNC-15 | Đồng nghiệp đang nghỉ | `services/tests/test_team_absences.py`, `tests/test_team_absences.py` | `hta_team_absences` | HTA-64, Đô |
| T-APPR-01 | Đơn chờ duyệt | `services/tests/test_approvals.py`, `tests/test_approvals.py` | `hta_approvals` | HTA-26, Đô |
| T-OBS-01 | Nhật ký gọi công cụ và màn hình xem | `tests/test_tool_dispatch.py`, `tests/test_log_views.py` | `hta_tools`, `hta_log_views` | HTA-18, HTA-53, Đô |
| T-LEAVE-01 | Đánh dấu đơn từ trợ lý | `tests/test_hr_leave.py` | `hta_leave` | HTA-06, Đô |
| T-LEAVE-02 | Tính số ngày theo lịch | `tests/test_leave_calculator.py`, `services/tests/test_leave_calculator_validation.py` | `hta_leave_calc` | HTA-54, Đức |
| T-LEAVE-03 | Cảnh báo nhiều người cùng phòng nghỉ | `services/tests/test_team_absence_warning.py`, `tests/test_team_absence_warning.py` | `hta_team_warning` | HTA-74, Đô |
| T-ARCH-01 | Chiều phụ thuộc hexagonal | `services/tests/test_architecture.py` | thuần Python | DEC-14, Đô |
| T-ARCH-02 | Cổng giữ luật bảo mật | `services/tests/test_architecture.py` | thuần Python | DEC-14, Đô |
| T-OPS-02 | Bộ test tự động chạy xanh | CI `.github/workflows/`, `tools/run_tests.py` | — | HTA-51, Tín; HTA-60, Đức |

### 4.2 Đã có một phần

| Mã | Đã kiểm | Còn thiếu | Ticket, người viết phần còn thiếu |
|---|---|---|---|
| T-CORE-01 | Module cài được (`tests/test_install.py`, `hta_install`) | Gỡ module, đếm `hr.leave` trước và sau. Script ở PR #41 | HTA-03, Tín (script: HTA-31, Hiếu) |
| T-SEC-08 | ACL bốn model, nhân viên không xóa, không đọc nhật ký (`tests/test_security.py`) | Model cấu hình chỉ `base.group_system` truy cập | HTA-07, Tín |
| T-CHAT-03 | Tệp widget nằm trong `web.assets_backend` (`tests/test_assets.py`) | Kịch bản tay qua ba menu | Tay, xem mục 5 |
| T-FUNC-01 | `OdooLeave.balances()` đọc đúng số dư (`tests/test_leave_port.py`, `hta_leave_port`) | Công cụ `get_leave_balance` khớp màn hình Time Off trên 30 ca | HTA-19, Khiêm |
| T-FUNC-08 | Lịch ngày lễ Việt Nam (`services/domain/leave_rules/tests/`); tự nạp vào lịch công ty và chặn đơn vào ngày lễ (`services/tests/test_holiday_periods.py`, `tests/test_vietnam_holidays.py`, nhãn `hta_vn_holidays`) | So `evaluate_leave_request` với `hr.leave.new()` và `get_allocation_data` | HTA-19, Khiêm |
| T-INT-01 | Định tuyến với nhãn giả | ≥ 90% với mô hình thật | HTA-31, Hiếu; chạy thật HTA-70, Khiêm |

### 4.3 Chưa có — viết cùng ticket tính năng

| Mã | Nội dung | Ticket | Người viết | Ghi chú |
|---|---|---|---|---|
| T-CORE-02 | Khóa API không hiện lại dạng rõ | HTA-07 | Tín | Trang Settings chưa có trên nhánh nào |
| T-SEC-03 | Không đọc số dư người khác | HTA-19 | Khiêm | |
| T-DOC-01, 02, 03 | Nạp DOCX, thay bản cũ, trạng thái tài liệu | HTA-14 | Khiêm | |
| T-RAG-01, 02 | Có trích dẫn, ngưỡng từ chối | HTA-16 | Khiêm | |
| T-RAG-03, 04 | Tách đoạn, embedding và kho vector | HTA-15 | Đô | |
| T-FUNC-03 | Lập bản nháp không tạo đơn | HTA-23 | Đức | |
| T-FUNC-07 | Xem đơn của mình | HTA-21 | Tín | |
| T-APPR-02 | Tóm tắt ngữ cảnh trên chatter | HTA-27 | Khiêm | |
| T-OPS-01 | Cài trên máy sạch | HTA-34 | Tín | Làm tay theo README |

PR #16 của Hiếu đã viết sẵn khung cho nhiều ca ở bảng này, gắn `unittest.skipUnless` để tự chạy khi tính năng vào `main`. PR đó chưa merge. Khi merge, người làm ticket chỉ cần bỏ phần bỏ qua và chỉnh cho khớp mã thật, không viết lại từ đầu.

## 5. Ca chạy tay và đánh giá AI

| Việc | Khi nào | Người phụ trách | Khi vắng | Bằng chứng |
|---|---|---|---|---|
| T-CHAT-03 mở trợ lý qua ba menu | Khi sửa widget (HTA-11, HTA-67, HTA-68) | Người sửa widget | Đức | Ảnh chụp trong PR |
| E2E-01 hỏi quy chế | Mốc buổi 10, 13, 15 | Khiêm | Đức | Ảnh chụp |
| E2E-02 xin nghỉ | Mốc buổi 13, 15 | Tín | Đức | Ảnh chụp, id đơn |
| E2E-03 quản lý duyệt | Mốc buổi 15 | Đô | Đức | Ảnh chụp |
| E2E-04 sự cố, tắt Chroma | Mốc buổi 10, 15 | Tín | Đức | Ảnh chụp |
| Đánh giá AI: 50 câu vàng, 20 câu từ chối, 20 câu gọi công cụ, 30 câu ý định | Buổi 10, 13, 16 | Khiêm (HTA-70), dùng script của Hiếu (HTA-31) | Đô | JSON trong `docs/testing/evidence/`, hai người chấm: Khiêm và Tín |

Kịch bản tay dùng Odoo của dự án ở `http://localhost:8070`, cơ sở dữ liệu `hta` (hoặc `hta_demo`). Không dùng cơ sở dữ liệu khác.

## 6. Viết test mới: năm bước

1. Tìm mã `T-…` của tính năng trong Testing_Strategy mục 4. Không có mã thì hỏi Đức (vắng thì hỏi Đô) trước khi tự đặt.
2. Logic không cần Odoo thì viết ở `services/tests/`, dùng cổng giả trong `services/tests/fakes.py`. Phần cần ORM, quyền hay HTTP thì viết ở `hr_timeoff_assistant/tests/`, dùng dữ liệu `nv_a`, `nv_b`, `ql`, `hr`.
3. Gắn `@tagged("post_install", "-at_install", "hta_<nhóm>")`. Nhãn mới thì thêm vào `tests/__init__.py`, bảng ở `AGENTS.md` 9.4 và Testing_Strategy 2.1.
4. Ghi mã `T-…` trong docstring lớp test, để `grep T-FUNC-04` ra được tệp.
5. Chạy `tools/run_tests.py`, chép kết quả vào `docs/testing/evidence/HTA-xx_ket_qua_test.txt`, gắn Đức review (PR của Đức thì gắn Đô).

Không gọi API AI thật trong test tự động. Không gọi `patch.stopall()` trong `HttpCase`. Test cho tính năng chưa có thì dùng `unittest.skipUnless`.

## 7. Lịch sử phiên bản

| Phiên bản | Ngày | Người sửa | Nội dung |
|---|---|---|---|
| 1.0 | 24/12/2026 | Đức (vùng 01) | Bản đầu: vị trí test, cách chạy, trạng thái 46 ca `T-…` trên `main`, người viết theo ticket Jira, người thay khi vắng |
