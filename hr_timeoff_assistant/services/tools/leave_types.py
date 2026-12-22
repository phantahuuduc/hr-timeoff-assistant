"""Công cụ get_leave_types: các loại nghỉ phép người hỏi được dùng (HTA-63, SDS 5.4.2).

Truy vết: HTA-63 → REQ-FUNC-02 (F-07) → SDS 5.4.1, 5.4.2 → T-FUNC-14.

Lọc đúng như ô chọn loại phép trên form đơn nghỉ của Odoo 19 (``hr_leave.py``, trường
``holiday_status_id``): loại không cần cấp phép, hoặc loại đang có phân bổ còn hiệu lực cho chính
nhân viên này (``has_valid_allocation``, tính trong năm hiện tại). Chạy bằng ``env`` người hỏi,
không ``sudo()``: record rule đa công ty của ``hr.leave.type`` vẫn áp dụng.
"""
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
def get_leave_types(env):
    employee = env.user.employee_id
    if not employee:
        return {"error": "NO_EMPLOYEE"}
    # employee_id trong context: has_valid_allocation tính theo phân bổ của chính nhân viên này.
    leave_types = env["hr.leave.type"].with_context(employee_id=employee.id).search([
        "|", ("requires_allocation", "=", False), ("has_valid_allocation", "=", True),
    ])
    # Record rule lọc theo các công ty đang chọn, không theo công ty của nhân viên (xem HTA-54).
    leave_types = leave_types.filtered(lambda lt: not lt.company_id or lt.company_id == employee.company_id)
    return {"leave_types": [{
        "name": lt.name,
        "unit": UNIT_LABELS.get(lt.request_unit, lt.request_unit),
        "requires_allocation": lt.requires_allocation,
    } for lt in leave_types]}
