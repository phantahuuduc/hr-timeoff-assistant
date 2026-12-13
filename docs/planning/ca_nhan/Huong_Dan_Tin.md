# Hướng dẫn cho Tín — vùng 04, Quality & Verification

| | |
|---|---|
| Nhóm | Hi5 — HR & Time Off Assistant |
| Hạn | **13/12/2026** |
| Việc bắt buộc | 1. Nhận và rà bản dự thảo 10 ca kiểm thử mới trong Testing Strategy · 2. Tự chạy kiểm tra phía Python (T-FUNC-08) · 3. Đưa lên GitHub |
| Báo cho Đức khi xong | Số yêu cầu Must còn thiếu test trước và sau khi sửa, link Pull Request |

Testing Strategy là tài liệu của bạn, nên mentor sẽ hỏi bạn câu "làm sao biết hệ thống đúng". Hôm nay cần chứng minh được rằng mỗi yêu cầu bắt buộc đều có cách kiểm.

---

## Việc 1 — Đối chiếu Testing Strategy với SRS

**Tình hình hiện tại.** SRS có 58 yêu cầu `REQ-*`: 34 Must, 17 Should, 7 Could (khớp `MVP_Scope.md`). Trước khi rà, bảng mục 4 của Testing Strategy chỉ nhắc đến 24 yêu cầu; còn 10 yêu cầu Must chưa có ca kiểm thử. **Bản dự thảo 10 ca còn thiếu đã được thêm vào `Testing_Strategy.md`** (chưa commit), viết theo đúng tiêu chí chấp nhận trong SRS:

| Yêu cầu Must trước đây thiếu | Ca mới | Kiểm gì |
|---|---|---|
| REQ-SEC-02 | T-SEC-08 | ACL từng model theo nhóm quyền |
| REQ-CHAT-01 | T-CHAT-03 | Biểu tượng systray ở mọi màn hình, panel giữ trạng thái |
| REQ-INT-03 | T-INT-02 | Từ chối lịch sự câu ngoài phạm vi |
| REQ-DOC-02 | T-DOC-03 | Chuỗi trạng thái tài liệu, chỉ `indexed` được truy hồi |
| REQ-RAG-01 | T-RAG-03 | Tách đoạn 400 token, chồng lấn 60, metadata đủ khóa |
| REQ-RAG-02 | T-RAG-04 | Embedding theo lô 20, thử lại 2 lần, collection theo database |
| REQ-FUNC-01 | T-FUNC-09 | Sổ đăng ký công cụ bằng decorator |
| REQ-LEAVE-01 | T-LEAVE-01 | Trường `assistant_origin` và `assistant_conversation_id` |
| REQ-LEAVE-03 | T-LEAVE-02 | Tính số ngày bằng `hr.leave.new()`, ba trường hợp |
| REQ-OPS-01 | T-OPS-02 | Bộ test chạy xanh, không cần internet |

Mục 1 của Testing Strategy cũng có thêm hai dòng: quy ước `T-` ứng với `TC-…x` trong ma trận truy vết, và ghi rõ Should/Could chưa có ca ở bản này.

**Việc của bạn là nhận bản dự thảo này, không phải chép lại.** Mentor sẽ hỏi từng ca, nên:

1. Mở `docs/testing/Testing_Strategy.md` mục 4, đọc 10 dòng mới. Với từng dòng, mở yêu cầu tương ứng trong SRS (cột "Tiêu chí chấp nhận chính") và tự hỏi: ca này có chứng minh đúng điều SRS đòi không, bạn có thực sự kiểm được bằng cách ghi ở cột "Cách chứng minh" không?
2. Sửa dòng nào bạn thấy chưa đúng ý. Dòng nào không kiểm được thì nói rõ với nhóm, đừng để lại.
3. Chạy lại phép đếm ở dưới; không in dòng nào là đủ.

```bash
python3 - <<'PY'
import re
srs = open('docs/requirements/SRS_HR_TimeOff_Assistant.md', encoding='utf-8').read()
ts = open('docs/testing/Testing_Strategy.md', encoding='utf-8').read()
da_co = set(re.findall(r'REQ-[A-Z]+-\d+', ts))
for dong in srs.splitlines():
    m = re.match(r'\|\s*(REQ-[A-Z]+-\d+)\s*\|', dong)
    if m:
        o = [c.strip() for c in dong.strip('|').split('|')]
        if len(o) >= 5 and o[3] == 'M' and m.group(1) not in da_co:
            print('Must chưa có test:', m.group(1))
PY
```

**Hai chỗ cần để ý khi sửa**

- Ma trận truy vết ở Chương 10 của SRS dùng mã `TC-CORE-01x`, còn Testing Strategy dùng `T-CORE-01`. Bản dự thảo đã thêm câu giải thích ở mục 1 (hậu tố `x` là số thứ tự do người kiểm thử đánh). Bạn là người kiểm thử, nên đọc câu đó và đổi cách nói nếu muốn.
- Kiểm chéo tài khoản (nhân viên này không đọc được dữ liệu của nhân viên kia) nằm ở T-SEC-02 và T-SEC-03. T-SEC-07 là ca chống tạo đơn trùng. Ticket HTA-30 "Kiểm thử chéo tài khoản" thực hiện các ca đầu.

---

## Việc 2 — Tự chạy kiểm tra phía Python của T-FUNC-08

T-FUNC-08 yêu cầu hai phía bằng nhau: gói `leave_rules` (Python) và Odoo. Phía Odoo chưa chạy được vì chưa có module. Phía Python chạy được ngay, không cần Odoo hay internet.

**a. Bộ test của gói**

```bash
cd hr_timeoff_assistant/services
python -m unittest discover -s leave_rules/tests -t .
```

Kết quả mong đợi: `Ran 26 tests ... OK`.

**b. Ví dụ trong T-FUNC-08 (đơn nghỉ 30/8–06/9/2027)**

Vẫn trong thư mục `hr_timeoff_assistant/services`:

```bash
python3 - <<'PY'
from datetime import date
from leave_rules.leave_policy import evaluate_leave_request, EmployeeLeaveContext
r = evaluate_leave_request(date(2027, 8, 30), date(2027, 9, 6),
        EmployeeLeaveContext(hire_date=date(2024, 1, 2)), as_of=date(2027, 8, 1))
print(r.calendar_days, r.deducted_days, r.non_deducted_days)
for d in r.days:
    print(d.day, d.label, d.deducted)
PY
```

Kết quả đã chạy thử: 8 ngày lịch, **4 ngày bị trừ phép**, 4 ngày không trừ (2/9 và 3/9 là Quốc khánh, 4/9 và 5/9 là cuối tuần). Con số 4 này khớp với cột "Kết quả mong đợi" của T-FUNC-08. Tham số `hire_date` và `as_of` ở đây là giá trị do hướng dẫn này đặt cho ví dụ, không ảnh hưởng số ngày bị trừ; chúng chỉ ảnh hưởng số dư.

Nếu bạn thấy kết quả khác (ví dụ khác số ngày bị trừ), ghi lại lệnh và kết quả rồi báo Đô, vì `leave_rules` là phần của Đô.

---

## Việc 3 — Đưa lên GitHub

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
git config user.name "Tên của bạn"
git config user.email "email đã đăng ký GitHub"
git checkout -b review/tin
# sửa docs/testing/Testing_Strategy.md (và SRS nếu đổi tên mã test)
git status
git add docs/testing/Testing_Strategy.md
git commit -m "Testing Strategy: rà và nhận 10 ca kiểm thử cho các yêu cầu Must còn thiếu"
git push -u origin review/tin
```

Sau đó vào GitHub bấm **Compare & pull request**, nhánh đích `main`, nhắn Đức duyệt. Nếu `git push` báo không có quyền, báo Đức thêm bạn vào danh sách cộng tác viên. Nếu bạn sửa cả SRS, thêm `docs/requirements/SRS_HR_TimeOff_Assistant.md` vào lệnh `git add`, và nhắc Khiêm vì đó là tài liệu của vùng 02.

File `.docx` trong repo được dựng từ file `.md`, nên chỉ sửa file `.md`; bản `.docx` sẽ được dựng lại sau khi Pull Request được duyệt.

---

## Việc kế tiếp (chưa cần hôm nay)

HTA-08 (bộ test nền và CI, buổi 6) là việc đầu tiên của bạn khi bước vào giai đoạn code. Lệnh chạy test của Odoo đã có ở mục 2 của Testing Strategy; đọc trước các cờ `--test-enable` và `--test-tags` và thử với Docker khi Hiếu dựng xong.
