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
        "tại ngày hôm nay, hoặc tại một ngày sắp tới khi họ hỏi số phép của năm sau. "
        "Có thể lọc theo tên loại phép (tùy chọn). "
        "Không tra được số phép của nhân viên khác."
    ),
    schema={
        "type": "object",
        "properties": {
            "leave_type_name": {
                "type": "string",
                "description": "Tên loại phép muốn lọc (ví dụ: Phép năm, Nghỉ ốm). Bỏ trống để xem tất cả.",
            },
            "on_date": {
                "type": "string", "format": "date",
                "description": "Ngày cần tra, YYYY-MM-DD. Chỉ điền khi hỏi số phép của năm sau hay của một ngày sắp "
                               "tới; hỏi cả năm thì điền ngày 01/01 của năm đó. Bỏ trống là hôm nay.",
            },
        },
        "required": [],
    },
    exact_dates=False,
    live_data=True,
)
def get_leave_balance(ctx, leave_type_name=None, on_date=None):
    today = ctx.session.today
    # Ngày đã qua thì tra hôm nay: số dư cũ không giúp gì cho việc xin nghỉ, và dễ bị đọc nhầm là số hiện tại.
    on = max(today, date.fromisoformat(on_date)) if on_date else today
    try:
        rows = _pick(ctx.leave.balances(on), leave_type_name)
        # Không có dòng nào thì phải nói vì sao. Trả danh sách rỗng, mô hình lại đoán là gõ sai tên loại phép.
        if on.year > today.year:
            explanations = _about_next_year(ctx, rows, on, leave_type_name)
        else:
            explanations = [] if rows else _why_empty(ctx, leave_type_name)
    except LeaveCalculatorError as exc:
        return {"error": exc.code, "message": ERROR_MESSAGES.get(exc.code, "")}

    result = {
        "as_of": on.isoformat(),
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


def _about_next_year(ctx, rows, on, wanted) -> list[str]:
    """Phòng Nhân sự chưa cấp phép năm mới thì phải nói rõ: số còn lại là phần của năm trước mang sang (HTA-72)."""
    if not rows:
        return [f"Hệ thống chưa có số phép nào được cấp cho năm {on.year}. Phòng Nhân sự cấp phép năm mới thì mới có "
                "con số chính xác."]
    granted = {name for name in ctx.leave.granted_types(date(on.year, 1, 1), on)}
    now = {row.leave_type: row for row in _pick(ctx.leave.balances(ctx.session.today), wanted)}
    return [
        f"Phòng Nhân sự chưa cấp {row.leave_type} của năm {on.year} trên hệ thống. {row.remaining:g} {_unit(row)} nêu "
        f"trên là phần đã cấp từ trước còn mang sang, chưa phải số phép của năm {on.year}. Nói rõ điều này."
        for row in rows
        if row.leave_type not in granted and row.leave_type in now
        and row.allocated <= now[row.leave_type].allocated]


def _from_next_year(row, next_year) -> str:
    return f"Từ {next_year:%d/%m/%Y} anh/chị có {row.remaining:g} {_unit(row)} {row.leave_type}."


def _unit(row) -> str:
    return "giờ" if row.request_unit == "hour" else "ngày"
