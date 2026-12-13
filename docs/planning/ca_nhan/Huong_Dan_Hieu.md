# Hướng dẫn cho Hiếu — vùng 05, Odoo Module, Deployment & Release

| | |
|---|---|
| Nhóm | Hi5 — HR & Time Off Assistant |
| Hạn | **13/12/2026** |
| Việc bắt buộc | 1. Dựng Docker và chạy thử (POC-15) · 2. Đọc và kiểm lại `AGENTS.md` cùng các file Docker · 3. Đưa lên GitHub |
| Báo cho Đức khi xong | Kết quả POC-15 (dựng được hay không, lỗi nếu có), link Pull Request |

Mentor sẽ hỏi "cài trên máy sạch có chạy không". Đến giờ chưa ai dựng thử bằng Docker, nên toàn bộ phần này là lần chạy đầu tiên. Cứ ghi lại đúng những gì xảy ra, kể cả lỗi; một lần dựng có lỗi và đã sửa còn giá trị hơn một lần không ai chạy.

---

## Việc 1 — Dựng Docker (POC-15)

Tiêu chí ghi trong Feasibility_POC.md: dựng được ảnh từ `odoo:19.0`, chạy cùng Chroma bằng Compose, và gọi được Chroma từ `odoo shell`. Phần "cài module" chưa kiểm được hôm nay vì module mới là các file Python thuần, chưa có `__manifest__.py`; việc đó thuộc ticket HTA-03 ở buổi 5.

**Chuẩn bị:** Docker Desktop (Windows, macOS) hoặc Docker Engine kèm Compose v2 (Linux). Kiểm tra bằng:

```bash
docker --version
docker compose version
```

Ghi lại hai dòng này để đưa vào báo cáo.

**Bước 1. Lấy mã nguồn và tạo file `.env`**

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
cp .env.example .env          # Windows PowerShell: copy .env.example .env
```

Mở `.env`, đổi `DB_PASSWORD` thành một mật khẩu tự đặt (không dùng mật khẩu thật của bạn ở nơi khác). Hai dòng `OPENAI_API_KEY` và `ANTHROPIC_API_KEY` để trống được, vì POC-15 không gọi AI. File `.env` đã nằm trong `.gitignore`, nhưng vẫn kiểm tra `git status` trước khi commit để chắc nó không xuất hiện.

**Bước 2. Dựng ảnh và chạy**

```bash
docker compose build
docker compose up -d
docker compose ps
```

Lần đầu lâu vì phải tải `odoo:19.0`, `postgres:16`, `chromadb/chroma:1.5.9` và cài bốn gói Python (`chromadb-client==1.5.9`, `python-docx==1.2.0`, `openai==3.66.0`, `anthropic==2.19.0`; cả bốn bản này đều có trên PyPI). Kết quả mong đợi: ba dịch vụ `db`, `chroma`, `odoo` ở trạng thái chạy, `db` ở trạng thái healthy.

Nếu bước `build` báo lỗi ở dòng `pip3 install --break-system-packages`, chép nguyên văn lỗi. Dockerfile này được viết khi chưa dựng thử, nên cách sửa phải dựa trên lỗi thật (ví dụ ảnh dùng phiên bản pip không nhận cờ đó thì bỏ cờ, hoặc cần cách cài khác). Sửa Dockerfile rồi build lại, ghi cả lỗi lẫn cách sửa.

**Bước 3. Xem Odoo đã lên chưa**

```bash
docker compose logs --tail 50 odoo
```

Không có dòng `ERROR` hoặc `CRITICAL`. Mở trình duyệt vào `http://localhost:8069`; vì chưa có cơ sở dữ liệu nên Odoo sẽ hiện màn hình tạo cơ sở dữ liệu. Thấy màn hình đó là Odoo đã chạy.

**Bước 4. Tạo cơ sở dữ liệu thử**

```bash
docker compose run --rm odoo odoo -d hta -i base --stop-after-init
```

Dùng `run --rm` thay vì `exec`: ảnh Odoo chính thức nhận thông tin kết nối PostgreSQL (`HOST`, `USER`, `PASSWORD` trong `docker-compose.yml`) qua một script khởi động, mà `docker compose exec` không chạy script đó. Các lệnh trong `AGENTS.md` mục 5 đang viết dạng `exec` và chưa ai chạy thử, nên chưa chắc có lỗi, nhưng nếu `exec` báo không kết nối được cơ sở dữ liệu thì đây là nguyên nhân có khả năng nhất. Khi đó sửa luôn mục 5 của `AGENTS.md` sang dạng đã chạy được. Nếu cả hai dạng đều chạy, giữ nguyên.

**Bước 5. Gọi Chroma từ `odoo shell`** (tiêu chí chính của POC-15)

```bash
docker compose run --rm odoo odoo shell -d hta
```

Trong cửa sổ Python hiện ra, gõ:

```python
import chromadb
c = chromadb.HttpClient(host="chroma", port=8000)
c.heartbeat()
```

Kết quả mong đợi: `heartbeat()` trả về một con số và không báo lỗi. Thoát bằng `exit()`. (Đã kiểm tra `chromadb.HttpClient` và `heartbeat` có trong `chromadb-client` 1.5.9; chưa kiểm tra được kết nối thật.)

**Bước 6. Dọn dẹp (tùy chọn)**

```bash
docker compose down        # giữ dữ liệu
docker compose down -v     # xóa luôn dữ liệu (volume)
```

**Bước 7. Ghi kết quả vào `docs/research/Feasibility_POC.md`, ba chỗ**

1. Bảng "Tổng hợp", dòng POC-15: thay "Chưa thử" bằng kết quả, ví dụ "Đạt: dựng được ảnh, Odoo và Chroma nối được; phần cài module chuyển sang HTA-03". Sửa cột "Ảnh hưởng tới thiết kế" cho khớp.
2. Mục "POC-15": đổi tiêu đề bỏ chữ "Chưa thử"; sửa câu "Vì sao chưa thử"; thêm **Bằng chứng** (hệ điều hành, hai dòng phiên bản Docker, ngày chạy, thời gian build lần đầu, lỗi gặp và cách sửa) và **Quyết định**.
3. Nếu có sửa Dockerfile, dòng 3 của Dockerfile ("Chưa dựng thử bằng Docker") không còn đúng; sửa thành đã dựng thử ngày nào.

Nếu có phần không đạt, ghi "có điều kiện" kèm lý do cụ thể. Đừng ghi đạt cho phần chưa chạy.

---

## Việc 2 — Đọc và kiểm lại tài liệu của mình

| File | Kiểm gì |
|---|---|
| `AGENTS.md` | Mục 5 (lệnh): từng lệnh có chạy được không, đối chiếu với Bước 4–5 ở trên. Mục 2 (phiên bản): khớp với Dockerfile và `docker-compose.yml` |
| `Dockerfile` | Bốn gói và phiên bản có khớp mục 2 của `AGENTS.md` không |
| `docker-compose.yml` | Hai dịch vụ `db` và `chroma` có dùng đúng phiên bản `postgres:16` và `chromadb/chroma:1.5.9` không; thư mục `./hr_timeoff_assistant` có được gắn vào `/mnt/extra-addons/` không |
| `.env.example` | Mọi biến trong `docker-compose.yml` đều có mặt ở đây |

Mục 6 của `AGENTS.md` (bảng "Làm / Không làm" cho Odoo 19) là phần mọi người sẽ dựa vào khi viết code. Đọc kỹ; mỗi dòng có ghi mã POC làm căn cứ, mở mục tương ứng trong Feasibility_POC.md nếu muốn xem bằng chứng.

---

## Việc 3 — Đưa lên GitHub

```bash
git config user.name "Tên của bạn"
git config user.email "email đã đăng ký GitHub"
git checkout -b review/hieu
git status
git add docs/research/Feasibility_POC.md Dockerfile AGENTS.md
git commit -m "POC-15: dựng Docker thử, ghi kết quả và sửa Dockerfile/AGENTS.md theo lỗi thật"
git push -u origin review/hieu
```

Chỉ `git add` những file bạn thật sự sửa (bỏ `Dockerfile` hoặc `AGENTS.md` khỏi lệnh nếu không đổi). Không bao giờ `git add .env`. Sau đó vào GitHub bấm **Compare & pull request**, nhánh đích `main`, nhắn Đức duyệt. Nếu `git push` báo không có quyền, báo Đức thêm bạn vào danh sách cộng tác viên.

---

## Việc kế tiếp (chưa cần hôm nay)

Buổi 5 là HTA-01 (môi trường Docker Compose), HTA-02 (Dockerfile) và HTA-03 (khung module `hr_timeoff_assistant`, gồm `__manifest__.py` với `depends = ['base','hr','hr_holidays','mail','web']` theo REQ-CORE-01). Kết quả POC-15 hôm nay chính là nền cho HTA-01 và HTA-02.
