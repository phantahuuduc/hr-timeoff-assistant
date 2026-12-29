"""Công cụ get_leave_balance: tra số dư phép của chính người đang hỏi (HTA-19, SDS 5.4.2).

Truy vết: HTA-19 → REQ-FUNC-02, REQ-SEC-01, DEC-07, NFR-05 → SDS 5.4.1, 5.4.2 → T-FUNC-01, T-SEC-03.

Công cụ chỉ hỏi cổng ``ctx.leave`` (DEC-14). Lời gọi ``hr.leave.type.get_allocation_data`` bằng
``env`` của chính người hỏi (không ``sudo()``, không nhận ``employee_id`` hay ``user_id``) nằm ở
``adapters/odoo_leave.py`` (``balances``).
"""

from __future__ import annotations

from ...domain.leave_request import ERROR_MESSAGES, LeaveCalculatorError
from ..tool_registry import tool


@tool(
    name="get_leave_balance",
    description=(
        "Tra cứu số dư phép (đã cấp, đã dùng, đang chờ duyệt, còn lại) của chính người đang hỏi "
        "tại ngày hôm nay. Có thể lọc theo tên loại phép (tùy chọn). "
        "Không tra được số phép của nhân viên khác."
    ),
    schema={
        "type": "object",
        "properties": {
            "leave_type_name": {
                "type": "string",
                "description": "Tên loại phép muốn lọc (ví dụ: Phép năm, Nghỉ ốm). Bỏ trống để xem tất cả.",
            },
        },
        "required": [],
    },
    live_data=True,
)
def get_leave_balance(ctx, leave_type_name=None):
    try:
        rows = ctx.leave.balances(ctx.session.today)
    except LeaveCalculatorError as exc:
        return {"error": exc.code, "message": ERROR_MESSAGES.get(exc.code, "")}

    query = (leave_type_name or "").strip().casefold()
    if query:
        rows = [row for row in rows if query in (row.leave_type or "").casefold()]

    return {
        "as_of": ctx.session.today.isoformat(),
        "balances": [
            {
                "name": row.leave_type,
                "allocated": row.allocated,
                "taken": row.taken,
                "pending": row.pending,
                "remaining": row.remaining,
                "unit": "giờ" if row.request_unit == "hour" else "ngày",
            }
            for row in rows
        ],
    }
