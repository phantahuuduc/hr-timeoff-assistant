# Rule nghiệp vụ: Ngày lễ Việt Nam và phép năm

| | |
|---|---|
| Chủ sở hữu | Đô (vùng 03) |
| Tác giả | Đô (vùng 03) |
| Người đóng góp | Đức (vùng 01) |
| Reviewer nội bộ | Đức (vùng 01), Khiêm (vùng 02) |
| Ngày tạo | 10/12/2026 |
| Ngày cập nhật | 29/12/2026 |
| Trạng thái | **Ready for mentor review** |

Mã code: `hr_timeoff_assistant/services/leave_rules/` · Test: `leave_rules/tests/test_leave_rules.py`

### Đánh giá chất lượng tài liệu

| Tiêu chí | Đạt | Ghi chú |
|---|---|---|
| **Traceable** | ✔ | Mỗi rule gắn mã BR của SRS. Căn cứ pháp luật: BLLĐ 2019, Luật 52/2026/QH16, Nghị định 145/2020 |
| **Understandable** | ✔ | Bảng ngày lễ rõ ràng, có ví dụ tính toán cụ thể |
| **Actionable** | ✔ | Rule BR-15: chatbot không tự đếm, chỉ gọi công cụ. Nêu rõ nguồn dữ liệu từ đâu |
| **Verifiable** | ✔ | 26 ca kiểm thử tự động đã xanh. Đối chiếu số hiệu luật với bcy.gov.vn, baohiemxahoidientu.vn |
| **Maintainable** | ✔ | Khi luật thay đổi, cập nhật bảng ngày lễ và chạy lại test. Chủ sở hữu rõ |

## 1. Rule

| Mã | Rule |
|---|---|
| BR-13 | Mỗi tháng làm việc đủ được cộng **1 ngày phép năm**, tối đa 12 ngày/năm. Phép chưa nghỉ được cộng dồn trong năm (ví dụ 5 tháng chưa nghỉ = 5 ngày). |
| BR-07 (cụ thể hóa) | Trong một đơn nghỉ, **chỉ ngày làm việc bị trừ phép**. Ngày lễ, Tết luật định, ngày nghỉ bù, ngày công ty cho nghỉ và ngày nghỉ hằng tuần **không trừ phép**. |
| BR-14 | Ngày lễ trùng ngày nghỉ hằng tuần thì được **nghỉ bù vào ngày làm việc kế tiếp**. |
| BR-15 | Chatbot không tự đếm ngày hay tự nhớ ngày lễ. Mọi con số đều do công cụ `calculate_leave_days` / `list_public_holidays` tính, chatbot chỉ diễn đạt lại. |

## 2. Danh sách ngày lễ hưởng nguyên lương

| Ngày lễ | Số ngày | Áp dụng từ | Căn cứ |
|---|---|---|---|
| Tết Dương lịch (1/1) | 1 | trước 2021 | Khoản 1 Điều 112 BLLĐ 2019 |
| Tết Âm lịch | 5 | trước 2021 | Khoản 1 Điều 112 |
| Giỗ Tổ Hùng Vương (10/3 âm lịch) | 1 | trước 2021 | Khoản 1 Điều 112 |
| Chiến thắng 30/4 | 1 | trước 2021 | Khoản 1 Điều 112 |
| Quốc tế Lao động 1/5 | 1 | trước 2021 | Khoản 1 Điều 112 |
| Quốc khánh (2/9 + 1 ngày liền kề) | 2 | trước 2021 | Khoản 1 Điều 112 |
| Ngày Văn hóa Việt Nam (24/11) | 1 | 01/7/2026 | Nghị quyết 28/2026/QH16 |
| Ngày Tổ quốc tri ân, Thương binh liệt sĩ (27/7) | 1 | 01/3/2027 | Luật 52/2026/QH16 sửa đổi BLLĐ |

Tổng số ngày lễ: **11 ngày (2025) → 12 ngày (2026) → 13 ngày (từ 2027)**. Code tự áp đúng theo ngày hiệu lực.

Ngày cụ thể của Tết Âm lịch và ngày thứ hai của Quốc khánh do Nhà nước công bố hằng năm. Doanh nghiệp được chọn phương án riêng nhưng phải báo trước cho người lao động ít nhất 30 ngày. Vì vậy hai điểm này là **tham số** (`YearOverride`), không viết cứng:
- Năm 2027 mặc định theo khu vực nhà nước (Thông báo 11483/TB-BNV): Tết nghỉ 04/02–10/02/2027, Quốc khánh 02–03/9.
- Năm chưa có thông báo: nghỉ 30 Tết + mùng 1–4, và Quốc khánh 2/9 + 3/9.

## 3. Ví dụ để kiểm chứng tay

Một nhân viên chưa nghỉ ngày nào từ đầu năm 2027. Ngày 01/6/2027 nhân viên này đã tích lũy 5 ngày phép, và hỏi nghỉ từ 30/8 đến 06/9/2027:

| Ngày | Loại | Trừ phép |
|---|---|---|
| 30/8, 31/8, 01/9 | Ngày làm việc | Có (3) |
| 02/9, 03/9 | Quốc khánh | Không |
| 04/9, 05/9 | Thứ Bảy, Chủ nhật | Không |
| 06/9 | Ngày làm việc | Có (1) |

Kết quả: nghỉ 8 ngày, **trừ 4 ngày phép**, còn lại 5 − 4 = **1 ngày**.

## 4. Giả định đang dùng (vùng 02 cần xác nhận với nhóm)

1. Phép được cộng khi **làm đủ tháng**: vào làm 15/3 thì đến hết 14/4 mới được cộng ngày đầu tiên. Có thể đổi sang cộng ngay đầu tháng bằng `AccrualPolicy(credit_at_month_start=True)`.
2. Ngày nghỉ hằng tuần mặc định là thứ Bảy và Chủ nhật. Công ty làm thứ Bảy thì cấu hình `weekly_rest_days={6}`.
3. Số dư chỉ tính phép **đã tích lũy đến hôm nay**, không cộng trước phép của các tháng tương lai.
4. Chỉ tính ngày trọn. Nghỉ nửa ngày, nghỉ theo giờ, +1 ngày phép mỗi 5 năm thâm niên (Điều 114) và 2 ngày lễ thêm cho lao động nước ngoài chưa làm.

## 5. Cần làm tiếp khi ghép vào Odoo (vùng 03)

- Odoo tính số ngày nghỉ dựa trên lịch làm việc và "ngày nghỉ chung" (public holidays) của công ty. Để số liệu của chatbot **khớp 100% với màn hình Time Off** (NFR-05), cần đồng bộ `holiday_calendar(year)` vào ngày nghỉ chung của Odoo. Ngoài ra cần cấu hình accrual plan 1 ngày/tháng. Tên model và field phải **đối chiếu với source Odoo 19** trước khi code.
- `EmployeeLeaveContext` (ngày vào làm, phép đã dùng, phép chờ duyệt) phải do server lấy theo `env.user`. Không nhận từ tham số mà LLM sinh ra.

**Đã làm (HTA-65, DEC-20, 29/12/2026): ngày lễ tự có trong lịch công ty.** Hệ thống nạp ngày lễ khi cài, khi nâng cấp module và mỗi ngày một lần. Không ai phải nhớ bấm nút.

- Nạp ngày lễ và ngày nghỉ bù của **năm nay và hai năm tới**. Năm đã có thông báo của Nhà nước (hiện là 2027) thì nạp đủ. Năm chưa có thì chỉ nạp ngày chắc chắn được nghỉ: ngày lễ cố định, Giỗ Tổ và những ngày Tết mà phương án nào cũng nghỉ. Khi có thông báo, thêm năm vào `PUBLIC_SECTOR_OVERRIDES`; lần chạy kế tiếp nạp thêm cho đủ.
- **Đơn chỉ gồm ngày lễ hoặc ngày nghỉ hằng tuần bị từ chối**, ở trợ lý, trên form của Odoo và khi nhân sự tạo hộ. Khoảng nghỉ dài có ngày lễ ở giữa vẫn tạo được và chỉ trừ ngày làm việc: 31/12/2026–04/01/2027 trừ 2 ngày.
- Lịch còn thiếu ngày lễ thì đơn chạm ngày đó cũng bị từ chối, kèm cách sửa. Loại phép tính cả ngày lễ, như nghỉ thai sản, không bị chặn.
- Ngày đã có trong lịch, kể cả nhập tay, được giữ nguyên. Công ty chọn phương án Tết khác khu vực nhà nước thì sửa trực tiếp các dòng; ngày nghỉ bù đã xóa không bị tự thêm lại. Ngày lễ theo luật thì không bỏ được.
- Muốn nạp lại ngày đã xóa: **Time Off → Configuration → Public Holidays**, bấm **Nạp ngày lễ Việt Nam**.
- Lịch làm việc của công ty phải đặt múi giờ Việt Nam. Sai múi giờ thì hệ thống không nạp, nút bấm nói cần sửa gì.
- Ngày nghỉ bù tính theo các ngày không có ca trong lịch làm việc của công ty.
- Đơn đã có mà trùng ngày lễ thì Odoo tự tính lại và trả ngày phép.

## 6. Nguồn tra cứu (ngày 10/12/2026)

- [Thư viện Pháp luật: Luật 52/2026/QH16](https://thuvienphapluat.vn/van-ban/Lao-dong-Tien-luong/Luat-sua-doi-Bo-luat-Lao-dong-Luat-Luu-tru-Luat-Binh-dang-gioi-Luat-Hoat-dong-chu-thap-do-2026-so-52-2026-QH16-736662.aspx)
- [LuatVietnam: Luật số 52/2026/QH16](https://luatvietnam.vn/lao-dong/luat-so-52-2026-qh16-sua-doi-bo-luat-lao-dong-luat-luu-tru-luat-binh-dang-gioi-luat-chu-thap-do-luat-viec-lam-459088-d1.html)
- [Báo điện tử BHXH: Luật 52/2026/QH16](https://baohiemxahoidientu.vn/van-ban/chi-tiet/luat-52-2026-qh16-luat-sua-doi-bo-sung-mot-so-dieu-cua-bo-luat-lao-dong-luat-luu-tru-luat-binh-dang-gioi-luat-hoat-dong-chu-thap-do-luat-viec-lam)
- [LuatVietnam: Chính thức bổ sung 2 ngày lễ hưởng nguyên lương vào Bộ luật Lao động](https://luatvietnam.vn/tin-van-ban-moi/chinh-thuc-bo-sung-2-ngay-le-huong-nguyen-luong-vao-bo-luat-lao-dong-186-116674-article.html)
- [LuatVietnam: 9 điểm mới của Bộ luật Lao động 2019 sau sửa đổi năm 2026](https://luatvietnam.vn/lao-dong-tien-luong/diem-moi-cua-bo-luat-lao-dong-2019-sau-sua-doi-nam-2026-562-116719-article.html)
- [Cổng TTĐT Hà Tĩnh: Ngày Văn hóa Việt Nam 24/11, người lao động được nghỉ hưởng nguyên lương](https://hatinh.gov.vn/vi/bai-viet/ngay-van-hoa-viet-nam---2411-nguoi-lao-dong-duoc-nghi-huong-nguyen-luong)
- [Bộ Nội vụ: Thông báo lịch nghỉ Tết Âm lịch và lễ Quốc khánh năm 2027](https://moha.gov.vn/tin-tuc/thong-bao-lich-nghi-tet-am-lich-va-le-quoc-khanh-nam-2027---id19741) (trang chưa đọc được nội dung, ngày lấy qua báo chí)

**Đối chiếu ngày 12/12/2026:**
- Nghị quyết 28/2026/QH16 (24/11 là Ngày Văn hóa Việt Nam, người lao động nghỉ hưởng nguyên lương) thông qua 24/4/2026, hiệu lực 01/7/2026 — khớp với bảng trên (nguồn: thuvienphapluat.vn, luatvietnam.vn, cổng TTĐT Cần Thơ).
- Luật sửa đổi, bổ sung một số điều của Bộ luật Lao động thông qua 21/11/2026, hiệu lực 01/3/2027; ngày 27/7 áp dụng từ năm 2027 — khớp (nguồn: moj.gov.vn, baolaocai.vn).

**Đối chiếu số hiệu ngày 13/12/2026 (Đô, vùng 03):**
- [Ban Cơ yếu Chính phủ — văn bản 52/2026/QH16](https://bcy.gov.vn/?pageid=27218&p_steering=221140) (cổng cơ quan nhà nước): số ký hiệu **52/2026/QH16**, ngày ban hành **21/11/2026**, hiệu lực **01/03/2027**, người ký Chủ tịch Quốc hội Trần Thanh Mẫn — khớp với bảng mục 2.
- [Bảo hiểm xã hội điện tử — Luật 52/2026/QH16](https://baohiemxahoidientu.vn/van-ban/chi-tiet/luat-52-2026-qh16-luat-sua-doi-bo-sung-mot-so-dieu-cua-bo-luat-lao-dong-luat-luu-tru-luat-binh-dang-gioi-luat-hoat-dong-chu-thap-do-va-luat-viec-lam): cùng số hiệu, ngày ban hành 21/11/2026, cơ quan ban hành Quốc hội (trang không ghi ngày hiệu lực).
- [Thư viện Pháp luật — Luật 52/2026/QH16](https://thuvienphapluat.vn/van-ban/Lao-dong-Tien-luong/Luat-sua-doi-Bo-luat-Lao-dong-Luat-Luu-tru-Luat-Binh-dang-gioi-Luat-Hoat-dong-chu-thap-do-2026-so-52-2026-QH16-736662.aspx): không mở được bằng công cụ tự động (HTTP 403), chưa đối chiếu.
- **Còn lại:** hai trang trên chỉ có thông tin văn bản, chưa trích nguyên văn khoản sửa Điều 112 (thêm 27/7 và 24/11). Nội dung này hiện dựa trên bài của LuatVietnam; muốn chắc chắn cần đọc toàn văn PDF đính kèm trên trang Ban Cơ yếu Chính phủ.
- Thông báo 11483/TB-BNV ngày 09/10/2026: khu vực nhà nước nghỉ Tết 04/02–10/02/2027, Quốc khánh 02–03/9/2027 — khớp (nguồn: hatinh.gov.vn). Doanh nghiệp được chọn một trong ba phương án nghỉ Tết và ngày liền kề Quốc khánh là 1/9 hoặc 3/9.

Cách ghép gói này vào Odoo đã ghi ở `docs/design/Decision_Log.md` (DEC-12) và ca kiểm thử T-FUNC-08 trong `docs/testing/Testing_Strategy.md`.
