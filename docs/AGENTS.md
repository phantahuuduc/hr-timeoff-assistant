# docs/AGENTS.md — quy tắc khi sửa tài liệu

Tệp này bổ sung cho `AGENTS.md` ở thư mục gốc. Áp dụng khi AI sửa bất kỳ tệp nào trong `docs/`. Gặp chỗ mâu thuẫn với tệp gốc thì làm theo tệp này. Chủ sở hữu: Đô (vùng 03).

## 1. Bản gốc và bản Word

- **Tệp `.md` là bản gốc.** Chỉ sửa `.md`, không sửa tay `.docx`.
- **Sửa `.md` xong phải xuất lại `.docx` cùng tên, trong cùng commit.** Mentor đọc bản Word; bản Word cũ sẽ khiến mentor đọc nội dung lỗi thời. Dùng bản `.docx` hiện có làm mẫu định dạng:

  ```bash
  pandoc docs/design/SDS_HR_TimeOff_Assistant.md -o SDS_moi.docx \
      --reference-doc=docs/design/SDS_HR_TimeOff_Assistant.docx \
      --resource-path=docs/design
  python tools/docx_table_style.py SDS_moi.docx
  # mở SDS_moi.docx kiểm tra bảng và hình, đóng Word rồi mới chép đè lên bản cũ
  ```

- **Luôn chạy `tools/docx_table_style.py` ngay sau pandoc** (HTA-61). `--reference-doc` chỉ lấy kiểu chữ và kiểu đoạn từ tệp mẫu, không giữ viền bảng và màu hàng tiêu đề vì hai thứ này đặt trên từng bảng. Bỏ bước này thì mọi bảng trong bản Word mất viền và hàng tiêu đề xanh đậm, như đã xảy ra với SDS, Testing_Strategy và Decision_Log từ PR #20 đến #31.
- **`--resource-path` trỏ tới thư mục chứa tệp `.md`** khi tài liệu có hình (ví dụ `images/…` trong Quy_Trinh_Development). Thiếu tham số này pandoc thay hình bằng dòng chữ mô tả mà chỉ in cảnh báo.

- Đóng Word trước khi chép đè. Tệp đang mở thì không ghi được, và Word để lại tệp khóa `~$…` (tệp này đã nằm trong `.gitignore`).
- Sau khi xuất, tìm trong `.docx` để chắc chắn không có chuỗi `sk-`.

## 2. Mã định danh

Các tài liệu nối với nhau bằng mã định danh:

| Mã | Ý nghĩa | Ở đâu |
|---|---|---|
| `REQ-…` | Yêu cầu chức năng | SRS chương 5 |
| `NFR-…` | Yêu cầu phi chức năng | SRS |
| `UC-…` | Use case | SRS chương 6 |
| `BR-…` | Luật nghiệp vụ | SRS chương 8 |
| `F-…` | Nhóm tính năng | SRS 1.2.1 |
| `DEC-…` | Quyết định | Decision_Log |
| `POC-…` | Thử nghiệm đã chạy | Feasibility_POC |
| `T-…` | Ca kiểm thử | Testing_Strategy |
| `HTA-…` | Ticket Jira | Backlog_Plan |

Quy tắc dùng mã:
- **Không đánh số lại, không dùng lại mã đã có.** Mã mới nối tiếp số lớn nhất hiện có, ví dụ sau T-FUNC-09 là T-FUNC-10. Mã bỏ đi thì ghi "đã bỏ", không xóa dòng.
- **Thêm hay đổi một `REQ-…` thì phải cập nhật cả chuỗi:**
  - ma trận truy vết SRS chương 10;
  - mục SDS liên quan;
  - ca `T-…` trong Testing_Strategy.

  Một yêu cầu mà không có ca kiểm thử là tài liệu chưa xong.

## 3. Đầu tài liệu và lịch sử

- Mỗi lần sửa, cập nhật dòng *Ngày cập nhật* và thêm một dòng vào bảng lịch sử phiên bản. Dòng mới nêu: phiên bản, ngày, người sửa, sửa gì. Sửa nội dung thì tăng số phụ (1.2 → 1.3); viết lại cấu trúc thì tăng số chính.
- Nếu thay đổi làm sai một ô trong bảng **Đánh giá chất lượng tài liệu** (Traceable, Understandable, Actionable, Verifiable, Maintainable) thì sửa ô đó. Ví dụ: số ca kiểm thử, số yêu cầu Must.

## 4. Văn phong

- Tiếng Việt có dấu, câu ngắn, một ý một câu. Thuật ngữ kỹ thuật giữ nguyên tiếng Anh trong dấu `` ` ``: tên model, trường, phương thức, endpoint.
- Viết điều kiểm chứng được. Ví dụ ghi "trả `FORBIDDEN`, không tạo `hr.leave`", không ghi "xử lý phù hợp".
- Nói về Odoo thì ghi căn cứ: mã `POC-…`, hoặc tệp và dòng trong mã nguồn Odoo 19.
- Không chép khóa API, mật khẩu, dữ liệu cá nhân thật vào tài liệu. Dữ liệu ví dụ dùng tên giả: `nv_a`, `nv_b`, `ql`, `hr`.

## 5. Phạm vi

- Không sửa `docs/planning/ca_nhan/`. Đó là ghi chú cá nhân, không thuộc tài liệu nhóm.
- Không sửa tệp trong `docs/testing/evidence/` và `docs/research/evidence/`. Đó là log gốc; muốn bổ sung thì thêm tệp mới.
- Tài liệu của vùng khác: sửa được khi ticket yêu cầu, nhưng ghi rõ trong PR để chủ sở hữu review.

  | Tài liệu | Chủ sở hữu |
  |---|---|
  | SRS, Project_Brief, Business | Khiêm (vùng 02) |
  | SDS, Decision_Log, Huong_Dan_Hexagonal | Đô (vùng 03) |
  | Testing_Strategy | Đức (vùng 01, kiêm 04) |
  | Backlog_Plan | Đức (vùng 01) |
