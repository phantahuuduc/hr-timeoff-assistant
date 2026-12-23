"""Hợp đồng giữa chatbot (LLM) và rule tính phép.

Nguyên tắc (slide D3 trang 13, 16, 17):
- LLM KHÔNG tự đếm ngày, KHÔNG tự nhớ ngày lễ. LLM chỉ trích ngày từ câu nói của
  người dùng rồi gọi tool; code Python tính và trả kết quả có cấu trúc.
- Dữ liệu nhân viên (ngày vào làm, phép đã dùng) do server lấy theo env.user,
  không bao giờ nhận từ tham số mà LLM sinh ra.
- Tham số LLM sinh ra là dữ liệu không tin cậy: kiểm tra kỹ trước khi dùng.

Module trung lập nhà cung cấp: khai báo tool một lần, có hàm đổi sang định dạng
OpenAI và Anthropic (Claude).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from .leave_policy import (
    MAX_REQUEST_DAYS,
    AccrualPolicy,
    EmployeeLeaveContext,
    evaluate_leave_request,
)
from .vn_holidays import HolidayPolicy, holiday_calendar

TOOL_CALCULATE = "calculate_leave_days"
TOOL_HOLIDAYS = "list_public_holidays"

# --- Đoạn rule chèn vào system prompt ---------------------------------------
LEAVE_RULES_SYSTEM_PROMPT = """\
QUY TẮC TÍNH NGÀY NGHỈ PHÉP (bắt buộc tuân thủ):
1. Mỗi tháng làm việc đủ, nhân viên được cộng 1 ngày phép năm, tối đa 12 ngày/năm.
   Phép chưa dùng được cộng dồn trong năm.
2. Chỉ NGÀY LÀM VIỆC trong đơn nghỉ mới bị trừ phép năm.
   KHÔNG trừ phép: ngày lễ, Tết hưởng nguyên lương theo luật; ngày nghỉ bù
   (khi ngày lễ trùng ngày nghỉ hằng tuần); ngày công ty cho nghỉ; ngày nghỉ hằng tuần.
3. Bạn KHÔNG được tự đếm ngày, tự cộng trừ số dư hay tự nhớ ngày lễ.
   - Khi người dùng hỏi nghỉ từ ngày nào đến ngày nào, tốn bao nhiêu phép, còn bao
     nhiêu phép sau khi nghỉ: gọi công cụ calculate_leave_days.
   - Khi người dùng hỏi năm nay/năm sau có những ngày lễ nào, Tết nghỉ ngày nào:
     gọi công cụ list_public_holidays.
4. Ngày tháng truyền cho công cụ theo định dạng YYYY-MM-DD. Nếu người dùng không
   nói năm, dùng năm gần nhất trong tương lai so với hôm nay ({today}).
   Nếu câu nói mơ hồ (thiếu ngày bắt đầu hoặc kết thúc) thì hỏi lại, không đoán.
5. Khi trả lời, nêu rõ: tổng số ngày nghỉ, số ngày bị trừ phép, những ngày không bị
   trừ và lý do (tên ngày lễ hoặc nghỉ bù), số phép còn lại trước và sau đơn, và
   mọi cảnh báo công cụ trả về. Dùng đúng con số công cụ trả về.
6. Công cụ chỉ tính toán, KHÔNG tạo đơn. Muốn tạo đơn phải qua bước xác nhận riêng.
"""


def build_system_prompt_rules(today: date) -> str:
    return LEAVE_RULES_SYSTEM_PROMPT.format(today=today.isoformat())


# --- Khai báo tool (trung lập nhà cung cấp) ---------------------------------
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": TOOL_CALCULATE,
        "description": (
            "Tính một khoảng nghỉ phép năm của chính người đang hỏi: số ngày bị trừ "
            "phép (chỉ ngày làm việc), các ngày lễ/nghỉ bù không bị trừ, số phép còn "
            "lại trước và sau khi nghỉ. Chỉ tính toán, không tạo đơn."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "date_from": {
                    "type": "string",
                    "description": "Ngày bắt đầu nghỉ, định dạng YYYY-MM-DD.",
                },
                "date_to": {
                    "type": "string",
                    "description": "Ngày kết thúc nghỉ (tính cả ngày này), định dạng YYYY-MM-DD.",
                },
            },
            "required": ["date_from", "date_to"],
            "additionalProperties": False,
        },
    },
    {
        "name": TOOL_HOLIDAYS,
        "description": (
            "Liệt kê các ngày nghỉ lễ, Tết hưởng nguyên lương tại Việt Nam trong một "
            "năm, gồm cả ngày nghỉ bù và ngày công ty cho nghỉ. Các ngày này không bị "
            "trừ vào phép năm."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "year": {"type": "integer", "description": "Năm dương lịch, ví dụ 2027."},
            },
            "required": ["year"],
            "additionalProperties": False,
        },
    },
]


def tools_for_openai() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in TOOL_DEFINITIONS
    ]


def tools_for_anthropic() -> list[dict[str, Any]]:
    return [
        {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
        for t in TOOL_DEFINITIONS
    ]


# --- Thực thi tool ----------------------------------------------------------
class ToolArgumentError(ValueError):
    """Tham số do LLM sinh ra không hợp lệ; trả mã lỗi để LLM hỏi lại người dùng."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _parse_date(value: Any, field_name: str) -> date:
    if not isinstance(value, str):
        raise ToolArgumentError("INVALID_DATE", f"{field_name} phải là chuỗi YYYY-MM-DD")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ToolArgumentError("INVALID_DATE", f"{field_name} không đúng định dạng YYYY-MM-DD") from exc


def _check_keys(args: dict, allowed: set[str]) -> None:
    extra = set(args) - allowed
    if extra:
        raise ToolArgumentError("UNEXPECTED_ARGUMENT", f"Tham số không được phép: {sorted(extra)}")


def run_tool(
    name: str,
    args: dict[str, Any],
    *,
    employee: EmployeeLeaveContext | None,
    today: date,
    holiday_policy: HolidayPolicy | None = None,
    accrual_policy: AccrualPolicy | None = None,
) -> dict[str, Any]:
    """Chạy tool theo tên. Luôn trả dict, không ném lỗi ra ngoài cho tầng chat.

    `employee` do server cung cấp (từ env.user); None nghĩa là tài khoản chưa gắn
    hồ sơ nhân viên.
    """
    if not isinstance(args, dict):
        return {"ok": False, "error": "INVALID_ARGUMENTS", "message": "Tham số phải là object"}
    try:
        if name == TOOL_CALCULATE:
            _check_keys(args, {"date_from", "date_to"})
            if employee is None:
                return {
                    "ok": False,
                    "error": "NO_EMPLOYEE",
                    "message": "Tài khoản chưa gắn hồ sơ nhân viên, cần liên hệ HR.",
                }
            date_from = _parse_date(args.get("date_from"), "date_from")
            date_to = _parse_date(args.get("date_to"), "date_to")
            if date_to < date_from:
                raise ToolArgumentError("DATE_ORDER", "Ngày kết thúc trước ngày bắt đầu")
            if (date_to - date_from).days + 1 > MAX_REQUEST_DAYS:
                raise ToolArgumentError("RANGE_TOO_LONG", f"Khoảng nghỉ dài quá {MAX_REQUEST_DAYS} ngày")
            result = evaluate_leave_request(
                date_from, date_to, employee, today, holiday_policy, accrual_policy
            )
            return {"ok": True, "result": result.to_dict()}

        if name == TOOL_HOLIDAYS:
            _check_keys(args, {"year"})
            year = args.get("year")
            if isinstance(year, bool) or not isinstance(year, int) or not 2021 <= year <= 2100:
                raise ToolArgumentError("INVALID_YEAR", "year phải là số nguyên từ 2021 đến 2100")
            days = holiday_calendar(year, holiday_policy)
            return {
                "ok": True,
                "result": {
                    "year": year,
                    "total_days_off": len(days),
                    "days": [d.to_dict() for d in days],
                },
            }

        return {"ok": False, "error": "UNKNOWN_TOOL", "message": f"Không có công cụ {name}"}
    except ToolArgumentError as exc:
        return {"ok": False, "error": exc.code, "message": str(exc)}
