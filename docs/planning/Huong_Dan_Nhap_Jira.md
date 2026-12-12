# Hướng dẫn nhập backlog vào Jira (5 phút)

File `jira_import.csv` cùng thư mục này chứa 7 Epic và 35 Story, đúng định dạng Jira import.

## Các bước

1. **Mở Jira** → `phantahuuduc.atlassian.net` → vào dự án **HTA**
2. Trên thanh menu trên cùng, bấm **⋯** (ba chấm) hoặc vào **Project settings**
3. Chọn **Import issues** (hoặc vào đường dẫn: `phantahuuduc.atlassian.net/jira/projects/HTA/import`)
4. Nếu không thấy Import issues ở project, dùng cách toàn cục:
   - Bấm nút **⚙ Settings** (góc trên phải) → **System** → **Import and Export** → **External System Import** → **CSV**
   - Hoặc truy cập: `phantahuuduc.atlassian.net/secure/admin/CsvSetupPage.jspa`
5. **Chọn file** `jira_import.csv`
6. Jira sẽ hiện bảng ánh xạ cột. Kiểm tra:
   - `Summary` → Summary
   - `Issue Type` → Issue Type
   - `Priority` → Priority
   - `Description` → Description
   - `Epic Name` → Epic Name (hoặc Epic Link nếu Epic đã tạo)
   - `Assignee` → bỏ qua nếu tên không khớp tài khoản Jira (gán tay sau)
   - `Labels` → Labels
7. Bấm **Next** → **Begin Import** → đợi khoảng 1 phút
8. Vào **Board** → kéo các Story vào Sprint tương ứng

## Nếu không tìm thấy Import CSV

Jira Cloud gói Free có thể ẩn chức năng Import. Trong trường hợp đó:

**Cách thủ công nhanh nhất:** tạo từng issue bằng phím tắt **C** (bấm phím C trên bàn phím khi đang ở board). Mỗi issue chỉ cần điền:
- **Summary:** copy dòng từ cột đầu tiên trong file CSV (ví dụ: `HTA-01: Dựng môi trường bằng Docker Compose`)
- **Issue Type:** Story (hoặc Epic cho 7 dòng đầu)
- **Description:** copy từ cột Description

Với 35 Story, mất khoảng 15–20 phút.

## Sau khi nhập xong

- Tạo **Sprint** cho từng giai đoạn (Sprint 1 đến Sprint 5, Release)
- Kéo Story vào Sprint tương ứng theo Epic
- Gán người (Assignee) theo cột "Người phụ trách" trong `backlog.csv`
