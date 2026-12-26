# Hướng dẫn kiến trúc hexagonal cho thành viên nhóm Hi5

| | |
|------------------|--------------------------------------------------------------------------|
| Chủ sở hữu | Đô — vùng 03, Architecture |
| Phiên bản | 1.6 — 25/12/2026 (HTA-29 do Đô làm, ghi tệp thật và cách ghi nhật ký; bản 1.5 HTA-26: ghi tệp thật của `ApprovalPort`; bản 1.4 HTA-64: cách hiện họ tên cho người dùng, DEC-16; bản 1.3 HTA-20 chuyển sang Đô, ghi tệp thật; bản 1.2 HTA-15: tên tệp thật của phần nạp tài liệu; bản 1.1 HTA-28 do Đô làm, thêm quy tắc đặt khóa cho tên người) |
| Dành cho | Mọi thành viên viết mã trong `hr_timeoff_assistant/`, và công cụ AI mà thành viên dùng |
| Căn cứ | DEC-14; SDS mục 2.1 |

Đọc mục 1 đến 3 là đủ để biết đặt mã ở đâu. Mục 4 dành cho lúc bắt tay viết công cụ.

## 1. Hiểu trong một phút

Nghĩ tới **ổ cắm điện**. Cái quạt chỉ cần biết ổ cắm có hai lỗ. Nó không cần biết điện đến từ thủy điện hay máy phát.

Dự án của mình cũng vậy:

| Trong ví dụ | Trong dự án |
|--------------------------|------------------------------------------------------------------|
| Cái quạt | **Lõi**: luật nghỉ phép và các bước xử lý một câu hỏi |
| Ổ cắm | **Cổng** (`ports/`): lõi khai báo "tôi cần số dư phép" |
| Nhà máy điện | **Bộ chuyển đổi** (`adapters/`): lấy số dư từ Odoo thật |
| Máy phát mini để thử quạt | **Bản giả**: trả số dư dựng sẵn cho test |

Cả kiến trúc chỉ có **một luật**: lõi không được biết thế giới bên ngoài. Trong lõi không có `import odoo`, không có `env`, không có `openai`.

## 2. Bốn tầng

```
 controllers/, models/, ir.cron          (Odoo gọi vào)
            │
            ▼
 services/bootstrap.py                   (lắp cổng với cài đặt)
            │
            ▼
 services/application/  ──►  services/domain/
    các bước xử lý              luật nghiệp vụ
            │
            ▼
 services/ports/                         (lõi cần gì)
            ▲
            │ cài đặt
 services/adapters/  ──►  Odoo ORM, OpenAI, Claude, ChromaDB
```

| Tầng | Câu hỏi để nhận ra | Ví dụ |
|--------------------|------------------------------------------|------------------------------------------|
| `domain/` | Luật này còn đúng khi không có máy tính không? | Ngày kết thúc phải sau ngày bắt đầu |
| `application/` | Đây có phải một bước trong quy trình không? | Lưu câu hỏi, phân loại, gọi công cụ, trả lời |
| `ports/` | Lõi đang cần hỏi bên ngoài điều gì? | "Cho tôi số dư phép tại ngày này" |
| `adapters/` | Có nhắc tên một công nghệ cụ thể không? | `env["hr.leave"]`, `openai`, `chromadb` |

## 3. Tôi đang viết cái này thì để ở đâu?

| Tôi đang viết | Để ở |
|------------------------------------------------|----------------------------------------------|
| Câu lệnh `env["hr.leave"]…`, `search`, `create` | `adapters/`, thường là `odoo_leave.py` |
| Công cụ cho mô hình gọi | `application/tools/` |
| Luật kiểm tra, công thức, cắt chuỗi, đổi ngày | `domain/` |
| Lệnh gọi OpenAI, Claude, ChromaDB, đọc DOCX | `adapters/` |
| Câu trả lời dự phòng, thứ tự các bước | `application/` |
| Trường, ràng buộc, record rule | `models/`, `security/` như trước |
| Endpoint mới | `controllers/`, gọi một ca sử dụng qua `bootstrap` |
| Giao diện | `static/src/` như trước |

Ticket sắp tới:

| Ticket | Người làm | Đặt ở đâu |
|------------------------------|------------|----------------------------------------------------------|
| HTA-14 Nạp DOCX | Khiêm | Model ở `models/`. Đọc DOCX ở `adapters/docx_ingestion.py` |
| HTA-15 Tách đoạn, embedding | Đô | Cắt đoạn ở `domain/chunker.py`, các bước ở `application/indexing_service.py`. ChromaDB ở `adapters/chroma_index.py`, sau cổng `KnowledgeIndex`. Mô hình embedding ở `adapters/local_embedding.py`, sau cổng `Embedder` (DEC-18) |
| HTA-16 Hỏi đáp có trích dẫn | Khiêm | `application/rag_service.py` |
| HTA-19 Số dư | Khiêm | Công cụ ở `application/tools/`. Số dư đã có sẵn `ctx.leave.balances()` |
| HTA-20 Xung đột lịch | Đô | `application/tools/leave_conflict.py`, ba phương thức mới trong `LeavePort` |
| HTA-21 Đơn của tôi | Tín | Công cụ ở `application/tools/`, thêm một phương thức vào `LeavePort` |
| HTA-23 Bản nháp, thẻ xác nhận | Đức | Công cụ ở `application/tools/`, bản nháp sau cổng `DraftStore` |
| HTA-24, 25 Gửi và rút đơn | Tín | `application/leave_service.py`. Mô hình không gọi được |
| HTA-26 Đơn chờ duyệt | Đô | `ports/approvals.py`, `adapters/odoo_approvals.py`, `application/tools/approvals.py`. Chỉ đọc; khai `direct_answer=True` vì có họ tên. HTA-27 thêm phương thức vào cổng này |
| HTA-27 Tóm tắt chatter | Khiêm | Bốn chỉ số ở `domain/approval_summary.py`, `message_post` ở `models/` |
| HTA-28 Lọc dữ liệu | Đô | `application/prompt_builder.py`. Công cụ trả tên người thì đặt dưới khóa `employee_name` để được lọc |
| HTA-64 Đồng nghiệp đang nghỉ | Đô | `application/tools/team_absences.py`, `LeavePort.team_absences()`. Cần hiện họ tên thì khai `direct_answer=True` (DEC-16) |
| HTA-29 Nhật ký | Đô | Quy tắc ở `domain/log_masking.py`, che tham số ở `application/tool_loop.py` (`mask_arguments`), chốt cuối ở `adapters/odoo_call_log.py`. Ghi lỗi thì dùng `describe_error()` ở `application/error_log.py` |

## 4. Thêm một công cụ, từng bước

Ví dụ: công cụ `get_leave_types`, trả danh sách loại phép. Mọi đoạn mã dưới đây đã chạy thử trên Odoo 19.

**Bước 1. Khai báo ở cổng: lõi cần gì.** Chỉ dùng kiểu Python thường, không dùng recordset của Odoo.

```python
# services/ports/leave.py
@dataclass(frozen=True)
class LeaveType:
    name: str
    unit: str  # "day", "half_day" hoặc "hour"

class LeavePort(ABC):
    ...
    @abstractmethod
    def leave_types(self) -> list[LeaveType]:
        """Loại phép người đang hỏi thấy được."""
```

**Bước 2. Cài đặt bằng Odoo.** Đây là nơi duy nhất viết ORM. Không `sudo()`.

```python
# services/adapters/odoo_leave.py
    def leave_types(self):
        types = self.env["hr.leave.type"].search([])
        return [LeaveType(t.name, t.request_unit) for t in types]
```

**Bước 3. Thêm bản giả cho test.**

```python
# services/tests/fakes.py, trong lớp FakeLeave
    def leave_types(self):
        return [LeaveType("Phép năm", "day")]
```

**Bước 4. Viết công cụ.** Tạo tệp mới trong `application/tools/`, không sửa tệp nào khác. Tham số đầu luôn là `ctx`.

```python
# services/application/tools/leave_types.py
from ..tool_registry import tool

@tool(name="get_leave_types",
      description="Lấy danh sách loại phép và đơn vị tính.",
      schema={"type": "object", "properties": {}})
def get_leave_types(ctx):
    types = ctx.leave.leave_types()
    return {"leave_types": [{"type": t.name, "unit": t.unit}
                            for t in types]}
```

**Bước 5. Viết hai test.** Một test Python thuần cho công cụ, một test Odoo cho phần cài đặt.

```python
# services/tests/test_leave_types.py — không cần Docker
import unittest

from ..application.tools import registry
from .fakes import fake_context

class TestLeaveTypes(unittest.TestCase):
    def test_returns_name_and_unit(self):
        data = registry.dispatch(fake_context(), "get_leave_types")
        [first] = data["leave_types"]
        self.assertEqual(first, {"type": "Phép năm", "unit": "day"})
```

Test Odoo xem mẫu ở `tests/test_leave_port.py`.

Trong `ctx` có gì:

| Gọi | Được gì |
|------------------------------------|--------------------------------------------------------|
| `ctx.session.today` | Ngày hôm nay theo múi giờ người hỏi. Không dùng `date.today()` |
| `ctx.session.user_id` | Mã người dùng đang hỏi |
| `ctx.session.has_group("...")` | Người hỏi có thuộc nhóm quyền không |
| `ctx.leave.balances(on=...)` | Số dư từng loại phép |
| `ctx.leave.duration(loại, khoảng)` | Số ngày Odoo sẽ ghi vào đơn, không tạo đơn |

## 5. Chạy test

```bash
cd hr_timeoff_assistant
# chỉ kiểm kiến trúc
python -m unittest services.tests.test_architecture
# mọi test Python thuần
python -m unittest discover -s services/tests -t .
```

Test Odoo chạy như cũ, lệnh ở `AGENTS.md` mục 9.4.

## 6. Test kiến trúc báo đỏ thì sửa thế nào

| Thông báo | Nghĩa là | Cách sửa |
|--------------------------------------|----------------------------|----------------------------------|
| `application không được import odoo` | Công cụ hoặc bước xử lý gọi thẳng Odoo | Chuyển câu lệnh sang `adapters/`, gọi qua cổng |
| `application không được dùng env` (hoặc `cr`, `sudo`) | Đang truyền `env` vào lõi | Nhận `ctx`, thêm phương thức vào cổng nếu thiếu |
| `application không được import adapters` | Lõi tự chọn cài đặt | Nhận cổng qua tham số, lắp ở `bootstrap.py` |
| `domain không được import ports` | Luật nghiệp vụ đi hỏi bên ngoài | Để `application` hỏi trước rồi truyền giá trị vào |
| `đọc dữ liệu cá nhân không được sudo()` | Adapter vượt quyền người dùng | Bỏ `sudo()`. Chỉ `odoo_call_log.py` được dùng |
| Lỗi ở `test_every_file_is_in_a_layer` | Có tệp nằm ngay trong `services/` | Chuyển vào một trong bốn thư mục |

Đừng sửa test cho xanh. Nếu thấy luật vướng thật, báo Đô kèm đoạn mã.

## 7. Nhánh đang làm dở thì sao

1. Gộp `main` mới nhất vào nhánh của mình.
2. Tệp cũ đã đổi chỗ. Tra bảng *Tên cũ và tên mới* ở SDS 2.1.4.
3. Công cụ đang nhận `env` thì đổi sang `ctx` theo mục 4.
4. Chạy test ở mục 5 rồi mới push.

## 8. Hỏi đáp

**Vì sao không gọi `env` ngay trong công cụ cho nhanh?** Vì khi đó muốn thử công cụ phải dựng Odoo, và muốn rà quyền phải đọc từng công cụ. Đi qua cổng thì thử được ngay, còn quyền chỉ cần rà ở `adapters/`.

**Vì sao `models/` và `controllers/` không nằm trong `adapters/`?** Odoo chỉ nạp chúng ở gốc module. Chúng vẫn là bộ chuyển đổi, chỉ khác chỗ để.

**Có phải viết cổng cho mọi thứ không?** Không. Chỉ viết khi lõi cần hỏi ra ngoài, và chỉ viết phương thức mà ticket đang dùng.

**Mentor hỏi "sao biết nhóm thật sự theo?"** Chỉ vào `test_architecture.py`. Ai để lõi gọi ra ngoài thì CI đỏ.
