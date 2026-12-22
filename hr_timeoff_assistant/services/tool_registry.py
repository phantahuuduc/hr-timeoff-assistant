"""HTA-18: sổ đăng ký công cụ (SDS 5.4.1, 5.4.2).

Truy vết: HTA-18 → REQ-FUNC-01 (F-04) → SDS 5.4 → T-FUNC-09, T-FUNC-13.

Thêm một công cụ là thêm một hàm có decorator trong ``services/tools/``, không sửa lớp điều phối::

    from ..tool_registry import tool

    @tool(name="get_leave_balance", description="Lấy số ngày phép còn lại của chính người hỏi.",
          schema={"type": "object", "properties": {"leave_type_name": {"type": "string"}}})
    def get_leave_balance(env, leave_type_name=None):
        return {"balances": [...]}

Hợp đồng của hàm công cụ:

- tham số đầu là ``env`` của người đang đăng nhập; không ``sudo()``;
- trả về dict. Gặp lỗi nghiệp vụ thì trả ``{"error": "MÃ_LỖI", "message": "câu tiếng Việt"}``
  (``message`` bỏ trống được nếu mã đã có câu sẵn trong ``tool_loop.ERROR_REPLIES``);
- công cụ ``requires_confirmation`` trả ``{"pending_action": {"kind": ..., ...}, "answer": "..."}``
  theo SDS 7.4. Không cần xác nhận nữa (ví dụ đơn đã duyệt) thì trả dict thường.

Tệp này không ``import odoo``: ``env`` được truyền vào, nên phần kiểm tra tham số và quyền
test được không cần Docker. Đầu ra của mô hình là dữ liệu không tin cậy, vì vậy tên công cụ,
tham số và quyền đều kiểm lại ở đây, kể cả khi đã khai báo đúng cho mô hình.
"""

from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable

_logger = logging.getLogger(__name__)

NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")
PENDING_KINDS = ("create_leave", "withdraw_leave")  # SDS 7.4

# SDS 5.4.1: công cụ chỉ làm việc trên người đang hỏi, nên không được có tham số chỉ người khác.
IDENTITY_PARAMS = frozenset({"employee_id", "employee_ids", "employee_name", "user_id", "user_ids", "uid", "login"})

# Tập con của JSON Schema được hỗ trợ. Dùng từ khóa ngoài tập này thì hỏng ngay lúc đăng ký,
# để không có ràng buộc nào được khai báo mà âm thầm không kiểm tra.
OBJECT_KEYS = {"type", "properties", "required", "additionalProperties"}
PROPERTY_KEYS = {
    "string": {"enum", "format", "minLength", "maxLength"},
    "integer": {"enum", "minimum", "maximum"},
    "number": {"enum", "minimum", "maximum"},
    "boolean": set(),
    "array": {"items"},
}
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

# Lỗi tuần tự hóa, khóa chết, không lấy được khóa: Odoo tự chạy lại cả yêu cầu, không được nuốt.
RETRYABLE_PGCODES = ("40001", "40P01", "55P03")


class ToolError(Exception):
    """Lời gọi công cụ không cho kết quả. ``code`` theo SDS phụ lục A.

    ``message``: câu tiếng Việt cho người dùng, có thể rỗng. ``detail``: mô tả gửi lại cho mô hình."""

    def __init__(self, code: str, message: str = "", detail: str = ""):
        self.code = code
        self.message = message
        self.detail = detail
        super().__init__(code)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict
    fn: Callable[..., dict]
    requires_confirmation: bool = False
    writes_data: bool = False
    group: str | None = None  # xmlid nhóm quyền; None là mọi nhân viên
    expose_to_model: bool = True
    # Đối chiếu ngày mô hình chọn với ngày trong câu hỏi (ToolLoop._date_question). Công cụ chỉ
    # tra cứu theo khoảng ngày (ngày lễ, lịch vắng) tắt đi: "tuần sau", "tháng sau" là cách hỏi
    # bình thường, mô hình tự chọn khoảng rộng hơn cũng không sai, hỏi lại chỉ gây phiền (HTA-63).
    check_dates: bool = True

    @property
    def properties(self) -> dict:
        return self.schema.get("properties", {})

    @property
    def required(self) -> list[str]:
        return self.schema.get("required", [])


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    # --- khai báo ----------------------------------------------------------

    def tool(self, name: str, description: str, schema: dict, *, requires_confirmation: bool = False,
             writes_data: bool = False, group: str | None = None, expose_to_model: bool = True,
             check_dates: bool = True):
        """Decorator đăng ký. Khai báo sai thì ném ``ValueError`` ngay khi nạp module."""
        def decorator(fn):
            spec = ToolSpec(name, (description or "").strip(), copy.deepcopy(schema), fn,
                            requires_confirmation, writes_data, group, expose_to_model, check_dates)
            self._check_spec(spec)
            self._tools[name] = spec
            return fn
        return decorator

    def _check_spec(self, spec: ToolSpec) -> None:
        if not NAME_PATTERN.fullmatch(spec.name or ""):
            raise ValueError(f"Tên công cụ không hợp lệ: {spec.name!r}")
        if spec.name in self._tools:
            raise ValueError(f"Công cụ {spec.name} đã được đăng ký.")
        if not spec.description:
            raise ValueError(f"Công cụ {spec.name} thiếu mô tả.")
        # BR-02: mô hình không được tự ghi dữ liệu khi người dùng chưa bấm xác nhận.
        if spec.writes_data and spec.expose_to_model and not spec.requires_confirmation:
            raise ValueError(f"Công cụ {spec.name} ghi dữ liệu thì phải có requires_confirmation.")
        # Ngày của đơn nghỉ phải khớp đúng ý người dùng; chỉ công cụ đọc mới được bỏ bước đối chiếu.
        if not spec.check_dates and (spec.writes_data or spec.requires_confirmation):
            raise ValueError(f"Công cụ {spec.name} lập hoặc ghi đơn thì không được tắt check_dates.")
        check_schema(spec.name, spec.schema)

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def declarations(self, env) -> list[dict]:
        """Danh sách gửi cho mô hình, chỉ gồm công cụ người gọi được dùng.

        Dạng trung lập ``{name, description, parameters}``; lớp con của ``LlmClient`` tự đổi sang
        khuôn của nhà cung cấp."""
        return [{
            "name": spec.name,
            "description": spec.description,
            "parameters": {
                "type": "object",
                "properties": copy.deepcopy(spec.properties),
                "required": list(spec.required),
                "additionalProperties": False,
            },
        } for spec in self._tools.values() if spec.expose_to_model and _allowed(env, spec)]

    # --- thực thi ------------------------------------------------------------

    def dispatch(self, env, name: str, arguments: dict | None = None, *, from_model: bool = True) -> dict:
        """Kiểm tra rồi chạy công cụ. Trả dict kết quả hoặc ném ``ToolError``.

        ``from_model=False`` chỉ dành cho endpoint chạy sau khi người dùng đã bấm nút
        (``chat/confirm`` gọi ``submit_leave_request``)."""
        spec, clean = self.prepare(env, name, arguments, from_model=from_model)
        return self.execute(env, spec, clean)

    def prepare(self, env, name: str, arguments: dict | None = None, *,
                from_model: bool = True) -> tuple[ToolSpec, dict]:
        """Tên → tham số → quyền, đúng thứ tự SDS 5.4.3. Chưa chạy gì."""
        spec = self._tools.get(name)
        if spec is None or (from_model and not spec.expose_to_model):
            raise ToolError("TOOL_NOT_ALLOWED")
        # Mô hình hay điền null cho tham số không bắt buộc: coi như không truyền.
        clean = {k: v for k, v in (arguments or {}).items() if v is not None or k in spec.required}
        errors = validate_arguments(spec.schema, clean)
        if errors:
            raise ToolError("INVALID_ARGUMENTS", detail="; ".join(errors))
        if not _allowed(env, spec):
            raise ToolError("TOOL_NOT_ALLOWED", "Tài khoản của anh/chị không có quyền dùng chức năng này.")
        return spec, clean

    def execute(self, env, spec: ToolSpec, arguments: dict) -> dict:
        try:
            # savepoint: lỗi SQL trong công cụ không được làm hỏng giao dịch đang lưu tin nhắn.
            with env.cr.savepoint():
                data = spec.fn(env, **arguments)
                _check_result(spec, data)
        except Exception as exc:
            if getattr(exc, "pgcode", None) in RETRYABLE_PGCODES:
                raise
            _logger.exception("Công cụ %s lỗi", spec.name)
            raise ToolError("TOOL_FAILED") from exc
        if data.get("error"):
            raise ToolError(str(data["error"]), str(data.get("message") or ""))
        return data


def _allowed(env, spec: ToolSpec) -> bool:
    return not spec.group or env.user.has_group(spec.group)


def _check_result(spec: ToolSpec, data: Any) -> None:
    if not isinstance(data, dict):
        raise TypeError(f"{spec.name} phải trả dict.")
    pending = data.get("pending_action")
    if pending is None:
        return
    if not spec.requires_confirmation:
        raise TypeError(f"{spec.name} trả pending_action nhưng không khai requires_confirmation.")
    if not isinstance(pending, dict) or pending.get("kind") not in PENDING_KINDS:
        raise TypeError(f"{spec.name}: pending_action.kind phải là một trong {PENDING_KINDS}.")


# ------------------------------------------------------------------ JSON Schema


def check_schema(name: str, schema: dict) -> None:
    """Lược đồ khai báo phải nằm trong tập con được hỗ trợ."""
    if not isinstance(schema, dict) or schema.get("type") != "object" or set(schema) - OBJECT_KEYS:
        raise ValueError(f"{name}: lược đồ phải là object, chỉ dùng {sorted(OBJECT_KEYS)}.")
    properties = schema.get("properties", {})
    unknown = set(schema.get("required", [])) - set(properties)
    if unknown:
        raise ValueError(f"{name}: required nhắc tới tham số không khai báo {sorted(unknown)}.")
    if IDENTITY_PARAMS & set(properties):
        raise ValueError(f"{name}: không nhận tham số chỉ định người khác {sorted(IDENTITY_PARAMS & set(properties))}.")
    for key, prop in properties.items():
        _check_property(f"{name}.{key}", prop)


def _check_property(path: str, prop: dict) -> None:
    kind = prop.get("type")
    if kind not in PROPERTY_KEYS:
        raise ValueError(f"{path}: kiểu {kind!r} chưa hỗ trợ.")
    extra = set(prop) - {"type", "description"} - PROPERTY_KEYS[kind]
    if extra:
        raise ValueError(f"{path}: từ khóa {sorted(extra)} chưa hỗ trợ cho kiểu {kind}.")
    if prop.get("format", "date") != "date":
        raise ValueError(f"{path}: format chỉ hỗ trợ 'date'.")
    if kind == "array":
        _check_property(f"{path}[]", prop.get("items", {}))


def validate_arguments(schema: dict, arguments: dict) -> list[str]:
    """Danh sách lỗi, rỗng khi hợp lệ. Tham số lạ luôn bị coi là lỗi."""
    properties = schema.get("properties", {})
    errors = [f"thiếu tham số {key}" for key in schema.get("required", []) if key not in arguments]
    for key, value in arguments.items():
        if key not in properties:
            errors.append(f"không có tham số {key}")
        else:
            problem = _value_problem(properties[key], value)
            if problem:
                errors.append(f"{key} {problem}")
    return errors


def _value_problem(prop: dict, value: Any) -> str | None:
    kind = prop["type"]
    if kind == "array":
        if not isinstance(value, list):
            return "phải là danh sách"
        return next((p for p in (_value_problem(prop["items"], item) for item in value) if p), None)
    # bool là lớp con của int trong Python nên phải loại riêng.
    python_type = {"string": str, "integer": int, "number": (int, float), "boolean": bool}[kind]
    if not isinstance(value, python_type) or (kind != "boolean" and isinstance(value, bool)):
        return f"phải có kiểu {kind}"
    if "enum" in prop and value not in prop["enum"]:
        return f"phải là một trong {prop['enum']}"
    if prop.get("format") == "date" and not _is_iso_date(value):
        return "phải là ngày có thật, dạng YYYY-MM-DD"
    if kind == "string" and not prop.get("minLength", 0) <= len(value) <= prop.get("maxLength", len(value)):
        return "có độ dài không hợp lệ"
    if kind in ("integer", "number") and not prop.get("minimum", value) <= value <= prop.get("maximum", value):
        return "nằm ngoài khoảng cho phép"
    return None


def _is_iso_date(value: str) -> bool:
    if not _ISO_DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


# Sổ dùng chung của module. Test tạo ToolRegistry() riêng để không lẫn với công cụ thật.
registry = ToolRegistry()
tool = registry.tool
