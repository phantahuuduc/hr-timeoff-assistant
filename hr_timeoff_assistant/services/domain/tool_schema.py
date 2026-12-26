"""Kiểm tra tên và tham số công cụ. Python thuần, không cần biết công cụ làm gì (HTA-18, SDS 5.4.1)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")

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
            problem = value_problem(properties[key], value)
            if problem:
                errors.append(f"{key} {problem}")
    return errors


def value_problem(prop: dict, value: Any) -> str | None:
    """Giá trị sai ở đâu so với khai báo của tham số; None khi hợp lệ."""
    kind = prop["type"]
    if kind == "array":
        if not isinstance(value, list):
            return "phải là danh sách"
        return next((p for p in (value_problem(prop["items"], item) for item in value) if p), None)
    # bool là lớp con của int trong Python nên phải loại riêng.
    python_type = {"string": str, "integer": int, "number": (int, float), "boolean": bool}[kind]
    if not isinstance(value, python_type) or (kind != "boolean" and isinstance(value, bool)):
        return f"phải có kiểu {kind}"
    if "enum" in prop and value not in prop["enum"]:
        return f"phải là một trong {prop['enum']}"
    if prop.get("format") == "date" and not is_iso_date(value):
        return "phải là ngày có thật, dạng YYYY-MM-DD"
    if kind == "string" and not prop.get("minLength", 0) <= len(value) <= prop.get("maxLength", len(value)):
        return "có độ dài không hợp lệ"
    if kind in ("integer", "number") and not prop.get("minimum", value) <= value <= prop.get("maximum", value):
        return "nằm ngoài khoảng cho phép"
    return None


def is_iso_date(value: str) -> bool:
    if not _ISO_DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True
