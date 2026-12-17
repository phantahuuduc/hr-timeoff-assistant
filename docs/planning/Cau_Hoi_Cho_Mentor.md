# Câu hỏi cần hỏi Mentor — Nhóm Hi5

| | |
|---|---|
| Ngày lập | 15/12/2026 |
| Dự án | HR & Time Off Assistant (`hr_timeoff_assistant`) |
| Môn | Chuyên đề Python — Kiến Vua × ITC / ANTKING |

---

## 1. Readiness Gate và tiến độ

**1.1.** Bộ tài liệu MUST HAVE đã nộp trên repo (SRS, SDS, Project Brief, Business Analysis, MVP Scope, Feasibility POC, Testing Strategy, Decision Log, Backlog Plan, AGENTS.md, Dockerfile, docker-compose.yml). Mentor xác nhận nhóm đã qua Readiness Gate chưa, hay còn thiếu gì?

**1.2.** POC-14 (gọi công cụ bằng tiếng Việt qua API thật) và POC-15 (dựng Docker) chưa chạy được vì chưa có khóa API và chưa có máy cài Docker. Hai POC này có bắt buộc xong trước Readiness Gate không, hay được phép làm đầu buổi 5?

**1.3.** Lộ trình trong SRS chia 15 buổi (buổi 5–19) thành 7 Sprint. Lịch buổi học cụ thể (ngày nào là buổi 5, buổi 7…) nhóm chưa biết chính xác. Mentor cho lịch các buổi còn lại được không?

---

## 2. Yêu cầu kỹ thuật và nghiệp vụ

**2.1.** Module chưa có `__manifest__.py` (đó là việc HTA-03, Sprint 1). Nhóm hiểu là Sprint 0 chỉ nộp tài liệu, chưa cần code chạy được. Hiểu vậy có đúng không?

**2.2.** Nhà cung cấp AI: nhóm đã chốt dùng OpenAI (DEC-02). Mỗi thành viên tự đăng ký khóa API, hay môn học có cấp khóa chung?

**2.3.** Yêu cầu chính thức (D3 slide 7) ghi "Odoo 19". SRS 1.1 đã chuyển sang Odoo 19.0, nhưng có hai chỗ trong SRS còn ghi nhầm "Odoo Community 17" (dòng 54 và dòng 788). Nhóm sẽ sửa — xác nhận lại baseline là Odoo 19.0 Community, đúng không?

**2.4.** Demo cuối kỳ (buổi 19) yêu cầu "demo trực tiếp, giải thích mã, báo cáo chi tiết". Demo chạy trên máy của nhóm (localhost qua Docker Compose) hay cần deploy lên server nào?

---

## 3. Phạm vi và tiêu chí chấm

**3.1.** SRS có 58 yêu cầu: 34 Must, 17 Should, 7 Could. MVP chỉ bao gồm 34 Must. Khi chấm điểm, mentor đánh giá trên toàn bộ 58 hay chỉ trên phần Must (MVP)?

**3.2.** Nhóm chọn không cho trợ lý duyệt hoặc từ chối đơn nghỉ (BR-01: quyết định quản trị phải có dấu vết người thật). Ranh giới này có phù hợp với kỳ vọng của môn không, hay mentor muốn trợ lý có thể thực hiện thêm hành động nào?

**3.3.** Trợ lý chỉ hỗ trợ tiếng Việt. Có cần hỗ trợ thêm tiếng Anh không?

---

## 4. Quy trình làm việc nhóm

**4.1.** AGENTS.md quy định không commit thẳng lên `main`, phải qua Pull Request. Mentor có yêu cầu gì thêm về quy trình Git không (ví dụ: bắt buộc review từ ít nhất 1 người khác, hay chỉ cần tự review)?

**4.2.** Nhóm dùng Jira (49 ticket đã tạo). Mentor có muốn được thêm vào board Jira để theo dõi, hay chỉ cần xem trên repo GitHub?

**4.3.** Mỗi buổi học cần báo cáo gì cho mentor? Báo qua Zalo hay cần nộp trên hệ thống nào?

---

## 5. Tài nguyên và hỗ trợ

**5.1.** Nhóm cần máy có Docker để chạy Odoo 19 + PostgreSQL + ChromaDB. Nếu có thành viên không cài được Docker trên máy cá nhân, môn học có cung cấp máy ảo hoặc server chung không?

**5.2.** Chi phí API OpenAI do nhóm tự chịu. Mentor có ước lượng mức chi phí hợp lý cho cả dự án không, để nhóm đặt hạn mức?

---

*Danh sách này sẽ được cập nhật khi có câu hỏi mới phát sinh trong quá trình phát triển.*
