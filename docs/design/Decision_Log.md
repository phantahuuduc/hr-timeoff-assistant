# Decision Log — HR & Time Off Assistant

| | |
|---|---|
| Chủ sở hữu | Đô — vùng 03, Architecture |
| Tác giả | Đô (vùng 03) |
| Người đóng góp | Đức (vùng 01), Khiêm (vùng 02) |
| Reviewer nội bộ | Đức (vùng 01) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 24/12/2026 |
| Trạng thái | **Ready for mentor review** |

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | 16 DEC có mã duy nhất, mỗi DEC gắn bằng chứng (POC, mã nguồn, D3 slide) |
| **Understandable** | ✔ | Mỗi quyết định có bối cảnh, lựa chọn, lý do, bằng chứng trong cùng dòng |
| **Actionable** | ✔ | Trạng thái rõ: Đã chốt / Đề xuất / Thay thế. Mỗi DEC chỉ ra cách áp dụng |
| **Verifiable** | ✔ | Bằng chứng trỏ tới POC cụ thể hoặc dòng mã nguồn Odoo 19 |
| **Maintainable** | ✔ | Thay đổi phạm vi ghi DEC mới, quyết định cũ chuyển sang Thay thế |

Mỗi quyết định ghi bối cảnh, lựa chọn, lý do, bằng chứng. Trạng thái: **Đã chốt**, **Đề xuất** (chờ nhóm xác nhận), **Thay thế** (bị quyết định sau thay).

| Mã | Ngày | Quyết định | Trạng thái | Lý do | Bằng chứng |
|---------|------------|----------------------------------|----------|----------------------------|--------------------|
| DEC-01 | 10/12/2026 | Phiên bản đích là **Odoo 19.0 Community**, ảnh Docker `odoo:19.0` (không dùng `latest`, vì `latest` là 20.0) | Đã chốt | Baseline chính thức của môn | D3 slide 7; Odoo Research mục 1 |
| DEC-02 | 12/12/2026 | Nhà cung cấp AI: **OpenAI** (`gpt-6.2-sol` trả lời và gọi công cụ, `gpt-6-luna` phân loại, `text-embedding-3-small` embedding). Claude được hỗ trợ qua cùng giao diện `LlmClient` | **Thay thế một phần** bởi DEC-15 (phần chat); phần embedding còn hiệu lực | Một khóa cho cả sinh văn bản và embedding; Claude cần thêm nhà cung cấp embedding | AI Research mục 2; nhóm đồng thuận 12/12 |
| DEC-03 | 10/12/2026 | Kho vector: ChromaDB chạy thành dịch vụ riêng trong Compose, Odoo dùng gói `chromadb-client` 1.5.9; phiên bản máy chủ Chroma ghim cùng 1.5.9 | Đã chốt | Không cần extension PostgreSQL; client nhẹ, không kéo theo thư viện nặng vào ảnh Odoo | POC-12; chưa dựng Compose (POC-15) |
| DEC-04 | 10/12/2026 | MVP nhận tài liệu quy chế **DOCX**; PDF là Should, bắt buộc xem trước đoạn | Đã chốt | PDF tiếng Việt mẫu bị vỡ dấu với cả ba thư viện | POC-13 |
| DEC-05 | 10/12/2026 | Ràng buộc dùng `models.Constraint`; route dùng `type='jsonrpc'` | Đã chốt | Odoo 19 bỏ qua `_sql_constraints`; `type='json'` lỗi thời | POC-09 |
| DEC-06 | 10/12/2026 | Bỏ LangChain khỏi `external_dependencies`; tự viết bộ tách đoạn và vòng gọi công cụ | Đã chốt | Chỉ dùng hai chức năng nhỏ; thêm một phụ thuộc lớn làm khó cài và khó giải thích mã khi bảo vệ | SDS 1.0 mục 3.2 chỉ dùng splitter |
| DEC-07 | 10/12/2026 | Số dư phép lấy từ `hr.leave.type.get_allocation_data()` | Đã chốt | Cách tự tính trong SDS 1.0 đếm số đơn thay vì số ngày, bỏ qua phép cộng dồn và hết hạn | POC-01, POC-07c |
| DEC-08 | 10/12/2026 | Lịch nghỉ đồng nghiệp đọc từ `hr.leave.report.calendar` | Đã chốt | Nhân viên không đọc được `hr.leave` của người khác; báo cáo lịch cho thấy tên và khoảng ngày, ẩn lý do | POC-06, POC-10 |
| DEC-09 | 10/12/2026 | Trợ lý chỉ **rút đơn đang chờ duyệt** (xóa, có xác nhận); không hủy đơn đã duyệt | Đã chốt | Odoo 19 không "hủy" được đơn `confirm`; hủy đơn đã duyệt giữ trên giao diện Odoo theo BR-01 | POC-11, POC-11b, POC-11c |
| DEC-10 | 10/12/2026 | Quản lý trực tiếp là người được đặt `leave_manager_id`; không gán `group_hr_holidays_user` cho quản lý | Đã chốt | Nhóm `group_hr_holidays_user` thấy toàn bộ đơn của công ty | Odoo Research mục 5.1; POC-00b |
| DEC-11 | 10/12/2026 | Trường mới trên `hr.leave` tên `assistant_origin`, `assistant_conversation_id` (không dùng tiền tố `x_`) | Đã chốt | `x_` là quy ước cho trường tạo thủ công | `ir_model.py` dòng 1380 |
| DEC-13 | 20/12/2026 | **MVP phân hai nhóm nguồn tạo đơn**, giữ nguyên `assistant_origin` kiểu `Boolean`: `False` là nhân viên tự lập (hoặc nhân sự lập hộ), `True` là trợ lý soạn rồi nhân viên xác nhận. Dấu gắn ngay lúc `/chat/confirm` tạo đơn, không suy đoán ngược bằng AI. **Không** ghi đè `create`/`write` của `hr.leave` để khóa trường. Thống kê theo nguồn để sau demo. Nghiên cứu vùng 03 đề xuất bốn nhóm — chưa đưa vào MVP | **Đã chốt** | Hai nhóm thêm ("lập hộ", "nhập hàng loạt") nằm ngoài phạm vi module, vốn chỉ xử lý tương tác qua hội thoại. Ghi đè `create`/`write` sẽ phá nguyên tắc "chỉ thêm trường, không ghi đè phương thức" (SDS 3.3.6) — cái giá không đáng cho một dấu thống kê, nhất là khi `readonly=True` chỉ khóa trên giao diện còn RPC vẫn qua được. Mở rộng sang `Selection` về sau là thay đổi cục bộ trong một tệp | Nghiên cứu phân loại nguồn tạo đơn (vùng 03, 17/12/2026); `models/hr_leave.py`; SDS 3.3.7; góp ý mentor buổi 6 |
| DEC-12 | 12/12/2026 | Gói `services/leave_rules` (Python thuần) giữ hai vai trò: **nguồn dữ liệu ngày lễ Việt Nam** để nạp vào `resource.calendar.leaves`, và **bộ kiểm tra chéo** con số của Odoo trong test. Số dư và số ngày trả cho người dùng vẫn lấy từ Odoo (`get_allocation_data`, `hr.leave.new()`); phép cộng 1 ngày/tháng cấu hình bằng `hr.leave.accrual.plan`. Hai công cụ `calculate_leave_days`, `list_public_holidays` của gói này gộp vào `check_leave_conflict`, `get_public_holidays` trong SRS khi ghép vào Odoo | **Đã chốt** | Hai nơi cùng tính số dư sẽ lệch nhau, vi phạm NFR-05; Odoo đã có accrual plan và tự trừ ngày lễ khi tính đơn | `hr_leave_accrual_plan.py`, `hr_leave_accrual_plan_level.py` (Odoo 19); POC-16; 26 test của `leave_rules` chạy xanh ngày 12/12/2026; nhóm đồng thuận 12/12 |
| DEC-14 | 22/12/2026 | **Module theo kiến trúc hexagonal** (ports và adapters). `services/` chia bốn tầng `domain`, `ports`, `application`, `adapters`; `bootstrap.py` là nơi duy nhất lắp ghép. Phụ thuộc chỉ hướng vào trong. Lõi không `import odoo` và không nhận `env`; công cụ nhận `ToolContext`. `models/`, `controllers/` giữ ở gốc module vì Odoo bắt buộc. Bước gửi đơn đặt ở `application/`, ràng buộc `UNIQUE(leave_id)` vẫn ở model. Thay câu “chấp nhận cổng ngầm trong MVP” ở SDS 2.1.1 bản 1.3 | **Đã chốt** | Thử được nghiệp vụ không cần Odoo; đổi nhà cung cấp AI không sửa lõi; câu lệnh ORM trên dữ liệu nghỉ phép nằm một chỗ nên dễ rà quyền. Đánh đổi: nhiều tệp hơn, dữ liệu mới phải qua cổng. Phương án đã cân nhắc: giữ năm lớp và chỉ mô tả bằng khung hexagon (bản 1.3), bị loại vì lớp AI vẫn phụ thuộc ORM | Nhóm thống nhất 22/12/2026; SDS 2.1; `docs/testing/evidence/DEC-14_ket_qua_test.txt`; `test_architecture.py` |
| DEC-15 | 24/12/2026 | **Chat dùng DeepSeek, embedding dùng OpenAI.** DeepSeek (`deepseek-flash`, tắt chế độ suy luận) phân loại ý định, trả lời và gọi công cụ; OpenAI `text-embedding-3-small` tạo vector cho nhánh tra quy chế. Hai khóa riêng: `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`. `AI_PROVIDER` mặc định là `deepseek`; `openai` vẫn chọn được. Thay phần chat của DEC-02 | **Đã chốt** | Nhóm đã có khóa DeepSeek để cả nhóm thử ngay, khóa OpenAI mua sau. Thiếu khóa OpenAI thì chat vẫn chạy, chỉ nhánh tra quy chế báo chưa cấu hình. Đánh đổi: hai nhà cung cấp, hai khóa; câu hỏi và kết quả công cụ gửi tới DeepSeek, nên mọi kết quả phải qua `sanitize()` (SDS 5.5, HTA-28) và nhóm chỉ thử bằng dữ liệu mẫu. Phương án đã loại: chỉ dùng DeepSeek (không có API embedding) | Nhóm thống nhất 24/12/2026; chạy thật đúng 30/30 câu T-INT-01, `docs/testing/evidence/HTA-62_DeepSeek_ket_qua_test.txt`; SDS 5.1 |
| DEC-17 | 24/12/2026 | **Lưu trích dẫn thành bản chụp JSON trên tin nhắn.** `message.citations = fields.Json()` giữ nguyên danh sách nguồn đã trả cho người dùng, bỏ `citation_ids`. Không cấp quyền đọc chunk cho nhân viên, không thêm `sudo()`. REQ-RAG-06 thống kê bằng SQL view trên trường JSON, chỉ trả số lần trích dẫn | **Đã chốt** | Nhân viên không đọc được chunk nên `citation_ids` không lưu được; lập chỉ mục lại xóa đoạn cũ làm mất nguồn của cả nhân sự. Bản chụp cũng đúng với điều người dùng đã thấy lúc hỏi. Đánh đổi: tài liệu đổi tên thì lịch sử vẫn hiện tên cũ. Phương án đã loại: `sudo()` hẹp trong adapter (nới quyền mà vẫn mất nguồn khi lập chỉ mục lại) | Đức nêu ở PR #52 và nghiêng về JSON; Đô thử trên PR #52 ngày 24/12/2026: lịch sử của nhân viên có 0 nguồn, của nhân sự có 1 nguồn rồi còn 0 sau khi lập chỉ mục lại |
