# Development Backlog & Project Plan — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đức — vùng 01, Team Leader & Delivery |
| Phiên bản | 2.1 — 29/12/2026 (đồng bộ với Jira, xem mục 8) |
| Công cụ theo dõi | Jira, dự án `HTA` (phantahuuduc.atlassian.net) |
| Khung thời gian | Phát triển từ buổi 5 đến buổi 19 (15 buổi), theo lịch chính thức của môn |
| Tác giả | Đức (vùng 01) |
| Người đóng góp | Đô (vùng 03), Khiêm (vùng 02) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 29/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Mỗi Story gắn mã REQ/NFR/BR/DEC/POC của SRS, mỗi Epic gắn phase và deliverable |
| **Understandable** | ✔ | Bảng Sprint rõ ràng, timeline theo buổi học, estimate bằng story point (Fibonacci) |
| **Actionable** | ✔ | Mỗi Story có acceptance criteria, người phụ trách, phụ thuộc, Sprint |
| **Verifiable** | ✔ | Mỗi Sprint có milestone kiểm tra, DoD chung và DoD riêng cho từng Story |
| **Maintainable** | ✔ | Việc chưa xong cuối Sprint chuyển sang Sprint sau với ghi chú. Rủi ro có phản ứng cụ thể |

---

## 1. Quy ước chung

**Đơn vị estimate:** Story Point (thang Fibonacci: 1, 2, 3, 5, 8). Quy ước:
- **1 SP** = việc nhỏ, rõ ràng, 1 người làm trong 1–2 giờ (ví dụ: thêm 1 trường vào model)
- **2 SP** = nửa buổi, cần đọc hiểu trước khi làm
- **3 SP** = một buổi, cần viết code và test
- **5 SP** = 1–2 buổi, nhiều bước, cần tích hợp nhiều phần
- **8 SP** = phức tạp, cần chia nhỏ nếu có thể

**Definition of Done (DoD) chung cho mọi Story:**
1. Mã qua review Pull Request, ít nhất 1 người review
2. Có test tự động hoặc bằng chứng kiểm tra tay ghi trong PR
3. Tài liệu liên quan được cập nhật nếu thay đổi ảnh hưởng
4. Không có khóa API, mật khẩu trong commit
5. CI xanh (sau khi HTA-08 xong)
6. Merge vào `main` không conflict

**Xử lý việc chưa xong cuối Sprint:** chuyển sang Sprint kế tiếp, ghi chú lý do trong Sprint Retrospective trên Jira. Nếu việc bị chặn bởi phụ thuộc, đánh dấu Blocker.

**Mốc gắn theo số buổi học**, không theo ngày cụ thể vì ngày theo lịch của môn. Cột "Vùng" là vùng chịu trách nhiệm chính: 01 Đức, 02 Khiêm, 03 Đô, 04 Hiếu, 05 Tín (xem `PhanCong_VaiTro_Hi5.md`).

---

## 2. Epic theo Phase

| Epic | Phase | Buổi | Sprint | Deliverable (mốc kiểm tra) |
|---|---|---|---|---|
| **E1 — Nền móng module** | Foundation | 5–6 | Sprint 1 | Module cài/gỡ trên Odoo 19 không lỗi; bảng và ràng buộc tạo đúng; CI chạy |
| **E2 — Khung hội thoại** | Chat Framework | 7–8 | Sprint 2 | Gõ câu hỏi trong widget, nhận câu trả lời từ mô hình hoặc câu dự phòng |
| **E3 — Kho tri thức** | Knowledge Base | 9–10 | Sprint 3 | Hỏi quy chế, nhận câu trả lời có trích dẫn từ tài liệu DOCX |
| **E4 — Công cụ nghiệp vụ** | Business Tools | 11–13 | Sprint 4 | **Luồng MVP đầu cuối:** tra số dư → lập đơn → xác nhận → đơn ở Time Off |
| **E5 — Phê duyệt và bảo mật** | Approval & Security | 14–15 | Sprint 5 | Quản lý thấy đơn chờ kèm tóm tắt; lọc dữ liệu nhạy cảm; nhật ký |
| **E6 — Kiểm thử** | Quality Assurance | 16–17 | Sprint 6 | Kiểm thử chéo tài khoản, đánh giá RAG, đường lỗi — tất cả có kết quả |
| **E7 — Đóng gói và bảo vệ** | Release | 18–19 | Sprint 7 | Cài máy sạch thành công; demo trực tiếp; báo cáo cuối |

Ưu tiên dựng module Odoo trước mọi phần AI: Sprint 1 không có việc nào gọi mô hình.

---

## 3. Sprint Backlog

### Sprint 0 — Chuẩn bị (buổi 1–4, đã xong)

Nộp bộ tài liệu, mentor quyết định Readiness Gate. Tạo Jira, phân vai trò, chốt Decision Log.

Việc đã xong:
- Bộ tài liệu: Project Brief, SRS 1.1, SDS 1.1, Business Analysis, MVP Scope, Testing Strategy, AI Research, Odoo Research, Feasibility POC, Decision Log.
- HTA-22 (chuẩn hóa ngày tương đối): 20 ca test xanh.
- HTA-09 (LlmClient và FakeLlmClient): 59 ca test xanh.
- Gói `leave_rules`: 26 ca test xanh.
- Jira: 49 ticket đã tạo, có mô tả.

### Sprint 1 — Nền móng module (buổi 5–6)

**Mục tiêu Sprint:** Module `hr_timeoff_assistant` cài được trên Odoo 19.0, có các model dữ liệu, phân quyền, trang Settings, và CI.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-01 | Dựng môi trường Docker Compose | 3 | Tín | — | `docker compose up` trên máy sạch: Odoo 19.0 + PostgreSQL 16 + Chroma 1.5.9 chạy; lệnh ghi trong README |
| HTA-02 | Dockerfile kế thừa `odoo:19.0` | 2 | Tín | HTA-01 | Ảnh cài `chromadb-client`, `python-docx`, SDK AI; `import chromadb` thành công trong `odoo shell` |
| HTA-03 | Khung module `__manifest__.py` | 2 | Tín | HTA-01 | Manifest `19.0.1.0.0`; cài và gỡ trên DB trống không lỗi; gỡ không xóa bản ghi `hr.leave` |
| HTA-04 | Model hội thoại, tin nhắn, bản nháp, nhật ký | 3 | Đô | HTA-03 | Bảng tạo đúng trong PostgreSQL; `UNIQUE(leave_id)` có trong `pg_constraint`; dùng `models.Constraint` |
| HTA-05 | ACL và record rule | 2 | Đô | HTA-04 | Mỗi model có dòng ACL trong `ir.model.access.csv`; người khác không đọc được hội thoại (T-SEC-02) |
| HTA-06 | Trường `assistant_origin` trên `hr.leave` | 1 | Đô | HTA-03 | Kế thừa thêm trường Boolean; không ghi đè `create`, `write`, `action_approve` |
| HTA-07 | Trang cấu hình trong Settings | 3 | Tín | HTA-03 | Nhập khóa API, mô hình, ngưỡng; lưu `ir.config_parameter`; khóa không hiển thị lại dạng rõ |
| HTA-08 | Bộ test nền và CI | 3 | Hiếu | HTA-03 | `TransactionCase` chạy bằng `--test-enable`; GitHub Actions chạy `ruff` và test trên mỗi PR |

**Tổng Sprint 1:** 19 SP · Milestone: module cài/gỡ thành công, CI xanh.

### Sprint 2 — Khung hội thoại (buổi 7–8)

**Mục tiêu Sprint:** Người dùng mở widget chat, gõ câu hỏi, nhận câu trả lời (hoặc câu dự phòng khi lỗi).

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-09 | `LlmClient` và `FakeLlmClient` | 3 | Đô | HTA-07 | ✅ **Đã xong.** Giao diện `generate`, `classify`, `embed`; timeout 20 s; 59 ca test xanh |
| HTA-10 | Controller `chat/send`, `chat/history` | 3 | Đô | HTA-04 | `type='jsonrpc'`, `auth='user'`; trả JSON `{status, data/error}`; test HttpCase |
| HTA-11 | Widget OWL ở systray | 5 | **Đức** | HTA-10 | Mở từ mọi màn hình Odoo; gửi và nhận tin nhắn; hiển thị lỗi thân thiện bằng tiếng Việt |
| HTA-12 | Phân loại ý định ba nhãn | 3 | Đô | HTA-09 | Mô hình nhỏ trả JSON `{intent, confidence}`; 30 câu mẫu đúng ≥ 90% |
| HTA-13 | Câu trả lời dự phòng | 2 | **Đức** | HTA-09 | Mỗi lỗi ở AI Research mục 7.2 có câu tiếng Việt riêng; test bằng `FakeLlmClient` |
| HTA-51 | Workflow CI trên GitHub Actions | 3 | **Tín** | — | `ruff` và test Odoo chạy trên mỗi PR; dùng ảnh `odoo:19.0`; không cần khóa API |
| HTA-52 | Nhật ký khi quản trị đọc hội thoại người khác | 2 | **Đức** | HTA-10 | Bổ sung thiết kế vào SDS trước; ghi người đọc, hội thoại, chủ hội thoại, thời điểm; không ghi nội dung tin nhắn |
| HTA-55 | Thống nhất quy trình Development của nhóm | 2 | **Đức** | — | `docs/planning/Quy_Trinh_Development.md`; cả 5 thành viên tự kể lại được quy trình bằng lời của mình |

**Tổng Sprint 2:** 23 SP (trừ HTA-09 đã xong = 20 SP còn lại) · Milestone: chat widget hoạt động, CI xanh trên mọi PR.

### Sprint 3 — Kho tri thức (buổi 9–10)

**Mục tiêu Sprint:** Upload tài liệu DOCX, hỏi quy chế và nhận câu trả lời có trích dẫn.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-14 | Tài liệu quy chế, nạp DOCX | 5 | Khiêm | HTA-04 | Tải DOCX ≤ 20 MB; trạng thái `draft`/`processing`/`indexed`/`failed`; thay bản cũ xóa embedding cũ |
| HTA-15 | Tách đoạn và tạo embedding | 5 | Đô | HTA-14, HTA-02 | Đoạn 400 token, chồng 60; tiêu đề mục ở đầu đoạn; nạp Chroma theo lô 20; test unit cho bộ tách |
| HTA-16 | Hỏi đáp có trích dẫn và ngưỡng | 5 | **Khiêm** | HTA-15 | k=5; độ tương đồng từ ngưỡng của mô hình embedding trở lên (E5: 0,85, DEC-18); dưới ngưỡng thì từ chối kèm lý do; nguồn bấm mở được trong Odoo |
| HTA-17 | Bộ 50 câu hỏi vàng và 20 câu từ chối | 3 | Khiêm | HTA-14 | Câu hỏi và đáp án soạn từ tài liệu quy chế mẫu; lưu dạng JSON để script đánh giá dùng được |

**Tổng Sprint 3:** 18 SP · Milestone: hỏi quy chế có trích dẫn hoạt động.

### Sprint 4 — Công cụ nghiệp vụ (buổi 11–13)

**Mục tiêu Sprint:** Luồng MVP chạy đầu cuối: tra số dư → lập đơn → xác nhận → đơn hiện trong Time Off.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-18 | Sổ đăng ký công cụ, vòng gọi | 5 | Đô | HTA-09 | Tối đa 3 lượt gọi mô hình; kiểm tra JSON Schema tham số; gọi tuần tự; ghi nhật ký mỗi lần gọi |
| HTA-19 | `get_leave_balance` | 3 | **Khiêm** | HTA-18 | Gọi `get_allocation_data` bằng `env` người dùng; khớp 100% màn hình Time Off trên 30 ca |
| HTA-20 | `check_leave_conflict` | 3 | **Đô** | HTA-18 | Ngày lễ từ `resource.calendar.leaves`; đồng nghiệp trùng từ `hr.leave.report.calendar` |
| HTA-21 | `get_my_leave_requests` | 2 | **Đức** | HTA-18 | Tối đa 10 đơn gần nhất; trạng thái tiếng Việt cho 5 trạng thái Odoo 19 |
| HTA-22 | Chuẩn hóa ngày tương đối | 3 | Đô | HTA-18 | ✅ **Đã xong.** 20 mẫu test xanh |
| HTA-54 | `leave_calculator` quy đổi số ngày nghỉ | 3 | **Đức** | HTA-18 | Bản ghi ảo `hr.leave.new()` rồi đọc `number_of_days`; không tự cộng trừ ngày; test 6 ca gồm nửa ngày và trùng lễ |
| HTA-23 | Bản nháp đơn nghỉ (phần máy chủ; thẻ xác nhận ở HTA-67) | 5 | **Đức** | HTA-18, HTA-20, HTA-54 | `prepare_leave_request` tạo bản nháp hết hạn 15 phút; trả đủ dữ liệu cho thẻ: loại phép, ngày, số ngày, số dư sau đơn (cảnh báo ở HTA-73) |
| HTA-24 | Xác nhận và tạo đơn | 3 | **Tín** | HTA-23 | Bản nháp còn hạn, chưa dùng; tạo `hr.leave` bằng quyền người dùng; dịch `ValidationError` sang tiếng Việt |
| HTA-25 | Rút đơn đang chờ duyệt | 3 | **Tín** | HTA-24 | Xác nhận hai bước; `unlink` đơn `confirm` của mình; đơn đã duyệt → hướng dẫn vào Odoo |

**Tổng Sprint 4:** 30 SP (trừ HTA-22 đã xong = 27 SP còn lại) · Milestone: luồng MVP đầu cuối.

### Sprint 5 — Phê duyệt và bảo mật (buổi 14–15)

**Mục tiêu Sprint:** Quản lý dùng được trợ lý. Dữ liệu nhạy cảm được lọc. Nhật ký ghi đủ.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-26 | `get_pending_approvals` | 3 | Đô | HTA-18 | Đơn `confirm` của cấp dưới qua record rule `responsible`; không có công cụ duyệt |
| HTA-27 | Tóm tắt ngữ cảnh trên chatter | 3 | Khiêm | HTA-26 | Bốn chỉ số tính bằng ORM; `message_post` khi đơn vào `confirm`; test TransactionCase |
| HTA-28 | Lọc dữ liệu gửi ra ngoài | 3 | **Đô** | HTA-18 | `sanitize()` với tên trường Odoo 19; test khẳng định prompt không chứa khóa cấm |
| HTA-29 | Nhật ký không chứa định danh | 2 | **Đô** | HTA-18 | Lưu loại thao tác, thời gian, kết quả; không lưu nguyên văn câu hỏi; test kiểm tra |
| HTA-53 | Màn hình danh sách nhật ký gọi công cụ | 3 | **Đô** | HTA-29 | View `<list>` lọc theo người dùng, công cụ, khoảng thời gian, trạng thái; form chỉ-đọc; menu theo đúng ACL |

**Tổng Sprint 5:** 14 SP · Milestone: quản lý thấy đơn chờ; bảo mật đạt; quản trị truy vết được sự cố.

### Sprint 6 — Kiểm thử (buổi 16–17)

**Mục tiêu Sprint:** Mọi ca kiểm thử chính đều có kết quả. Chất lượng RAG đạt ngưỡng.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-30 | Kiểm thử chéo tài khoản | 5 | Hiếu | HTA-21, HTA-26 | 3 người dùng; mọi công cụ đọc dữ liệu người khác đều rỗng hoặc `AccessError` |
| HTA-31 | Đánh giá chất lượng trả lời | 5 | Hiếu | HTA-16, HTA-17 | Chạy 50 câu vàng (≥ 85% đúng), 20 câu từ chối (≥ 90% từ chối đúng); lưu kết quả `docs/testing/evidence/` |
| HTA-32 | Kiểm thử đường lỗi | 3 | Hiếu | HTA-13 | Tắt Chroma, khóa sai, quá thời gian chờ → nhánh dự phòng vẫn chạy, không crash |

**Tổng Sprint 6:** 13 SP · Milestone: bằng chứng kiểm thử đầy đủ.

### Sprint 7 — Đóng gói và bảo vệ (buổi 18–19)

**Mục tiêu Sprint:** Sản phẩm cài được trên máy sạch, demo trực tiếp trước hội đồng.

| ID | Story | SP | Người | Phụ thuộc | Acceptance Criteria |
|---|---|---|---|---|---|
| HTA-33 | Dữ liệu demo | 3 | Tín | HTA-24 | Nhân viên, quản lý, loại phép, tài liệu quy chế mẫu nạp bằng data XML |
| HTA-34 | Cài trên máy sạch | 3 | Tín | HTA-33 | README cập nhật; một thành viên khác làm theo từ đầu thành công |
| HTA-35 | Báo cáo cuối và kịch bản demo | 5 | Đức | HTA-34 | Báo cáo thiết kế, công nghệ, kết quả; kịch bản 3 luồng demo; video dự phòng |

**Tổng Sprint 7:** 11 SP · Milestone: demo thành công, nộp báo cáo.

---

## 4. Timeline tổng quan

```
Buổi  1────2────3────4────5────6────7────8────9───10───11───12───13───14───15───16───17───18───19
      ├── Sprint 0 (đã xong) ──┤
      │  Tài liệu, POC, Jira   │
                                ├── Sprint 1 ──┤
                                │  Docker, module, model, CI │
                                                ├── Sprint 2 ──┤
                                                │  LLM, controller, widget, intent │
                                                                ├── Sprint 3 ──┤
                                                                │  DOCX, RAG, trích dẫn │
                                                                                ├──── Sprint 4 ────┤
                                                                                │  Công cụ, lập đơn, xác nhận │
                                                                                                    ├── Sprint 5 ──┤
                                                                                                    │  Phê duyệt, bảo mật │
                                                                                                                    ├── Sprint 6 ──┤
                                                                                                                    │  Kiểm thử     │
                                                                                                                                    ├── Sprint 7 ──┤
                                                                                                                                    │  Đóng gói, demo│
Milestone:        ◆ Tài liệu   ◆ Module chạy   ◆ Chat hoạt     ◆ RAG hoạt      ◆ MVP đầu cuối    ◆ Bảo mật      ◆ KT xong       ◆ Demo
                    nộp           trên Odoo 19     động             động                              đạt                             trực tiếp
```

### Chi tiết theo buổi

| Buổi | Sprint | Việc chính | Người chính | Deliverable |
|---|---|---|---|---|
| 5 | S1 | HTA-01 Docker Compose, HTA-02 Dockerfile, HTA-03 Manifest | Tín | ✅ Odoo 19 chạy trong Docker |
| 6 | S1 | HTA-04 Model, HTA-05 ACL, HTA-06 Trường mới | Đô | ✅ Module cài thành công, 31 test xanh |
| 7 | S2 | HTA-10 Controller, HTA-51 CI, HTA-55 Quy trình Development | Đô, Tín, Đức | API chat hoạt động, CI xanh trên mọi PR |
| 8 | S2 | HTA-07 Settings, HTA-08 Test nền, HTA-11 Widget OWL, HTA-12 Ý định, HTA-13 Dự phòng, HTA-52 Nhật ký quản trị | Tín, Hiếu, Đức, Đô | Chat widget hoạt động |
| 9 | S3 | HTA-14 Nạp DOCX, HTA-15 Tách đoạn & embedding | Khiêm, Đô | Tài liệu được nạp và lập chỉ mục |
| 10 | S3 | HTA-16 Hỏi đáp có trích dẫn, HTA-17 Bộ câu hỏi vàng | Khiêm | RAG hoạt động |
| 11 | S4 | HTA-18 Sổ công cụ, HTA-19 Số dư, HTA-20 Xung đột | Đô, Khiêm | Tra số dư và kiểm tra xung đột |
| 12 | S4 | HTA-21 Xem đơn, HTA-54 Quy đổi số ngày, HTA-23 Bản nháp | Tín, Đức | Bản nháp đơn nghỉ |
| 13 | S4 | HTA-24 Xác nhận tạo đơn, HTA-25 Rút đơn | Tín | **Luồng MVP chạy đầu cuối** |
| 14 | S5 | HTA-26 Đơn chờ duyệt, HTA-27 Tóm tắt chatter, HTA-28 Lọc dữ liệu | Đô, Khiêm, Hiếu | Quản lý dùng được trợ lý |
| 15 | S5 | HTA-29 Nhật ký, HTA-53 Màn hình nhật ký | Hiếu, Đô | Nhật ký và bảo mật hoàn chỉnh |
| 16 | S6 | HTA-30 Kiểm thử chéo, HTA-31 Đánh giá RAG | Hiếu | Bằng chứng kiểm thử |
| 17 | S6 | HTA-32 Đường lỗi | Hiếu | Hệ thống chịu lỗi |
| 18 | S7 | HTA-33 Dữ liệu demo, HTA-34 Cài máy sạch | Tín | Sản phẩm đóng gói |
| 19 | S7 | HTA-35 Báo cáo cuối, demo | Đức | Demo trực tiếp |

---

## 5. Tổng hợp Story Point theo người

Chia lại ngày 20/12/2026 theo nguyên tắc **mọi thành viên đều viết mã**. Việc đặc thù vai trò thì giữ nguyên cho vai trò đó, phần mã còn lại chia đều.

| Người | SP tổng | SP đã xong | SP còn lại | Ticket còn lại |
|---|---|---|---|---|
| Đô (vùng 03) | 34 | 12 (HTA-04, 05, 06, 09, 22) | 22 | HTA-10, 12, 15, 18, 26, 53 |
| Tín (vùng 05) | 27 | 7 (HTA-01, 02, 03) | 20 | HTA-07, 21, 24, 25, 33, 34, 51 |
| Hiếu (vùng 04) | 23 | 0 | 23 | HTA-08, 13, 28, 29, 30, 31, 32 |
| Khiêm (vùng 02) | 22 | 0 | 22 | HTA-14, 16, 17, 19, 20, 27 |
| Đức (vùng 01) | 22 | 0 | 22 | HTA-11, 23, 35, 52, 54, 55 |
| **Tổng** | **128** | **19** | **109** | **32 ticket** |

Khối lượng còn lại chênh nhau nhiều nhất 3 SP (20 đến 23), không ai quá 22% tổng. Trước lần chia này Đô ôm 48/96 SP còn lại, tức một nửa dự án.

Căn cứ chia từng phần:

- **Đô** giữ phần xương sống mà mọi người cắm mã vào: controller, phân loại ý định, tách đoạn và sinh embedding, sổ đăng ký công cụ. Thêm màn hình nhật ký vì model nhật ký do chính Đô dựng ở HTA-04.
- **Khiêm** nhận RAG và hai công cụ tra phép, vì Khiêm là người viết nghiên cứu quy tắc ngày lễ và tích lũy phép năm — hiểu nghiệp vụ sâu nhất trong nhóm.
- **Tín** nhận trọn mạch ghi đơn (xem đơn → tạo đơn → rút đơn), nối liền với dữ liệu demo và việc cài máy sạch Tín làm ở Sprint 7. CI cũng thuộc vùng 05.
- **Đức** nhận widget OWL (độc lập, không chặn ai), bản nháp, quy đổi số ngày. Việc nhật ký quản trị đọc hội thoại buộc Đức đụng vào controller của Đô, có chủ đích để hai người hiểu mã của nhau.
- **Hiếu** giữ nguyên vùng chất lượng, thêm ba phần mã có tính kiểm chứng: câu dự phòng, lọc dữ liệu gửi ra ngoài, nhật ký không chứa định danh.

**Điểm nghẽn cần canh:** HTA-18 của Đô chặn bốn ticket công cụ của Khiêm và Tín. Đô chốt và đẩy phần giao diện sổ công cụ (chữ ký `dispatch`, `declarations`, lược đồ tham số) lên sớm trong buổi 11, để hai người kia viết mã song song thay vì ngồi chờ.

---

## 6. Sơ đồ phụ thuộc (Dependency)

```
HTA-01 ─┬─► HTA-02 ─────────────────────────────────────┐
        ├─► HTA-03 ─┬─► HTA-04 ─┬─► HTA-05             │
        │           │           ├─► HTA-10 ─► HTA-11    │
        │           │           └─► HTA-14 ─┬─► HTA-15 ─┤─► HTA-16
        │           ├─► HTA-06               │           │
        │           ├─► HTA-07 ─► HTA-09 ─┬─► HTA-12   │
        │           │                      ├─► HTA-13   │
        │           │                      └─► HTA-18 ─┬─► HTA-19 ─┐
        │           └─► HTA-08                         ├─► HTA-20 ─┤─► HTA-23 ─► HTA-24 ─► HTA-25
        │                                              ├─► HTA-21 ─┤                      └─► HTA-33
        │                                              ├─► HTA-26 ─┤─► HTA-27
        │                                              ├─► HTA-28  │
        │                                              └─► HTA-29  │
        │                                                          │
        │                                              HTA-30 ◄────┘ (HTA-21 + HTA-26)
        │                                              HTA-31 ◄──── HTA-16 + HTA-17
        │                                              HTA-32 ◄──── HTA-13
        │                                              HTA-33 ─► HTA-34 ─► HTA-35
        └──────────────────────────────────────────────────────────┘
```

**Blocker chính:** HTA-01 (Docker) chặn mọi thứ. HTA-03 (manifest) chặn model và controller. HTA-18 (sổ công cụ) chặn tất cả công cụ nghiệp vụ.

---

## 7. Rủi ro tiến độ

| Rủi ro | Dấu hiệu sớm | Phản ứng |
|---|---|---|
| Buổi 5–6 trễ vì Docker / Odoo 19 | HTA-01 chưa xong cuối buổi 5 | Cả nhóm dừng việc khác, hỗ trợ vùng 05 |
| Mô hình điền ngày sai | POC-14 dưới 17/20 | HTA-22 đã xong, đưa câu sai vào test |
| Hỏi đáp quy chế kém chính xác | HTA-31 dưới 85% | Sửa tài liệu mẫu và cách tách đoạn trước khi đổi mô hình |
| Một thành viên vắng dài | Không có commit 2 buổi liên tiếp | Vùng 01 chia lại việc trong buổi kế tiếp |
| Sprint 4 quá tải cho Đô | Đô chưa xong HTA-19/20 cuối buổi 11 | Tín hỗ trợ HTA-21; Hiếu viết test trước cho HTA-19/20 |
| CI chưa sẵn sàng lâu | HTA-08 chưa xong cuối buổi 6 | Hiếu dành trọn buổi 6 cho CI; vùng 01 hỗ trợ cấu hình GitHub Actions |

---

## 8. Đồng bộ với Jira ngày 29/12/2026

Jira là nguồn đúng về trạng thái và story point. Số dưới đây chốt lúc 08:45 ngày 29/12/2026, không tính Epic. Cột SP ở mục 4 giữ số kế hoạch ban đầu để so được chênh lệch.

### Vì sao Jira có nhiều SP hơn kế hoạch

| Sprint | Kế hoạch 2.0 | Jira | Chênh | Việc phát sinh | Đổi SP |
|---|---|---|---|---|---|
| 1 | 19 | 19 | 0 | — | — |
| 2 | 23 | 37 | +14 | HTA-56 đến HTA-61: góp ý của mentor về tài liệu, chia test, thông điệp commit | — |
| 3 | 18 | 21 | +3 | HTA-62 (5): lớp gọi AI thật | HTA-17: 3 → 1 |
| 4 | 30 | 56 | +26 | HTA-63, 64, 65, 67, 71, 72, 73 (18); HTA-80 đến HTA-84 (10): sửa lỗi và bổ sung bằng chứng | HTA-23: 5 → 3 (phần giao diện sang HTA-67) |
| 5 | 14 | 33 | +19 | HTA-68, 69, 74, 75, 76, 77, 78, 79 | — |
| 6 | 13 | 12 | −1 | HTA-70 (3) | HTA-30, HTA-31: 5 → 3 |
| 7 | 11 | 14 | +3 | HTA-66 (3) | — |
| **Tổng** | **128** | **192** | **+64** | | |

Mentor đối chiếu Sprint 1–4 ngày 28/12: kế hoạch 90 SP, Jira 123 SP. Sau khi thêm HTA-80 đến HTA-84, Jira là 133 SP.

### Tiến độ theo Sprint

| Sprint | Ticket xong | SP xong |
|---|---|---|
| 1 | 8/8 | 19/19 |
| 2 | 14/14 | 37/37 |
| 3 | 5/5 | 21/21 |
| 4 | 11/21 | 33/56 |
| 5 | 7/13 | 18/33 |
| 6 | 3/4 | 9/12 |
| 7 | 0/4 | 0/14 |
| Chưa gắn Sprint | 7/7 | không có SP |
| **Tổng** | **55/76** | **137/192** |

### Đổi người phụ trách

| Ticket | Từ | Sang | Lý do |
|---|---|---|---|
| HTA-21 | Tín | Đức | Tín đang giữ 7 ticket (20 SP), trong đó HTA-24 và HTA-25 chặn luồng tạo đơn |
| HTA-20 | Khiêm | Đô | Đã đổi trước đó trên Jira, ghi lại cho khớp |
| HTA-13 | Hiếu | Đức | Như trên |
| HTA-28, HTA-29 | Hiếu | Đô | Như trên |

### Còn thiếu

- Ngày bắt đầu, ngày kết thúc của từng Sprint và due date: chờ lịch học chính thức theo ngày.
- Original Estimate theo giờ: chờ nhóm thống nhất số giờ làm được mỗi tuần.

### Quy ước báo cáo tiến độ

1. Ghi rõ giờ chốt số liệu.
2. Báo cả ticket và SP, tách theo từng Sprint.
3. Ticket ở *In Progress* từ lúc bắt đầu làm tới khi PR được merge. Mở PR mà Jira còn *To Do* là sai.
