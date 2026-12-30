"""Công cụ get_leave_balance: tra số dư phép của chính người đang hỏi (HTA-19, SDS 5.4.2).

Truy vết: HTA-19 → REQ-FUNC-02, REQ-SEC-01, DEC-07, NFR-05 → SDS 5.4.1, 5.4.2 → T-FUNC-01, T-SEC-03.

Công cụ chỉ hỏi cổng ``ctx.leave`` (DEC-14). Lời gọi ``hr.leave.type.get_allocation_data`` bằng
``env`` của chính người hỏi (không ``sudo()``, không nhận ``employee_id`` hay ``user_id``) nằm ở
``adapters/odoo_leave.py`` (``balances``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ...domain.leave_request import ERROR_MESSAGES, LeaveCalculatorError, match_leave_type
from ...ports.leave import LeaveBalance
from ..tool_registry import tool

ASK_HR = "Anh/chị liên hệ phòng Nhân sự để được cấp phép."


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
    today = ctx.session.today
    try:
        rows = _pick(ctx.leave.balances(today), leave_type_name)
        # Không có dòng nào thì phải nói vì sao. Trả danh sách rỗng, mô hình lại đoán là gõ sai tên loại phép.
        explanations = [] if rows else _why_empty(ctx, leave_type_name)
    except LeaveCalculatorError as exc:
        return {"error": exc.code, "message": ERROR_MESSAGES.get(exc.code, "")}

    result = {
        "as_of": today.isoformat(),
        "balances": [
            {
                "name": row.leave_type,
                "allocated": row.allocated,
                "taken": row.taken,
                "pending": row.pending,
                "remaining": row.remaining,
                "unit": _unit(row),
            }
            for row in rows
        ],
    }
    if explanations:
        result["explanations"] = explanations
    return result


def _pick(rows, wanted):
    """Lọc theo tên người dùng gọi: "phép năm" cũng là "Paid Time Off" (HTA-85), "phép" khớp nhiều loại thì lấy cả."""
    query = (wanted or "").strip()
    if not query:
        return rows
    named = [_Row(row.leave_type, row) for row in rows]
    found = match_leave_type(query, named)
    return [found.row] if found else [row for row in rows if query.casefold() in row.leave_type.casefold()]


@dataclass(frozen=True)
class _Row:
    name: str
    row: LeaveBalance


def _why_empty(ctx, wanted) -> list[str]:
    today = ctx.session.today
    usable = ctx.leave.leave_types(today, today)
    free = [t for t in usable if not t.requires_allocation]
    next_year = date(today.year + 1, 1, 1)
    if not wanted:
        # Không kể tên các loại chưa được cấp: danh sách dài và có thể có loại dành riêng cho người khác.
        lines = ["Hôm nay anh/chị chưa được cấp số ngày phép nào đang hiệu lực."]
        lines += [_from_next_year(row, next_year) for row in ctx.leave.balances(next_year)]
        if len(lines) == 1:
            lines.append(ASK_HR)
        if free:
            lines.append(f"Loại không cần cấp phép trước: {', '.join(t.name for t in free)}.")
        return lines
    match = match_leave_type(wanted, free)
    if match:
        return [f"{match.name} không quản lý bằng số dư nên không có số ngày còn lại. Số ngày được nghỉ theo quy "
                "chế của công ty; anh/chị có thể hỏi tôi về quy chế."]
    match = match_leave_type(wanted, ctx.leave.ungranted_types(today, today))
    if match is None:
        names = ", ".join(t.name for t in usable)
        return [f"Không có loại phép nào tên như vậy. Loại đang dùng được: {names}."] if names else []
    later = [_from_next_year(row, next_year) for row in ctx.leave.balances(next_year) if row.leave_type == match.name]
    return [f"Hôm nay anh/chị chưa có số ngày {match.name} nào đang hiệu lực.", *(later or [ASK_HR])]


def _from_next_year(row, next_year) -> str:
    return f"Từ {next_year:%d/%m/%Y} anh/chị có {row.remaining:g} {_unit(row)} {row.leave_type}."


def _unit(row) -> str:
    return "giờ" if row.request_unit == "hour" else "ngày"
