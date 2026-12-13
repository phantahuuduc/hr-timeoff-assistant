# Hướng dẫn cho Khiêm — vùng 02, Business & Product

| | |
|---|---|
| Nhóm | Hi5 — HR & Time Off Assistant |
| Hạn | **13/12/2026** |
| Việc bắt buộc | 1. Đọc và kiểm lại bốn tài liệu của vùng 02 · 2. Đưa lên GitHub |
| Báo cho Đức khi xong | Những chỗ đã sửa (nếu có), link Pull Request |

Bốn tài liệu của bạn là nền cho mọi tài liệu khác: Brief nói làm cái gì, Business Analysis nói nghiệp vụ chạy thế nào, SRS liệt kê yêu cầu, MVP Scope chọn cái nào làm trước. Mentor sẽ hỏi bạn "vì sao chọn bài toán này" và "bỏ cái gì ra khỏi MVP". Hôm nay đọc để trả lời được hai câu đó.

---

## Việc 1 — Đọc và kiểm lại

Đọc theo thứ tự này, vì file sau dựa vào file trước.

| # | File | Đọc kỹ phần nào | Tự hỏi |
|---|---|---|---|
| 1 | `docs/requirements/Project_Brief.md` | Mục 3 (vấn đề và mục tiêu), mục 5 (phạm vi), mục 6 (đối chiếu yêu cầu chính thức) | Vấn đề nêu có đúng với nơi nhóm định giới thiệu sản phẩm không? Mục 6 có đủ các yêu cầu của đề bài không? |
| 2 | `docs/business/Business_Analysis.md` | Mục 3–4 (quy trình hiện tại và điểm nghẽn), mục 6 (ba luồng A, B, C), mục 7 (ngoại lệ) | Quy trình hiện tại có đúng với cách một công ty nhỏ thực sự xử lý nghỉ phép không? |
| 3 | `docs/planning/MVP_Scope.md` | Mục 1 (luồng nhỏ nhất), mục 2 (Must have) | Luồng nhỏ nhất có demo được trong vài phút không? Bỏ phần nào ra thì vi phạm đề bài? |
| 4 | `docs/requirements/SRS_HR_TimeOff_Assistant.md` | Bảng yêu cầu ở Chương 5 (cột Độ ưu tiên) | Con số 58 yêu cầu gồm 34 Must, 17 Should, 7 Could có khớp với MVP Scope không? |

**Chín ngoại lệ ở mục 7 của Business Analysis** nên được đọc từng dòng, vì đây là chỗ mentor hay hỏi "nếu... thì sao":

1. Nhân viên chưa được cấp phép loại đó
2. Hỏi số phép hoặc đơn của đồng nghiệp
3. Người dùng bấm Hủy ở thẻ xác nhận
4. Bản nháp quá 15 phút chưa xác nhận
5. Bấm xác nhận hai lần
6. Câu hỏi quy chế không có trong kho tài liệu
7. Dịch vụ AI lỗi (hết hạn mức, sai khóa, quá 20 giây)
8. Odoo từ chối tạo đơn (vượt số dư, trùng ngày)
9. Nhờ trợ lý duyệt hoặc hủy đơn đã duyệt

Với mỗi dòng, hỏi: phản ứng của hệ thống có hợp lý với người dùng thật không? Có tình huống nào bạn nghĩ ra mà bảng chưa có? Nếu có, thêm một dòng vào bảng theo đúng định dạng ba cột. Nếu thấy một dòng sai, sửa và nói rõ trong commit.

**Hai chỗ cần kiểm tra chéo**

- Con số trong `MVP_Scope.md` (58 yêu cầu: 34 Must, 17 Should, 7 Could) phải bằng số trong SRS. Đã đếm thử: khớp.
- Bạn là chủ sở hữu của `MVP_Scope.md`, nên các nhóm yêu cầu ở mục 2 phải là những thứ nhóm thật sự sẽ làm trước. Nếu có nhóm nào bạn thấy làm không kịp, nói với cả nhóm trước khi sửa, vì thay đổi MVP kéo theo backlog và Jira.

Chỉ sửa những gì bạn đã kiểm và chắc chắn. Không thêm số liệu, tên văn bản pháp luật hay trích dẫn mà bạn chưa tự tìm thấy nguồn.

---

## Việc 2 — Đưa lên GitHub

```bash
git clone https://github.com/phantahuuduc/hr-timeoff-assistant.git
cd hr-timeoff-assistant
git config user.name "Tên của bạn"
git config user.email "email đã đăng ký GitHub"
git checkout -b review/khiem
# sửa file .md
git status
git diff
git add docs/business/Business_Analysis.md
git commit -m "Business Analysis: bổ sung ngoại lệ sau khi rà soát"
git push -u origin review/khiem
```

`git diff` cho thấy dòng nào đã đổi, nên xem trước khi commit. Chỉ `git add` những file bạn thật sự sửa. Sau đó vào GitHub bấm **Compare & pull request**, nhánh đích `main`, nhắn Đức duyệt. Nếu `git push` báo không có quyền, báo Đức thêm bạn vào danh sách cộng tác viên.

File `.docx` trong repo được dựng từ file `.md`, nên chỉ sửa file `.md`; bản `.docx` sẽ được dựng lại sau khi Pull Request được duyệt.

Nếu đọc xong mà không thấy gì cần sửa, vẫn nên có dấu trong lịch sử Git để thể hiện bạn đã rà soát. Thêm vào cuối `MVP_Scope.md` một dòng "Rà soát bởi Khiêm, 13/12/2026" rồi commit.

---

## Việc kế tiếp (chưa cần hôm nay, nhưng nên đọc trước)

Ba việc của bạn trong backlog:

| Ticket | Việc | Buổi | Phụ thuộc |
|---|---|---|---|
| HTA-14 | Tài liệu quy chế mẫu, nạp DOCX | 9 | HTA-04 |
| HTA-17 | Bộ 50 câu hỏi vàng và 20 câu từ chối | 10 | HTA-14 |
| HTA-27 | Tóm tắt ngữ cảnh trên chatter | 14 | HTA-26 |

Khi đến HTA-14 và HTA-17, đọc mục 5 của `docs/testing/Testing_Strategy.md`: 50 câu vàng phải có đáp án và nguồn trích dẫn, hai người chấm độc lập, ngưỡng đạt từ 80%. 20 câu không có căn cứ phải là những câu mà tài liệu mẫu **không** trả lời được, ngưỡng đạt từ 95%. Tài liệu quy chế mẫu cần có tiếng Việt có dấu và ít nhất một bảng, vì ca kiểm thử T-DOC-01 kiểm đúng hai điều đó.
