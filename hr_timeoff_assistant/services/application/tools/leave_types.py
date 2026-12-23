"""Công cụ get_leave_types: các loại nghỉ phép người hỏi được dùng (HTA-63, SDS 5.4.2).

Truy vết: HTA-63 → REQ-FUNC-02 (F-07) → SDS 5.4.1, 5.4.2 → T-FUNC-14.

Công cụ chỉ hỏi cổng ``ctx.leave`` (DEC-14). Câu ``search`` trên ``hr.leave.type``, lọc như ô chọn
loại phép trên form đơn nghỉ của Odoo 19, nằm ở ``adapters/odoo_leave.py`` (``leave_types``).
"""

from ...domain.leave_request import LeaveCalculatorError
from ..tool_registry import tool

# Nhãn tiếng Việt cho ``hr.leave.type.request_unit`` (Odoo 19: day, half_day, hour).
UNIT_LABELS = {"day": "ngày", "half_day": "nửa ngày", "hour": "giờ"}


@tool(
    name="get_leave_types",
    description=(
        "Liệt kê các loại nghỉ phép mà chính người đang hỏi được dùng để lập đơn, "
        "kèm đơn vị tính (ngày, nửa ngày, giờ) và việc có cần được cấp phép trước hay không. "
        "Không trả số ngày còn lại; muốn biết số dư thì dùng get_leave_balance."
    ),
    schema={"type": "object", "properties": {}, "required": []},
)
def get_leave_types(ctx):
    try:
        leave_types = ctx.leave.leave_types()
    except LeaveCalculatorError as exc:
        return {"error": exc.code}
    return {"leave_types": [{
        "name": lt.name,
        "unit": UNIT_LABELS.get(lt.request_unit, lt.request_unit),
        "requires_allocation": lt.requires_allocation,
    } for lt in leave_types]}
