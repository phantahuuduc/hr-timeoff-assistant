# Quy trình Development — HR & Time Off Assistant

| | |
|---|---|
| Nhóm | Hi5 |
| Chủ sở hữu | Đức — vùng 01, Điều phối & tiến độ (ticket HTA-55) |
| Người soạn | Đô — vùng 03, Kiến trúc |
| Phiên bản | 1.2 — 31/12/2026 |
| Áp dụng cho | Cả 5 thành viên và công cụ AI mà thành viên dùng |
| Liên quan | `AGENTS.md` mục 8 và 9, `docs/testing/Testing_Strategy.md`, yêu cầu của mentor sau buổi 6 |
| Trạng thái | **Chờ cả 5 thành viên xác nhận** (mục 13) |

**Vì sao có tài liệu này.** Mentor yêu cầu cả nhóm thống nhất một quy trình Development. Mỗi thành viên phải tự kể lại được quy trình từ lúc nhận task đến khi xong task. Nhóm không chỉ đẩy file lên Git rồi mặc định người khác đã biết. Tài liệu này là bản thống nhất đó. Quy trình trong đây giống hệt 9 bước ở `AGENTS.md` mục 9.2, nên người và AI làm theo cùng một quy trình.

## 1. Tóm tắt trong 30 giây

Khi mentor hỏi "Em làm một task từ đầu đến cuối thế nào?", mỗi thành viên trả lời được ý này bằng lời của mình:

> Em nhận ticket trên Jira, kéo sang In Progress, đọc Acceptance Criteria và lần ngược về yêu cầu trong SRS, thiết kế trong SDS. Em tạo nhánh riêng từ `main` theo mã ticket, viết test theo ca kiểm thử đã có trong Testing Strategy, rồi mới viết mã. Em chạy test và `ruff` ở máy mình cho xanh, lưu log test, commit có mã ticket và mở Pull Request mô tả đủ: làm gì, vì sao, kiểm tra thế nào. Người khác review, CI phải xanh, Đức merge. Merge xong em kéo Jira sang Done và báo cho người đang chờ task của em.

**Ba nguyên tắc không đổi:**

1. **Không có ticket thì không làm.** Mọi dòng mã đều thuộc về một mã `HTA-xx`.
2. **Không ai merge PR của chính mình.** Luôn có người thứ hai đọc.
3. **Chưa có bằng chứng test thì chưa xong.** Log test nằm trong PR và trong `docs/testing/evidence/`.

## 2. Sơ đồ tổng quan

![Chín bước từ lúc nhận ticket đến lúc đóng ticket](images/quy_trinh_development.png)

Bước 1 và bước 9 diễn ra trên Jira, bước 2 đến 6 ở máy cá nhân, bước 7 và 8 trên GitHub. Có hai vòng quay lại. Test đỏ ở bước 6 thì quay lại bước 5. Reviewer yêu cầu sửa ở bước 8 thì sửa tiếp trên cùng nhánh, không mở PR mới.

## 3. Chín bước chi tiết

| Bước | Làm gì | Ở đâu, lệnh gì | Kết quả phải có |
|---|---|---|---|
| **1. Nhận task** | Kéo ticket sang **In Progress**. Xem mục *Phụ thuộc* của ticket: task phải chờ đã xong chưa | Jira, dự án HTA | Ticket ở In Progress, đúng người được giao |
| **2. Hiểu yêu cầu** | Đọc Acceptance Criteria. Lần theo chuỗi truy vết: ticket → `REQ-…` trong SRS → mục SDS → ca `T-…` trong Testing Strategy. Chỗ nào mơ hồ hoặc tài liệu mâu thuẫn thì hỏi trước khi code | `docs/requirements/`, `docs/design/`, `docs/testing/` | Biết rõ làm gì, kiểm thử bằng ca nào |
| **3. Tạo nhánh** | Cập nhật `main` rồi tạo nhánh mới | `git checkout main && git pull`, `git checkout -b feature/HTA-xx-mo-ta-ngan` | Nhánh riêng cho đúng một ticket |
| **4. Viết test trước** | Viết test theo ca `T-…` đã có. Test dùng `FakeLlmClient`, không gọi API thật | `hr_timeoff_assistant/tests/` (cần Odoo) hoặc `services/tests/` (Python thuần) | Test mô tả đúng Acceptance Criteria |
| **5. Viết mã** | Giữ ranh giới tầng (`AGENTS.md` mục 3). Chỉ sửa trong phạm vi ticket | Thư mục `models/`, `services/`, `controllers/`… | Mã chạy được, đúng quy ước Odoo 19 |
| **6. Tự kiểm tra** | Chạy phần test liên quan trong lúc làm, chạy toàn bộ trước khi mở PR, chạy `ruff`. Đỏ thì quay lại bước 5 | Lệnh ở mục 5 tài liệu này | Mọi test xanh, `ruff` sạch, log test đã lưu |
| **7. Mở Pull Request** | `git add` đúng từng tệp, kiểm tra không có `sk-`, commit có mã ticket, push, mở PR theo mẫu ở mục 4.3 | GitHub | PR có đủ 5 phần, kèm log test |
| **8. Review và merge** | Người khác đọc PR, CI chạy lint và test. Reviewer yêu cầu sửa thì sửa trên cùng nhánh. Đức merge | GitHub | CI xanh, có người duyệt, đã merge |
| **9. Đóng task** | Kéo ticket sang **Done**. Báo cho người đang chờ task của mình (ghi trong Jira hoặc nhóm chat) | Jira, nhóm chat | Ticket Done, người làm task sau biết để bắt đầu |

## 4. Quy ước dùng chung

### 4.1. Tên nhánh

| Loại việc | Mẫu | Ví dụ |
|---|---|---|
| Tính năng mới | `feature/HTA-xx-mo-ta-ngan` | `feature/HTA-12-phan-loai-y-dinh` |
| Sửa lỗi | `fix/HTA-xx-mo-ta-ngan` | `fix/HTA-19-sai-so-du` |
| Chỉ sửa tài liệu | `docs/mo-ta-ngan` | `docs/viet-lai-agents-md` |

### 4.2. Thông điệp commit

Mentor góp ý ngày 22/12/2026: khi merge hay đẩy lên, commit nào cũng phải nói rõ nó làm gì. Người đọc lịch sử Git không phải mở từng tệp mới biết một commit đổi gì.

| Loại commit | Dòng đầu | Thân commit |
|---|---|---|
| Commit thường | `HTA-xx: <động từ> <cái gì>`. Chỉ sửa tài liệu: `docs: …` | Đổi hơn một chỗ thì gạch đầu dòng: đổi gì, vì sao |
| Gộp `main` vào nhánh | `HTA-xx: gộp main vào nhánh <tên việc>` | **Bắt buộc**: xung đột ở tệp nào, giữ phần nào, đã chạy lại test gì |
| Merge PR vào `main` | Đức chọn *Squash and merge*, sửa tiêu đề thành `HTA-xx: <việc PR làm> (#số PR)` | 2–5 dòng tóm tắt thay đổi, người soạn, người review |

Ví dụ đúng và sai:

| Sai | Đúng |
|---|---|
| `update` | `HTA-19: gọi get_allocation_data cho get_leave_balance` |
| `HTA-19: fix` | `HTA-19: sửa số dư âm khi phân bổ đã hết hạn` |
| `Merge branch 'main' into feature/HTA-18` | `HTA-18: gộp main vào nhánh sổ công cụ`, thân ghi "AGENTS.md 9.4: giữ dòng hta_tools, lấy số ca mới từ main" |
| `Merge PR #31` (thân là danh sách commit con) | `HTA-52: ghi nhật ký cả export_data, copy_data, name_search (#31)`, thân 3 dòng tóm tắt |

Quy tắc chung:

- Commit nhỏ, mỗi commit một ý. Không gộp việc của hai ticket.
- Dòng đầu không quá 100 ký tự; chi tiết để xuống thân commit, cách dòng đầu một dòng trống.
- Chỉ `git add` đúng tệp mình sửa. **Không dùng `git add .`** để tránh lọt `.env` hay tệp tạm.
- Hook `tools/git-hooks/commit-msg` chặn thông điệp sai mẫu ngay lúc commit. Bật một lần bằng `python tools/run_tests.py --setup`, hoặc `git config core.hooksPath tools/git-hooks`. Bị chặn thì sửa bằng `git commit --amend`.

### 4.3. Mẫu mô tả Pull Request

Mọi PR có đủ năm phần sau. Reviewer đọc theo đúng thứ tự này.

| Phần | Nội dung |
|---|---|
| **1. Mục đích** | Ticket nào, giải quyết yêu cầu nào. Ghi chuỗi `HTA-xx → REQ-… → mục SDS` |
| **2. Thay đổi** | Bảng: tệp nào, đổi gì. Ghi rõ chỗ ảnh hưởng tới việc của người khác |
| **3. Cách kiểm tra** | Lệnh đã chạy và kết quả: số ca test đạt, `ruff` sạch |
| **4. Bằng chứng** | Đường dẫn log test `docs/testing/evidence/HTA-xx_ket_qua_test.txt` |
| **5. Tài liệu và lưu ý** | Tài liệu đã cập nhật; điều chưa chắc chắn; PR nào phải merge trước |

### 4.4. Trạng thái Jira

| Trạng thái | Khi nào chuyển | Ai chuyển |
|---|---|---|
| To Do | Ticket đã có Acceptance Criteria, chưa ai làm | Đức tạo |
| In Progress | Bắt đầu bước 1 | Người làm |
| Done | PR đã được merge vào `main` | Người làm |

PR mở mà chưa merge thì ticket vẫn ở In Progress. Không chuyển Done khi mới đẩy code.

### 4.5. Nơi lưu bằng chứng

- Log chạy test: `docs/testing/evidence/HTA-xx_ket_qua_test.txt`. Mỗi ticket một tệp.
- Kết quả đánh giá AI (bộ câu hỏi vàng, phân loại ý định): `docs/testing/evidence/`, dạng JSON, có tên mô hình và ngày chạy.
- Ảnh chụp kịch bản đầu cuối: theo `docs/testing/Testing_Strategy.md` mục 6.

## 5. Lệnh kiểm tra ở bước 6

Mentor góp ý ngày 22/12/2026: unit test phải chạy được trên máy của **mọi thành viên**, không chỉ trên CI. Vì vậy repo có sẵn script `tools/run_tests.py` chạy đủ ba phần như CI và báo số ca đạt. Script chỉ dùng thư viện chuẩn của Python nên chạy được trên Windows, macOS và Linux.

| Máy | Lần đầu (tạo `.venv`, cài `ruff`, bật hook commit) | Các lần sau |
|---|---|---|
| Windows | Mở PowerShell ở thư mục repo: `tools\run_tests.cmd --setup` | Bấm đúp `tools\run_tests.cmd` |
| macOS, Linux | `sh tools/run_tests.sh --setup` | `sh tools/run_tests.sh` |

Cần có: Python 3.10 trở lên (nhóm dùng 3.12), Git, và Docker Desktop đang chạy cho phần test Odoo. Chưa mở Docker thì thêm `--fast` để chạy hai phần đầu. Chỉ chạy một nhóm test Odoo: `--tags hta_audit`. Kết quả ghi ở `run_tests.log`; khi mở PR, chép phần cần vào `docs/testing/evidence/HTA-xx_ket_qua_test.txt`.

Script tự tạo `.env` nếu chưa có (mật khẩu ngẫu nhiên, khóa API để trống vì test dùng `FakeLlmClient`), dùng cơ sở dữ liệu riêng `hta_test` và xóa nó sau khi chạy, và báo lỗi nếu Odoo chạy 0 ca.

Lệnh gốc, khi muốn chạy tay từng phần:

| Muốn kiểm tra | Lệnh | Cần Docker |
|---|---|---|
| Lỗi mã | `ruff check hr_timeoff_assistant` | Không |
| Test Python thuần (ngày, ý định, gọi mô hình) | `cd hr_timeoff_assistant && python -m unittest discover -s services/tests -t .` | Không |
| Luật ngày lễ và phép năm | `cd hr_timeoff_assistant/services/domain && python -m unittest discover -s leave_rules/tests -t .` | Không |
| Toàn bộ test Odoo | `docker compose run --rm odoo odoo -d hta_test -i hr_timeoff_assistant --test-enable --test-tags /hr_timeoff_assistant --stop-after-init` | Có |
| Một nhóm test Odoo | như trên, đổi `--test-tags` thành nhãn: `hta_models`, `hta_security`, `hta_leave`, `hta_chat`… | Có |

- Dùng `docker compose run --rm`, **không** dùng `exec`. `exec` bỏ qua entrypoint nên mất kết nối PostgreSQL.
- Bảng nhãn đầy đủ ở `AGENTS.md` mục 9.4.
- CI trên GitHub chạy lại toàn bộ cho mọi PR. Lúc viết mã chỉ cần chạy phần liên quan để đỡ chờ.

## 6. Ai làm gì trong quy trình

| Việc | Người làm ticket | Đức (01, kiêm 04) | Khiêm (02) | Đô (03) | Tín (05) |
|---|---|---|---|---|---|
| Tạo ticket, Acceptance Criteria |  | **Chịu trách nhiệm**; góp ý cách kiểm thử | Góp ý nghiệp vụ | Góp ý kỹ thuật |  |
| Làm bước 1–7 | **Thực hiện** |  |  |  |  |
| Review nghiệp vụ, câu chữ |  |  | **Review** khi PR đổi SRS hay luật nghiệp vụ |  |  |
| Review kiến trúc |  |  |  | **Review** khi PR chạm `models/`, `services/`, `controllers/`, SDS |  |
| Review test |  | **Review** khi PR thêm hay sửa test |  |  |  |
| CI, Docker, cài đặt |  |  |  |  | **Hỗ trợ** khi CI đỏ do môi trường |
| Merge, đóng ticket |  | **Merge** |  |  |  |

Một PR cần ít nhất một người review ngoài người làm. PR chạm vùng nào thì gắn chủ vùng đó làm reviewer.

## 7. Definition of Ready và Definition of Done

### 7.1. Ticket sẵn sàng để làm (Definition of Ready)

- Có Acceptance Criteria đo được (con số, mã lỗi, hành vi cụ thể).
- Có mã yêu cầu `REQ-…` và, nếu có, ca kiểm thử `T-…`.
- Task phải chờ đã xong, hoặc đã thống nhất cách làm song song.
- Đúng người được giao trên Jira.

### 7.2. Ticket được coi là xong (Definition of Done)

- Đạt hết Acceptance Criteria.
- Có test cho hành vi mới; toàn bộ test xanh ở máy và trên CI.
- `ruff check` sạch; cài hoặc cập nhật module không lỗi.
- Không có khóa API, mật khẩu, `.env` trong diff.
- Tài liệu bị ảnh hưởng đã cập nhật cả `.md` lẫn `.docx`.
- Log test đã lưu vào `docs/testing/evidence/`.
- PR đã được người khác review và Đức merge; Jira đã sang Done.

## 8. Khi gặp sự cố

| Tình huống | Cách xử lý |
|---|---|
| Acceptance Criteria mơ hồ, hoặc SRS và SDS nói khác nhau | Dừng lại, hỏi trong nhóm và gắn chủ tài liệu. Không tự chọn một bên rồi code tiếp. Ví dụ: phần quyền HTA-5 từng lệch SRS, nhóm sửa tài liệu cho khớp ở PR #14 |
| Task mình cần chưa merge | Tạo nhánh nối tiếp từ nhánh của task đó. Ghi trong PR "merge PR #… trước". Ví dụ: HTA-10 nối tiếp HTA-12 |
| PR bị xung đột với `main` | Gộp `main` mới nhất vào nhánh của mình, giữ phần của cả hai bên, chạy lại test rồi push. Ví dụ: PR #19 gộp với mục 9 Đức viết ở PR #17 |
| Test đỏ trên CI nhưng xanh ở máy | Đọc log CI, so phiên bản (ảnh `odoo:19.0`, `ruff` 0.16.9). Lỗi môi trường thì báo Tín |
| Máy mình không chạy được test | Chạy `tools/run_tests.py` và đọc dòng `CHƯA ĐẠT` cuối cùng: thiếu Python, Docker chưa chạy, thiếu `ruff` (chạy `--setup`). Gửi `run_tests.log` cho Tín nếu vẫn lỗi |
| Pip báo "conflicting dependencies" | Thường do mạng rớt giữa chừng, không phải xung đột thật. Chạy lại `--setup` khi mạng ổn |
| Hook chặn commit | Đọc lý do hook in ra, sửa thông điệp bằng `git commit --amend` theo mục 4.2 |
| Docker Desktop báo lỗi khi bật | **Không bấm "Reset to factory defaults"**, vì Reset xóa sạch dữ liệu Docker. Tắt Docker, xóa tệp socket cũ trong `%LOCALAPPDATA%\Docker\run`, bật lại |
| Reviewer yêu cầu sửa | Sửa trên cùng nhánh, push thêm commit. Không mở PR mới |
| Lỡ commit khóa API | Báo ngay cho Đức; đổi khóa ở nhà cung cấp. Xóa khỏi lịch sử Git không đủ, vì khóa đã lộ |

## 9. Dùng AI trong quy trình

- Mỗi thành viên cho công cụ AI của mình đọc `AGENTS.md` trước khi làm. Claude Code tự đọc qua `CLAUDE.md`; Codex, Cursor, Copilot đọc thẳng `AGENTS.md`.
- AI theo đúng 9 bước trên. Trước khi sửa, AI phải nêu kế hoạch: sửa tệp nào, test ca nào.
- **Người làm ticket chịu trách nhiệm cuối cùng.** Phải đọc và hiểu mã AI viết trước khi commit, để tự giải thích được khi mentor hỏi.
- Không dán khóa API, mật khẩu hay dữ liệu cá nhân thật vào khung chat với AI.
- AI lặp lại một lỗi thì báo Đô để thêm quy tắc vào `AGENTS.md`.

## 10. Ví dụ thật: HTA-12 và HTA-10

| Bước | HTA-12 Phân loại ý định | HTA-10 Controller chat |
|---|---|---|
| 1 | Kéo In Progress, không phải chờ task nào (HTA-9 đã xong) | Kéo In Progress, chờ HTA-4, HTA-5 (đã xong) |
| 2 | AC: JSON `{intent, confidence}`, 30 câu ≥ 90%, dưới 2 giây. Lần về REQ-INT-01, 02, 03 → SDS 5.2 → T-INT-01, 02 | AC: `type='jsonrpc'`, `auth='user'`, JSON `{status, data/error}`, test HttpCase. Lần về REQ-CHAT-02, 03 → SDS 7.1–7.4 → T-CHAT-01, 02 |
| 3 | `feature/HTA-12-phan-loai-y-dinh` | `feature/HTA-10-controller-chat`, nối tiếp HTA-12 vì cần bộ phân loại |
| 4 | 21 test Python thuần: ba nhãn, JSON hỏng, chế độ hỗn hợp, bộ 30 câu | Test HttpCase: gửi tin, phiên của người khác, tin rỗng, quá 2.000 ký tự, lỗi nhà cung cấp, lịch sử 50 tin |
| 5 | `services/intent_router.py` không import odoo | `controllers/chat_controller.py`, `services/orchestrator.py` |
| 6 | 80 test Python thuần xanh, `ruff` sạch | Test Odoo nhãn `hta_chat` và toàn bộ module |
| 7–9 | PR riêng, log ở `evidence/HTA-12_ket_qua_test.txt` | PR riêng, ghi "merge HTA-12 trước" |

Phát hiện trong lúc làm, được báo cho người liên quan:

- **Báo Hiếu:** bộ 30 câu của Hiếu dùng 8 nhãn, khác 3 nhãn trong SRS.
- **Báo Tín:** khóa cấu hình nhà cung cấp AI cho HTA-7.
- **Báo Đức:** các trường widget sẽ nhận từ API.

## 11. Câu hỏi mentor có thể hỏi

**Em nhận task ở đâu, biết làm gì bằng cách nào?** Em nhận trên Jira. Ticket có Acceptance Criteria và mã `REQ`. Em tra mã đó trong SRS để biết yêu cầu đầy đủ và trong SDS để biết thiết kế đã chốt.

**Vì sao viết test trước khi viết mã?** Ca kiểm thử `T-…` đã có trong Testing Strategy, nên viết test trước giúp em biết chính xác khi nào xong. Test cũng giữ cho người sau sửa mã không làm hỏng phần của em.

**Làm sao em biết mã của mình đúng?** Có ba lớp kiểm tra:

- test ở máy mình;
- CI chạy lại trên GitHub cho mọi PR;
- người khác review trước khi merge.

**Ai merge PR, sao em không tự merge?** Đức merge. Người viết mã thường không thấy lỗi của chính mình, nên cần người thứ hai đọc.

**Task của em phụ thuộc task người khác chưa xong thì sao?** Em tạo nhánh nối tiếp nhánh của task đó và ghi rõ thứ tự merge trong PR. Hoặc em làm phần không phụ thuộc trước, dùng bản giả như `FakeLlmClient`.

**Khi nào em kéo ticket sang Done?** Khi PR đã merge vào `main`, không phải khi vừa đẩy code.

**Em dùng AI thế nào mà vẫn hiểu mã?** AI đọc `AGENTS.md` và làm theo 9 bước. Em đọc lại từng tệp trước khi commit và tự chạy test. Em chịu trách nhiệm với mã đó.

**Làm sao các thành viên biết thay đổi của em ảnh hưởng tới họ?** PR của em ghi rõ phần ảnh hưởng. Em gắn họ làm reviewer, và để lại lời nhắn trên ticket Jira của họ.

## 12. Checklist in ra

**Trước khi code**

- [ ] Ticket ở In Progress, đúng người được giao
- [ ] Đã đọc AC, REQ, mục SDS, ca T-…
- [ ] Nhánh mới tạo từ `main` mới nhất
- [ ] Đã bật hook commit (`python tools/run_tests.py --setup`, làm một lần)

**Trước khi mở PR**

- [ ] Có test cho hành vi mới; `tools/run_tests.py` báo **ĐẠT** trên máy mình
- [ ] `ruff check` sạch
- [ ] `git add` đúng từng tệp, không có `sk-`, không có `.env`
- [ ] Log test đã lưu vào `docs/testing/evidence/`
- [ ] Tài liệu bị ảnh hưởng đã cập nhật `.md` và `.docx`

**Sau khi merge**

- [ ] Jira sang Done
- [ ] Đã báo người đang chờ task của mình

## 13. Xác nhận của nhóm

Theo HTA-55, quy trình chỉ có hiệu lực khi cả bốn thành viên đọc và đồng ý. Mỗi người duyệt PR hoặc trả lời trong nhóm chat, sau đó Đức điền ngày vào bảng.

| Thành viên | Vùng | Đã đọc và đồng ý |
|---|---|---|
| Đức | 01 — Điều phối & tiến độ, kiêm 04 — Chất lượng & kiểm thử | |
| Khiêm | 02 — Nghiệp vụ & sản phẩm | |
| Đô | 03 — Kiến trúc | 21/12/2026 |
| Tín | 05 — Module & triển khai | |

**Lịch sử thay đổi**

| Phiên bản | Ngày | Người | Nội dung |
|---|---|---|---|
| 1.0 | 21/12/2026 | Đô | Bản đầu, dựa trên 9 bước ở `AGENTS.md` 9.2 (Đức viết) |
| 1.1 | 22/12/2026 | Đức | HTA-60, góp ý mentor 22/12: quy ước thông điệp commit cho commit thường, commit gộp `main`, commit merge PR, kèm ví dụ đúng sai và hook kiểm tra (4.2); script `tools/run_tests.py` để ai cũng chạy được test trên máy mình (5); thêm ba tình huống vào mục 8 và checklist |
| 1.2 | 31/12/2026 | Đức | Hiếu nghỉ, Đức kiêm vùng 04: bảng ai làm gì và bảng xác nhận còn bốn người |
