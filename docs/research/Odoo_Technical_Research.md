# Odoo Technical Research — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đô — vùng 03, Architecture |
| Phiên bản | 1.1 — 14/12/2026 (kiểm chứng lại trích dẫn trên máy thứ hai, mục 7.1) |
| Phiên bản Odoo đích | Odoo 19.0 Community |
| Mã nguồn đối chiếu | `odoo/odoo` nhánh `19.0`, commit `ccb6424153ecfcc4618afac8b7eabdfe2b98d55e` (10/12/2026) |
| Môi trường chạy thử | Python 3.13.18, PostgreSQL 16.15, cơ sở dữ liệu `hi5_poc` có dữ liệu demo |
| Kiểm chứng lại | 14/12/2026, ảnh Docker `odoo:19.0` bản `19.0-20261203`, PostgreSQL 16 (mục 7.1) |
| Tác giả | Đô (vùng 03) |
| Người đóng góp | Đức (vùng 01) |
| Reviewer nội bộ | Đức (vùng 01), Hiếu (vùng 04) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 14/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Mọi khẳng định có dòng mã nguồn Odoo 19 hoặc kết quả chạy thử (mã POC). Liên kết commit cố định |
| **Understandable** | ✔ | Trả lời 5 câu hỏi cụ thể của D3, có bảng tóm tắt model/trường/quyền |
| **Actionable** | ✔ | Nêu rõ model nào đọc, model nào ghi, quyền nào cần, cách gắn module |
| **Verifiable** | ✔ | Kiểm chứng trên 2 máy khác nhau (mục 7.1), commit mã nguồn cố định |
| **Maintainable** | ✔ | Phiên bản 1.1, ghi rõ ngày kiểm chứng lại, chủ sở hữu rõ |

Tài liệu này trả lời năm câu hỏi của hướng dẫn D3: dữ liệu nghỉ phép nằm ở model nào, trợ lý phải đọc và ghi bản ghi nào, Odoo đã tự kiểm tra những luật nào, người dùng nào có quyền gì, và module của nhóm gắn vào đâu. Mọi khẳng định đều có dòng mã nguồn hoặc kết quả chạy thử đi kèm. Ký hiệu `POC-xx` trỏ tới kết quả trong `docs/research/evidence/` và được giải thích ở `Feasibility_POC.md`.

Liên kết mã nguồn dùng tiền tố cố định theo commit để không bị lệch khi nhánh 19.0 cập nhật:
`https://github.com/odoo/odoo/blob/ccb6424153ecfcc4618afac8b7eabdfe2b98d55e/`

## 1. Phiên bản và module liên quan

| Thành phần | Giá trị đã kiểm chứng | Nguồn |
|---|---|---|
| Phiên bản | `version_info = (19, 0, 0, FINAL, 0, '')` | `odoo/release.py` dòng 15 |
| Python hỗ trợ | Từ 3.10 đến 3.14 | `odoo/release.py` dòng 39–40 |
| Module Time Off | `hr_holidays` 19.0.1.6, phụ thuộc `hr`, `calendar`, `resource` | `addons/hr_holidays/__manifest__.py`; bảng `ir_module_module` sau khi cài |
| Ảnh Docker chính thức | Thẻ `odoo:19.0` (hoặc `19`, `19.0-20261203`), nền `ubuntu:noble`. Thẻ `latest` hiện trỏ tới **Odoo 20.0**, không được dùng | `docker-library/official-images` tệp `library/odoo`; `github.com/odoo/docker` commit `5e49be1` (03/12/2026) |

Cài `hr_holidays` lên cơ sở dữ liệu trống bằng `odoo-bin -i hr_holidays` chạy thành công, kéo theo `base`, `hr`, `calendar`, `resource` (xem `ENVIRONMENT.txt`).

## 2. Model và trường trợ lý sử dụng

Chỉ liệt kê những trường mà module của nhóm thật sự đọc hoặc ghi. Cột "Dùng để" nối trường với yêu cầu trong SRS.

### 2.1. `hr.leave` — đơn nghỉ phép

Tệp `addons/hr_holidays/models/hr_leave.py`. Kế thừa `mail.thread.main.attachment` và `mail.activity.mixin` (dòng 72), nên đơn có chatter và gửi được thông báo.

| Trường | Kiểu | Dòng | Dùng để |
|---|---|---|---|
| `employee_id` | Many2one `hr.employee` | 153 | Lọc đơn của chính người hỏi |
| `holiday_status_id` | Many2one `hr.leave.type`, bắt buộc | 138 | Loại phép khi lập đơn |
| `request_date_from`, `request_date_to` | Date | 212–213 | Ngày người dùng nhập; Odoo tự suy ra `date_from`/`date_to` |
| `date_from`, `date_to` | Datetime | 172–174 | Kiểm tra trùng lịch, lịch nhóm |
| `number_of_days` | Float | 176 | Hiển thị số ngày Odoo đã tính |
| `state` | Selection | 129–135 | Trạng thái đơn, xem mục 3 |
| `user_id` | related `employee_id.user_id`, lưu | 136 | Record rule dựa vào trường này |
| `validation_type` | related `holiday_status_id.leave_validation_type` | 150 | Biết đơn cần một hay hai cấp duyệt |
| `can_approve`, `can_validate`, `can_cancel` | Boolean tính toán | 193–196 | Hỏi Odoo xem người dùng hiện tại làm được gì, thay vì tự đoán |
| `private_name` | Char, chỉ nhóm `group_hr_holidays_responsible` | 128 | Lý do nghỉ — trợ lý không đọc |

### 2.2. `hr.leave.type` — loại nghỉ phép

Tệp `addons/hr_holidays/models/hr_leave_type.py`.

| Trường / phương thức | Dòng | Ý nghĩa |
|---|---|---|
| `requires_allocation` | 92 | Loại phép có cần được cấp ngày trước hay không |
| `leave_validation_type` | 87 | `no_validation`, `hr`, `manager`, `both` |
| `request_unit` | 109 | Đơn vị: ngày, nửa ngày, giờ |
| `employee_requests` | 93 | Nhân viên có được tự xin cấp thêm hay không |
| `get_allocation_data(employees, target_date)` | 497 | **Hàm chính thức trả số dư phép**: `max_leaves`, `leaves_taken`, `remaining_leaves`, `virtual_remaining_leaves`… cho từng nhân viên và loại phép |

### 2.3. `hr.leave.allocation` — cấp phép

Tệp `hr_leave_allocation.py`. Trường `employee_id` (74), `holiday_status_id` (70), `number_of_days` (82), `state` (58: `confirm`, `refuse`, `validate1`, `validate`). Trợ lý **không đọc trực tiếp** model này để tính số dư (lý do ở mục 7.3).

### 2.4. `hr.employee` và `res.users`

| Trường | Tệp, dòng | Dùng để |
|---|---|---|
| `res.users.employee_id` | `addons/hr/models/res_users.py` 62 | Từ người đăng nhập ra nhân viên |
| `hr.employee.parent_id` | `addons/hr/models/hr_employee.py` | Quản lý trực tiếp |
| `hr.employee.leave_manager_id` | `addons/hr_holidays/models/hr_employee.py` 19 | **Người duyệt nghỉ phép** của nhân viên; mặc định lấy theo `parent_id` (POC-00) |
| `hr.employee.department_id` | kế thừa từ `hr.version` | Lọc đồng nghiệp cùng phòng |

Từ Odoo 19, `hr.employee` dùng `_inherits = {'hr.version': 'version_id'}` (`hr_employee.py` dòng 45). Một số trường cá nhân chuyển sang `hr.version`: `identification_id` (dòng 73), `ssnid` (78), `passport_id` (79), `wage` (178). Tài khoản ngân hàng là `bank_account_ids` (Many2many, `hr_employee.py` dòng 137) và `primary_bank_account_id` (149) — **không có** trường `bank_account_id`.

### 2.5. `resource.calendar.leaves` — ngày nghỉ lễ chung

Tệp `addons/resource/models/resource_calendar_leaves.py`: `name` (35), `date_from` (45), `date_to` (46), `resource_id` (47), `calendar_id` (39). Ngày lễ áp dụng cho cả công ty là bản ghi có `resource_id` rỗng (POC-08).

### 2.6. `hr.leave.report.calendar` — lịch nghỉ của nhóm

Tệp `addons/hr_holidays/report/hr_leave_report_calendar.py`, là view SQL (`_auto = False`, dòng 12). Có `employee_id`, `department_id`, `start_datetime`, `stop_datetime`, `state`. Trường `description` (lý do nghỉ, dòng 33) và `leave_id` (dòng 43) chỉ mở cho `hr_holidays.group_hr_holidays_user`.

## 3. Vòng đời đơn nghỉ phép trong Odoo 19

```
        tạo đơn
           │
           ▼
      ┌─────────┐   duyệt cấp 1 (validation = both)   ┌───────────┐
      │ confirm │ ───────────────────────────────────► │ validate1 │
      └─────────┘                                      └───────────┘
        │   │                                               │
        │   └──────── duyệt (manager / hr) ──────┐          │ duyệt cấp 2
        │                                        ▼          ▼
        │ từ chối                             ┌──────────────┐
        ▼                                     │   validate   │
   ┌────────┐                                 └──────────────┘
   │ refuse │                                        │ nhân viên hủy (ngày chưa tới)
   └────────┘                                        ▼
                                                ┌────────┐
                                                │ cancel │
                                                └────────┘
```

Các điểm đã kiểm chứng:

- **Không còn trạng thái `draft`.** Danh sách `state` chỉ có `confirm`, `refuse`, `validate1`, `validate`, `cancel`; mặc định là `confirm` (dòng 129–135). Đơn tạo ra là vào hàng chờ duyệt ngay (POC-02).
- **Duyệt** bằng `action_approve()` (dòng 1193). Không có phương thức công khai `action_validate`; bước duyệt cuối là `_action_validate` nội bộ.
- **Từ chối** bằng `action_refuse()` (dòng 1312).
- **Rút đơn đang chờ** là xóa đơn: record rule `hr_leave_rule_employee_unlink` cho nhân viên xóa đơn của chính mình ở trạng thái `confirm` hoặc `validate1` (POC-11b).
- **Hủy đơn đã duyệt** bằng `_action_user_cancel(reason)` (dòng 1351), chỉ khi `can_cancel` đúng. Theo `_get_next_states_by_state` (dòng 1421), nhân viên chỉ hủy được đơn của mình đã `validate1`, `validate` hoặc `refuse`, và ngày bắt đầu chưa qua (POC-11, POC-11c). `action_cancel()` (dòng 1177) chỉ mở cửa sổ wizard, không tự hủy.

## 4. Luật nghiệp vụ Odoo đã tự kiểm tra

Đây là các luật trợ lý **không cần viết lại**. Nếu trợ lý tạo đơn sai, Odoo sẽ ném `ValidationError` và trợ lý chỉ việc diễn giải lỗi đó bằng tiếng Việt.

| Luật | Cơ chế trong mã nguồn | Bằng chứng chạy thử |
|---|---|---|
| Không vượt số dư phép | `_check_validity()` dòng 808, gọi `get_allocation_data` | POC-04: đơn 10 ngày khi còn 3 ngày bị chặn |
| Không trùng ngày với đơn khác của chính mình | thông báo trùng lịch dòng 342, ràng buộc `_check_date` dòng 791 | POC-05 |
| Ngày bắt đầu ≤ ngày kết thúc, số ngày ≥ 0 | `models.Constraint` dòng 235–246 | — |
| Không sửa ngày của đơn đã duyệt | `_check_date_state` dòng 801 | — |
| Số ngày tính theo lịch làm việc, trừ ngày lễ | `_get_durations()` dòng 585 | POC-02: 11–12/01/2027 ra `number_of_days = 2.0` |
| Nhân viên không tự duyệt đơn của mình | `action_approve` ném `UserError` | POC-03 |

## 5. Quyền truy cập

### 5.1. Nhóm quyền của Time Off

Tệp `addons/hr_holidays/security/hr_holidays_security.xml`. Odoo 19 gom nhóm qua `res.groups.privilege` (dòng 3) thay cho `category_id` của các bản cũ.

| Nhóm | Tên hiển thị | Ý nghĩa thực tế |
|---|---|---|
| `base.group_user` | Internal User | Nhân viên: thấy và tạo đơn của chính mình |
| `hr_holidays.group_hr_holidays_responsible` | Time Off Responsible | **Quản lý trực tiếp.** Odoo tự thêm người dùng vào nhóm này khi họ được đặt làm `leave_manager_id` của ai đó (`hr_employee.py` dòng 210–245; POC-00b) |
| `hr_holidays.group_hr_holidays_user` | Officer: Manage all requests | **Cán bộ nhân sự.** Thấy và xử lý đơn của mọi người |
| `hr_holidays.group_hr_holidays_manager` | Administrator | Cấu hình loại phép, cấp phép, toàn quyền |

Điểm này sửa lại SRS V1.0: SRS gán "Quản lý trực tiếp" vào `group_hr_holidays_user`. Nếu làm vậy, trưởng nhóm sẽ thấy đơn nghỉ của cả công ty. Đúng là quản lý trực tiếp chỉ cần được đặt làm `leave_manager_id`, và Odoo tự cấp nhóm `responsible`.

### 5.2. Record rule trên `hr.leave`

| Rule (dòng) | Nhóm | Điều kiện | Quyền |
|---|---|---|---|
| `hr_leave_rule_employee` (34) | Nhân viên | `employee_id.user_id = user` | Đọc |
| `hr_leave_rule_employee_update` (44) | Nhân viên | Đơn của mình chưa duyệt, hoặc mình là `leave_manager_id` | Tạo, sửa |
| `hr_leave_rule_employee_unlink` (61) | Nhân viên | Đơn của mình ở `confirm`/`validate1` | Xóa |
| `hr_leave_rule_responsible_read` (72) | Quản lý | `employee_id.leave_manager_id = user` | Đọc |
| `hr_leave_rule_user_read` (99) | Cán bộ nhân sự | Tất cả | Đọc, ghi, tạo, xóa |
| `hr_leave_rule_multicompany` (133) | Toàn cục | Theo công ty đang chọn | Tất cả |

ACL (`security/ir.model.access.csv`): nhân viên có đủ bốn quyền trên `hr.leave` (dòng 4) và `hr.leave.allocation` (dòng 7), chỉ đọc `hr.leave.type` (dòng 10) và `hr.leave.report.calendar` (dòng 18). Phạm vi thật sự do record rule quyết định.

Kết quả chạy thử bằng quyền người dùng thật, không dùng `sudo()`:

- Nhân viên khác **không** tìm thấy và **không** đọc được đơn của đồng nghiệp — cả `search` lẫn `read` theo id (POC-06, POC-06b).
- Quản lý thấy đơn chờ duyệt của cấp dưới và duyệt được (POC-07, POC-07b).
- Đồng nghiệp cùng phòng **thấy được lịch nghỉ** qua `hr.leave.report.calendar` (tên, khoảng thời gian, trạng thái) nhưng **không đọc được lý do** (POC-10, POC-10b).

## 6. Điểm mở rộng của module `hr_timeoff_assistant`

| Loại | Đối tượng | Cách làm | Ghi chú |
|---|---|---|---|
| Kế thừa model | `hr.leave` | Thêm trường `assistant_origin` (Boolean) và `assistant_conversation_id` | Không ghi đè `create`, `write`, `action_approve` |
| Model mới | Hội thoại, tin nhắn, bản nháp, tài liệu, đoạn, nhật ký | `models.Model` với ACL và record rule riêng | Ràng buộc dùng `models.Constraint` |
| Controller | `/hr_timeoff_assistant/chat/*` | `@http.route(type='jsonrpc', auth='user')` | `type='json'` đã lỗi thời |
| Gửi thông báo | Chatter của `hr.leave` | `message_post` (`mail.thread`) | Tóm tắt ngữ cảnh cho người duyệt |
| Cấu hình | `ir.config_parameter` | Khóa API, mô hình, ngưỡng | Không lưu khóa trong mã |
| Tác vụ định kỳ | `ir.cron` | Hết hạn bản nháp, đóng phiên, dọn nhật ký | — |

Tiền tố `x_` dành cho trường tạo tay hoặc qua Studio: `ir.model` coi tên bắt đầu bằng `x_` là trường thủ công (`odoo/addons/base/models/ir_model.py` dòng 1380). Vì vậy trường mới của module dùng tên `assistant_origin`, không dùng `x_assistant_origin` như SDS V1.0.

## 7. Hệ quả cho thiết kế (những chỗ SRS/SDS V1.0 phải sửa)

Đây là phần quan trọng nhất của tài liệu. Bản nháp V1.0 của SRS/SDS (trước 10/12/2026) viết theo Odoo 17 và chưa ai kiểm chứng; dự án **đã chuyển toàn bộ sang Odoo 19.0** (DEC-01), không còn phần nào dùng Odoo 17. Bảng dưới đây ghi rõ chỗ sai, bằng chứng và cách sửa. Phiên bản 1.1 của SRS và SDS đã áp dụng toàn bộ.

| # | V1.0 viết | Thực tế Odoo 19 | Bằng chứng | Sửa thành |
|---|---|---|---|---|
| 1 | Odoo Community 17.0, ảnh `odoo:17` (đã bỏ) | Baseline môn học là Odoo 19 | D3 slide 7 | Odoo 19.0, ảnh `odoo:19.0` |
| 2 | Ràng buộc `UNIQUE(leave_id)` khai báo bằng `_sql_constraints` | Odoo 19 **bỏ qua** `_sql_constraints`, chỉ in cảnh báo; bảng không có ràng buộc | `odoo/orm/model_classes.py` dòng 162; POC-09 | `models.Constraint('UNIQUE(leave_id)', ...)` |
| 3 | Route `type='json'` | Đã thành bí danh lỗi thời của `type='jsonrpc'` | `odoo/http.py` dòng 814; POC-09 | `type='jsonrpc'` |
| 4 | `get_leave_balance` tự cộng trừ `number_of_days` và đếm số đơn | Đếm số **đơn** chứ không phải số **ngày**; bỏ qua phép cộng dồn, phép hết hạn | Đọc mã SDS mục 5.4.1 | Gọi `hr.leave.type.get_allocation_data()` (POC-01, POC-07c) |
| 5 | Vòng đời `draft → confirm → validate → refuse` | Không có `draft`; có thêm `validate1`, `cancel` | `hr_leave.py` dòng 129–135 | Sơ đồ ở mục 3 |
| 6 | Quản lý trực tiếp thuộc `group_hr_holidays_user` | Nhóm này thấy mọi đơn; quản lý trực tiếp là `leave_manager_id` + nhóm `responsible` | Mục 5.1; POC-00b | Sửa bảng người dùng SRS mục 2.2 |
| 7 | `cancel_leave_request` hủy đơn `draft` hoặc `confirm` | Đơn `confirm` không "hủy" được mà phải xóa | POC-11, POC-11b | Đơn chờ duyệt: rút bằng `unlink()` sau khi xác nhận |
| 8 | `get_team_absences` đọc `hr.leave` dưới quyền người dùng | Nhân viên không đọc được `hr.leave` của người khác nên kết quả luôn rỗng | POC-06, POC-10c | Đọc `hr.leave.report.calendar` (POC-10) |
| 9 | Danh sách khóa nhạy cảm có `bank_account_id` | Trường là `bank_account_ids`, `primary_bank_account_id` | `hr_employee.py` dòng 137, 149 | Cập nhật `FORBIDDEN_KEYS` |
| 10 | Trường `x_assistant_origin` | Tiền tố `x_` dành cho trường thủ công | `ir_model.py` dòng 1380 | `assistant_origin` |
| 11 | Ảnh Odoo có sẵn thư viện cần dùng | `requirements.txt` của Odoo 19 có `PyPDF`/`PyPDF2`, `requests`; **không có** `python-docx`, `chromadb`, SDK OpenAI/Anthropic | `requirements.txt`; ảnh `odoo:19.0` chỉ có gói `python3-pypdf2` 2.12.1, `import pypdf` lỗi (mục 7.1) | Dockerfile riêng kế thừa `odoo:19.0`, cài thêm thư viện; đọc PDF qua `odoo.tools.pdf.PdfReader` |

### 7.1. Kiểm chứng lại trên máy thứ hai (14/12/2026)

Đô đối chiếu lại toàn bộ trích dẫn số dòng trong tài liệu này với mã nguồn trong ảnh Docker `odoo:19.0` (`odoo --version` → `Odoo Server 19.0-20261203`, mã nguồn ở `/usr/lib/python3/dist-packages/odoo`), không dùng bản clone ở commit `ccb6424`. Cách làm: in đúng dòng được trích bằng `docker exec odoo19 sed -n '<dòng>p' <tệp>` và so với nội dung tài liệu ghi.

| Nhóm trích dẫn | Số trích dẫn | Kết quả |
|---|---|---|
| `release.py` dòng 15, 39–40 (phiên bản, Python 3.10–3.14) | 3 | Khớp |
| `hr_leave.py`: kế thừa (72), `state` (129–135), `models.Constraint` (235–246), thông báo trùng lịch (342), `_get_durations` (585), `_check_date` (791), `_check_date_state` (801), `_check_validity` (808, có gọi `get_allocation_data`), `action_cancel` (1177), `action_approve` (1193), `action_refuse` (1312), `_action_user_cancel` (1351), `_get_next_states_by_state` (1421) | 13 | Khớp |
| `hr_employee.py` (module `hr`): `_inherits` (45), `bank_account_ids` (137), `primary_bank_account_id` (149); `hr_version.py`: `identification_id` (73), `ssnid` (78), `passport_id` (79), `wage` (178) | 7 | Khớp |
| `hr_holidays/models/hr_employee.py` dòng 210–245: `write` gán `leave_manager_id` | 1 | Khớp |
| `hr_leave_report_calendar.py`: `_auto = False` (12), `description` (33), `leave_id` (43) chỉ cho `group_hr_holidays_user` | 3 | Khớp |
| `hr_holidays_security.xml` dòng 3 (`res.groups.privilege`); `ir.model.access.csv` dòng 4, 7, 10, 18 | 5 | Khớp |
| `model_classes.py` 162, `http.py` 814, `ir_model.py` 1380, `res_groups.py` 36 (`privilege_id`) | 4 | Khớp |

Kiểm tra thêm ngoài các trích dẫn:

- View của `hr_holidays` trên ảnh này: 5 tệp dùng `<list>`, 0 tệp dùng `<tree>` — khớp AGENTS.md mục 6.
- Ảnh `odoo:19.0` **không có** `python-docx`, `chromadb`, `openai`, `anthropic` (import đều lỗi) — khớp mục 7 dòng 11.
- **Điểm cần sửa:** ảnh có gói Debian `python3-pypdf2` 2.12.1, **không có** `pypdf`; `import pypdf` báo `ModuleNotFoundError`. Câu "`pypdf` có sẵn trong Odoo" trong SDS (đã sửa 14/12), AGENTS.md, README.md và SRS là chưa chính xác. Module đọc PDF qua `odoo.tools.pdf.PdfReader`, lớp bọc của Odoo tự chọn thư viện PDF có sẵn; đã thử đọc trang và `extract_text()` thành công.
- Các khẳng định dựa trên chạy thử (#4, #6, #7, #8 ở bảng mục 7) đã chạy lại `poc_hr_holidays.py`, `poc_team_cancel.py`, `poc_cancel.py` trên cùng môi trường: 23/23 kết quả trùng bằng chứng cũ (chi tiết ở `Feasibility_POC.md`).
- Số dòng có thể lệch khi Odoo cập nhật; khi trích dẫn nên ghi kèm phiên bản và tìm lại bằng `grep -n` theo nội dung.

## 8. Câu hỏi còn mở

| Câu hỏi | Vì sao chưa trả lời | Ai, khi nào |
|---|---|---|
| Ảnh `odoo:19.0` cài thêm `chromadb-client`, `python-docx`, SDK AI có chạy ổn không | Máy chạy POC không có Docker daemon | Vùng 05, buổi 5 |
| Odoo 19 có thay đổi API của systray OWL so với bản 17 không | Chưa dựng widget | Vùng 03, buổi 7 |
| Loại phép theo giờ (`request_unit = hour`) tính số dư thế nào khi hỏi qua trợ lý | POC chỉ thử loại phép theo ngày | Vùng 04, buổi 11 |
