# Technical Feasibility & POC — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đô — vùng 03, Architecture; Hiếu (vùng 04) rà soát bằng chứng |
| Phiên bản | 1.1 — 14/12/2026 (chạy lại POC-00→11 và POC-17 trên máy thứ hai; cập nhật tình trạng POC-14) |
| Môi trường | Odoo 19.0 commit `ccb6424`, Python 3.13.18, PostgreSQL 16.15, cơ sở dữ liệu `hi5_poc` có dữ liệu demo |
| Bằng chứng | `docs/research/evidence/` |
| Tác giả | Đô (vùng 03) |
| Người đóng góp | Hiếu (vùng 04), Đức (vùng 01) |
| Reviewer nội bộ | Hiếu (vùng 04), Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 14/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | 17 POC có mã duy nhất, mỗi POC gắn quyết định trong Decision Log. Bằng chứng ở `docs/research/evidence/` |
| **Understandable** | ✔ | Mỗi POC theo 5 bước của D3: câu hỏi → giả thuyết → cách thử → bằng chứng → quyết định |
| **Actionable** | ✔ | Mỗi POC có quyết định rõ: dùng hay bỏ, ảnh hưởng tới thiết kế thế nào |
| **Verifiable** | ✔ | POC-00→11 và POC-17 chạy lại trên máy thứ hai, 23/23 kết quả khớp. POC-14, POC-15 ghi rõ "Chưa thử" |
| **Maintainable** | ✔ | Phiên bản 1.1, ghi rõ ngày chạy lại, môi trường cụ thể, chủ sở hữu rõ |

Mỗi thử nghiệm đi theo năm bước của D3: câu hỏi → giả thuyết → cách thử → bằng chứng → quyết định. Chỉ thử những giả định mà nếu sai thì thiết kế phải đổi. Thử nghiệm chưa chạy được ghi rõ **Chưa thử**, không đánh dấu là đã xác nhận.

## Tổng hợp

| Mã | Câu hỏi | Kết quả | Ảnh hưởng tới thiết kế |
|---|---|---|---|
| POC-01 | Đọc số dư phép bằng API chính thức được không? | Đạt | Dùng `get_allocation_data()`, bỏ cách tự tính |
| POC-02 | Nhân viên tạo `hr.leave` bằng quyền của mình được không, trạng thái là gì? | Đạt, `state = confirm` | Không có bước "nháp" trong Odoo; bản nháp nằm ở model riêng của module |
| POC-03 | Nhân viên tự duyệt được không? | Bị chặn | Không cần tự viết kiểm tra |
| POC-04 | Odoo có tự chặn vượt số dư không? | Có | Trợ lý chỉ cảnh báo sớm, Odoo là chốt cuối |
| POC-05 | Odoo có tự chặn trùng ngày không? | Có | Như trên |
| POC-06 | Nhân viên có đọc được đơn của người khác không? | Không, cả `search` lẫn `read` | Chạy công cụ bằng `env` người dùng là đủ an toàn |
| POC-07 | Quản lý thấy và duyệt được đơn cấp dưới không? Số dư có giảm? | Đạt | Công cụ `get_pending_approvals` khả thi |
| POC-08 | Ngày lễ chung lưu ở đâu? | `resource.calendar.leaves`, `resource_id` rỗng | Công cụ `get_public_holidays` khả thi |
| POC-09 | `_sql_constraints` và `type='json'` còn dùng được trên Odoo 19 không? | **Không** | Đổi sang `models.Constraint` và `type='jsonrpc'` |
| POC-10 | Nhân viên xem lịch nghỉ đồng nghiệp bằng cách nào? | Qua `hr.leave.report.calendar`; không thấy lý do nghỉ | Đổi nguồn dữ liệu của `get_team_absences` |
| POC-11 | Nhân viên rút / hủy đơn thế nào? | Đơn chờ: xóa. Đơn đã duyệt, chưa tới ngày: `_action_user_cancel` | Viết lại REQ-FUNC-07 |
| POC-12 | ChromaDB lưu bền, lọc theo metadata, khoảng cách cosine? | Đạt | Ngưỡng 0,62 tương đồng = khoảng cách ≤ 0,38 |
| POC-13 | Trích văn bản tiếng Việt từ DOCX và PDF có giữ dấu không? | DOCX đạt; PDF mẫu **không đạt** | DOCX là định dạng chính; PDF phải qua xem trước |
| POC-16 | Tính số ngày nghỉ cho bản nháp mà không tạo đơn được không? | Đạt, dùng `hr.leave.new()` | Thẻ xác nhận hiển thị đúng số ngày Odoo sẽ tính |
| POC-17 | Hàm `get_leave_balance` viết trong SDS 1.1 có chạy đúng không? | Đạt (chạy lại 14/12 trên máy thứ hai, khớp) | Mã mẫu trong SDS đã được chạy thật, không chỉ là mã minh họa |
| POC-14 | Mô hình chọn đúng công cụ và điền đúng ngày từ câu tiếng Việt không? | **Chưa thử** — chưa có khóa API | Nhà cung cấp AI chờ mentor tư vấn; DEC-02 chốt lại sau khi có kết quả |
| POC-15 | Ảnh `odoo:19.0` cài thêm thư viện và chạy cùng Chroma bằng Compose được không? | **Đạt có điều kiện** (15/12/2026): dựng được ảnh sau khi sửa Dockerfile, `db`/`chroma`/`odoo` chạy, `heartbeat()` của Chroma từ `odoo shell` trả về số; phần cài module chuyển sang HTA-03 | Dùng `docker compose run --rm`, không dùng `exec`, cho lệnh Odoo; Dockerfile cần `--ignore-installed typing_extensions` |

## Chi tiết

Các mã POC-00 đến POC-11 chạy trong `odoo-bin shell` với người dùng thật (`base.group_user`), không dùng `sudo()` cho thao tác đang kiểm tra. Mỗi script kết thúc bằng `rollback`, không để lại dữ liệu. Chạy lại:

```bash
python odoo-bin shell -d hi5_poc --no-http < docs/research/evidence/poc_hr_holidays.py
```

### POC-00 → POC-08: hành vi của `hr_holidays`

- **Câu hỏi.** Những luật nghỉ phép nào Odoo 19 đã tự thực thi, và quyền người dùng thật sự đến đâu?
- **Giả thuyết.** Odoo tự chặn vượt số dư, trùng ngày, tự duyệt; record rule tách dữ liệu giữa nhân viên.
- **Cách thử.** Script `poc_hr_holidays.py`: tạo 3 người dùng nội bộ (quản lý, nhân viên 1 là cấp dưới, nhân viên 2), loại phép "Compensatory Days" (cần cấp phép, quản lý duyệt), cấp 5 ngày cho nhân viên 1, rồi thao tác bằng quyền từng người.
- **Bằng chứng** (`poc_hr_holidays_result.json`):

| Mã | Kết quả quan sát |
|---|---|
| POC-00 | `leave_manager_id` của nhân viên 1 tự nhận quản lý khi đặt `parent_id` |
| POC-00b | Quản lý tự được thêm vào `group_hr_holidays_responsible` |
| POC-01 | `get_allocation_data` trả `max_leaves = 5.0`, `virtual_remaining_leaves = 5.0` |
| POC-02 | Đơn 11–12/01/2027 tạo được, `state = confirm`, `number_of_days = 2.0` |
| POC-03 | `UserError: You cannot approve this leave.` |
| POC-04 | `ValidationError: … does not have a valid allocation … to cover that request.` |
| POC-05 | `ValidationError: You've already booked time off which overlaps with this period` |
| POC-06 | Nhân viên 2 `search` ra 0 bản ghi; `read` theo id ném `AccessError` |
| POC-07 | Quản lý thấy 1 đơn chờ, `can_validate = True`; sau `action_approve` đơn thành `validate`, số dư còn 3,0 |
| POC-08 | Dữ liệu demo có 1 ngày lễ chung "Public Time Off" |

- **Chạy lại độc lập (14/12/2026, Đô).** Cùng môi trường với lần chạy lại POC-17 (Odoo `19.0-20261203`, cơ sở dữ liệu mới có demo). `poc_hr_holidays.py`: 15/15 dòng kết quả trùng `poc_hr_holidays_result.json` (chỉ khác id bản ghi). `poc_team_cancel.py` (POC-10, 10b, 10c, 11): 5/5 trùng. `poc_cancel.py` (POC-11b, 11c): 3/3 trùng. Sau khi chạy không còn người dùng `poc_*` hay phòng ban `POC*`, các script đã rollback sạch.
- **Quyết định.** Module không viết lại kiểm tra số dư, trùng ngày, quyền duyệt. Công cụ gọi ORM bằng quyền người dùng; khi Odoo ném lỗi thì dịch lỗi sang tiếng Việt.

### POC-09: ràng buộc và route trên Odoo 19

- **Câu hỏi.** SDS V1.0 dùng `_sql_constraints` cho `UNIQUE(leave_id)` (chống tạo đơn trùng khi bấm xác nhận hai lần) và `@http.route(type='json')`. Odoo 19 còn hỗ trợ không?
- **Giả thuyết.** Có thể đã đổi, vì mã nguồn `hr_leave.py` dùng `models.Constraint`.
- **Cách thử.** Addon tối thiểu `poc_hi5_check` có hai model giống hệt nhau, một khai báo `_sql_constraints`, một khai báo `models.Constraint`; một controller có cả `type='json'` và `type='jsonrpc'`. Cài addon, đọc log và truy vấn `pg_constraint`.
- **Bằng chứng.** Log: `Model attribute '_sql_constraints' is no longer supported, please define models.Constraint on the model.` và `DeprecationWarning: Since 19.0, @route(type='json') is a deprecated alias to @route(type='jsonrpc')` (`POC-09_warnings.txt`). PostgreSQL chỉ có `poc_draft_new_one_leave_per_draft UNIQUE (leave_id)`; bảng dùng `_sql_constraints` **không có ràng buộc nào** (`poc09_pg_constraints.txt`).
- **Quyết định.** Đây là lỗi thiết kế thật: nếu giữ nguyên, BR-09 mất lớp bảo vệ cuối cùng mà không có lỗi nào hiện ra. SDS 1.1 dùng `models.Constraint` cho mọi ràng buộc và `type='jsonrpc'` cho mọi endpoint. Kiểm thử T-SEC-07 kiểm tra ràng buộc có mặt trong cơ sở dữ liệu.

### POC-10: lịch nghỉ của đồng nghiệp

- **Câu hỏi.** `get_team_absences` cần cho nhân viên biết ai cùng phòng đang nghỉ. Đọc `hr.leave` có được không?
- **Cách thử.** `poc_team_cancel.py`: hai nhân viên cùng phòng; A tạo đơn; B tìm qua `hr.leave` và qua `hr.leave.report.calendar`.
- **Bằng chứng.** Qua `hr.leave`: 0 bản ghi (POC-10c). Qua `hr.leave.report.calendar`: thấy `('POC A: 16:00 hours', '2027-03-08 07:00:00', 'confirm')` (POC-10). Đọc trường `description`: `AccessError` (POC-10b).
- **Quyết định.** Công cụ đọc `hr.leave.report.calendar` bằng quyền người dùng, chỉ lấy tên, khoảng ngày. BR-08 được Odoo bảo đảm sẵn.

### POC-11: rút và hủy đơn

- **Câu hỏi.** Nhân viên "hủy đơn chưa duyệt" bằng cách nào trên Odoo 19?
- **Cách thử.** `poc_team_cancel.py` và `poc_cancel.py`.
- **Bằng chứng.** Gọi `_action_user_cancel` trên đơn `confirm`: `ValidationError: This time off cannot be cancelled.` (POC-11). Xóa đơn `confirm` bằng quyền nhân viên: thành công (POC-11b). Đơn do quản lý duyệt, ngày ở tương lai: nhân viên gọi `_action_user_cancel` được, `state = cancel` (POC-11c).
- **Quyết định.** REQ-FUNC-07 đổi thành "rút đơn đang chờ duyệt" (xóa, có xác nhận). Hủy đơn đã duyệt vẫn ngoài phạm vi trợ lý theo BR-01, dù Odoo cho phép — người dùng làm trên giao diện Odoo.

### POC-12: ChromaDB

- **Cách thử.** `chromadb` 1.5.9, `PersistentClient`, collection cosine, 3 đoạn có `category`, truy vấn kèm `where={'category': 'leave'}`.
- **Bằng chứng.** Trả đúng 2 đoạn loại `leave`, khoảng cách 0,0012 và 0,0018 (`POC-12_chromadb.txt`).
- **Quyết định.** Giữ ChromaDB. Chroma trả **khoảng cách** cosine (1 − tương đồng), nên ngưỡng 0,62 trong SRS cài đặt thành `distance <= 0.38`. Odoo kết nối Chroma chạy riêng qua gói `chromadb-client` (bản 1.5.9 có trên PyPI), không cài `chromadb` đầy đủ vào ảnh Odoo.

### POC-13: trích văn bản tiếng Việt

- **Cách thử.** Tạo `quyche.docx` (tiêu đề, đoạn, bảng) bằng `python-docx`, xuất PDF bằng LibreOffice, trích lại bằng `python-docx`, `pypdf`, `pdfminer.six`, `PyMuPDF`.
- **Bằng chứng.** DOCX: đúng nguyên văn cả đoạn lẫn bảng. PDF: tiêu đề đúng, phần thân vỡ dấu với cả ba thư viện ("Ng i lao đ ng k t hôn…"), chuẩn hóa NFC không cứu được (`POC-13_vietnamese_extraction.txt`).
- **Giới hạn.** Mới thử một tệp PDF, chưa đủ để nói mọi PDF đều lỗi.
- **Quyết định.** DOCX là định dạng chính. PDF vẫn nhận nhưng bắt buộc qua màn hình xem trước đoạn (REQ-DOC-05) và bị từ chối nếu tỷ lệ dấu thanh đứng riêng vượt ngưỡng. Không dùng PyMuPDF vì giấy phép AGPL.

### POC-16: số ngày nghỉ cho bản nháp

- **Câu hỏi.** Thẻ xác nhận cần hiện số ngày trước khi đơn tồn tại. Có cách lấy đúng con số Odoo sẽ tính mà không tạo `hr.leave` không?
- **Cách thử.** `poc_draft_days.py`: tạo bản ghi ảo `env['hr.leave'].with_user(u).new({...})` cho hai khoảng ngày, đếm số `hr.leave` trước và sau.
- **Bằng chứng.** Thứ Sáu 08/01 → thứ Hai 11/01/2027: `number_of_days = 2.0`; thứ Hai → thứ Sáu: `5.0`; số đơn trước và sau đều là 12 (`poc_draft_days_result.json`).
- **Quyết định.** `leave_calculator` dùng bản ghi ảo, không tự viết công thức trừ cuối tuần, ngày lễ.

### POC-17: chạy mã công cụ trong SDS

- **Cách thử.** `poc_tool_balance.py` chép nguyên hàm `get_leave_balance` ở SDS 1.1 mục 5.4.1, chạy bằng `env` của một nhân viên được cấp 5 ngày và có một đơn 2 ngày đang chờ duyệt.
- **Bằng chứng.** Trả `allocated 5.0, pending 2.0, remaining 3.0`; lọc theo tên "compensatory" ra cùng kết quả; tên không tồn tại trả danh sách rỗng (`poc_tool_balance_result.json`).
- **Chạy lại độc lập (14/12/2026, Đô).** Máy thứ hai: Odoo `19.0-20261203` (ảnh `odoo:19.0`), PostgreSQL 16, cơ sở dữ liệu mới có dữ liệu demo và `hr_holidays`. Chạy `odoo shell -d <db> --no-http < docs/research/evidence/poc_tool_balance.py`: kết quả trùng từng số với `poc_tool_balance_result.json` (5,0 / 2,0 / 3,0; lọc "compensatory" cùng kết quả; tên sai rỗng). Sau khi chạy, `res.users` có `login = 'poc_e'` đếm ra 0, xác nhận script đã rollback.
- **Quyết định.** Giữ nguyên mã mẫu làm điểm bắt đầu cho HTA-19.

### POC-14: gọi công cụ bằng tiếng Việt — Chưa thử (chờ khóa API)

- **Câu hỏi.** Mô hình có chọn đúng công cụ, điền đúng ngày khi người dùng nói "thứ hai tuần sau nghỉ 2 hôm", và hỏi lại khi thiếu thông tin không?
- **Giả thuyết.** Đạt ít nhất 17/20 ca, p95 dưới 6 giây.
- **Cách thử.** Script `tools/poc/poc14_tool_calling.py`: 3 công cụ, 20 câu hỏi có đáp án, chạy cho cả `gpt-6.2-sol` và `claude-sonnet-5-5`. Script đã được kiểm tra với máy chủ giả lập: gửi đúng định dạng yêu cầu của từng SDK và đọc đúng phản hồi; chưa gọi API thật.
- **Tình trạng (14/12/2026).** Chưa chạy: nhóm chưa mua khóa API. Nhà cung cấp đang chờ mentor tư vấn (OpenAI theo DEC-02 hoặc phương án khác). Script hiện hỗ trợ `--provider openai` (Responses API) và `claude`; nếu đổi nhà cung cấp thì thêm provider vào script, chạy lại đủ 20 ca và cập nhật DEC-02. Môi trường chạy đã sẵn sàng: `openai==3.66.0` đúng bản ghim trong Dockerfile.
- **Ai, khi nào.** Vùng 03, ngay khi nhóm có khóa API, trước buổi 5.
- **Quyết định sẽ đưa ra.** Chốt DEC-02. Nếu dưới 17/20: thêm bước Python chuẩn hóa ngày trước khi gọi mô hình, và đưa các câu sai vào bộ kiểm thử.

### POC-15: đóng gói bằng Docker — Đạt có điều kiện

- **Câu hỏi.** `FROM odoo:19.0` + `pip install chromadb-client python-docx openai` có dựng được ảnh không; Odoo nối được Chroma trong Compose không?
- **Vì sao trước đây chưa thử.** Máy làm POC không có Docker daemon. Đã chạy lại ngày 15/12/2026 trên máy của Tín.
- **Ai, khi nào.** Vùng 05 (Tín), 15/12/2026. Tiêu chí: `docker compose up` trên máy sạch, cài module, gọi được Chroma từ `odoo shell`.
- **Bằng chứng.** Windows 11 Home (10.0.26300), Docker Desktop; `Docker version 29.8.2, build 7fc2dff`; `Docker Compose version v5.5.1`; ảnh `odoo:19.0` (Odoo Server 19.0-20261203).
  - **Lỗi build lần 1** (mất khoảng 9,5 phút, phần lớn là tải ảnh): `ERROR: Cannot uninstall typing_extensions 4.10.0, RECORD file not found. Hint: The package was installed by debian.` Pip không gỡ được gói do Debian cài. **Cách sửa:** thêm `--ignore-installed typing_extensions` vào lệnh `pip3 install` trong Dockerfile. Cờ `--break-system-packages` không gây lỗi. Build lần 2 thành công, khoảng 3 phút.
  - `docker compose up -d`: `db` healthy, `chroma` và `odoo` chạy; `http://localhost:8069` trả HTTP 200. Log Odoo không có `ERROR`/`CRITICAL`, chỉ có cảnh báo `invalid addons directory '/mnt/extra-addons', skipped` vì module chưa có `__manifest__.py` (HTA-03 xử lý).
  - `docker compose run --rm odoo odoo -d hta -i base --stop-after-init`: thành công (14 module, khoảng 15 giây).
  - `docker compose exec odoo odoo -d hta_exec -i base --stop-after-init`: **lỗi** `psycopg2.OperationalError: connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed`, vì `exec` bỏ qua entrypoint nên không có `HOST`/`USER`/`PASSWORD`. Đã sửa `AGENTS.md` mục 5 và README sang `run --rm`.
  - `odoo shell -d hta`: `chromadb.HttpClient(host="chroma", port=8000).heartbeat()` trả `1797331057449640789`. `pip list` trong ảnh: `chromadb-client 1.5.9`, `python-docx 1.2.0`, `openai 3.66.0`, `anthropic 2.19.0`.
- **Chưa kiểm được.** Cài module trên ảnh (module chưa có `__manifest__.py`), chuyển cho HTA-03.
- **Quyết định.** Giữ Dockerfile đã sửa; mọi lệnh Odoo trong tài liệu dùng `docker compose run --rm`.
