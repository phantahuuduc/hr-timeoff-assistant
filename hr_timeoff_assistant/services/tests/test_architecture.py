"""T-ARCH-01, T-ARCH-02: chặn vi phạm kiến trúc hexagonal (DEC-14, SDS 2.1, NFR-15). Đọc mã, không chạy mã.

Test đỏ thì đọc ``docs/design/Huong_Dan_Hexagonal.md`` mục 6: có cách sửa cho từng thông báo.
"""

import ast
import unittest
from pathlib import Path

from ..domain.tool_schema import IDENTITY_PARAMS

ROOT = Path(__file__).resolve().parents[1]  # services/
MODULE = ROOT.parent

# Tầng nào được import tầng nào. Không có trong danh sách là vi phạm.
ALLOWED = {
    "domain": {"domain"},
    "ports": {"ports", "domain"},
    "application": {"application", "ports", "domain"},
    "adapters": {"adapters", "ports", "domain"},
}
# Thư viện của thế giới bên ngoài: chỉ adapters được dùng.
OUTSIDE = {"odoo", "psycopg2", "openai", "anthropic", "chromadb", "docx", "requests", "pytz"}
# Dấu hiệu dùng ORM dù không import odoo.
ORM_NAMES = {"env", "sudo", "cr"}


def imports(path, base):
    """Trả (dòng, tên module tuyệt đối tính từ ``base``) cho mỗi lệnh import."""
    package = path.relative_to(base).parent.parts
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            prefix = package[:len(package) - node.level + 1] if node.level else ()
            stem = ".".join([*prefix, *([node.module] if node.module else [])])
            if node.module and (not node.level or stem):
                yield node.lineno, stem
            if not node.module:
                for alias in node.names:
                    yield node.lineno, ".".join([*prefix, alias.name])


def layer_files(layer):
    return [p for p in (ROOT / layer).rglob("*.py") if "tests" not in p.parts[len(ROOT.parts):]]


def violations(layer, path):
    found = []
    for line, name in imports(path, ROOT):
        top = name.split(".")[0]
        if top in ALLOWED or top in ("bootstrap", "tests"):
            if top not in ALLOWED[layer]:
                found.append(f"{path.relative_to(MODULE)}:{line} {layer} không được import {top}")
        elif layer != "adapters" and top in OUTSIDE:
            found.append(f"{path.relative_to(MODULE)}:{line} {layer} không được import {top}")
    if layer != "adapters":
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else None
            if name in ORM_NAMES:
                found.append(f"{path.relative_to(MODULE)}:{node.lineno} {layer} không được dùng {name}")
    return found


class TestArchitecture(unittest.TestCase):
    def test_every_file_is_in_a_layer(self):
        self.assertEqual({p.name for p in ROOT.glob("*.py")}, {"__init__.py", "bootstrap.py"})

    def test_dependencies_point_inwards(self):
        for layer in ALLOWED:
            files = layer_files(layer)
            self.assertTrue(files, layer)
            for path in files:
                with self.subTest(path=path.name):
                    self.assertEqual(violations(layer, path), [])

    def test_odoo_entry_points_only_reach_the_core_through_the_front_door(self):
        # controllers và models là bộ chuyển đổi do Odoo bắt đặt ở gốc module. Chúng gọi lõi qua
        # bootstrap, không tự lắp adapter. Ngoại lệ duy nhất: llm_factory, vì controller đọc
        # cấu hình AI rồi mới chọn lớp cài đặt.
        doors = {
            "controllers": ("services.application", "services.bootstrap", "services.adapters.llm_factory"),
            "models": ("services.domain", "services.bootstrap"),
        }
        for folder, allowed in doors.items():
            for path in (MODULE / folder).glob("*.py"):
                for line, name in imports(path, MODULE):
                    if name.split(".")[0] == "services" and name != "services":
                        self.assertTrue(name.startswith(allowed), f"{folder}/{path.name}:{line} {name}")


class TestSafetyRules(unittest.TestCase):
    """Bốn nguyên tắc bất biến (AGENTS.md mục 1) giữ ở đúng tầng có thể phá chúng."""

    def names(self, path):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute):
                yield node.lineno, node.attr
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield node.lineno, node.value

    def test_only_the_call_log_uses_sudo(self):
        # Không nhóm nào có quyền create trên nhật ký, nên ghi nhật ký là chỗ duy nhất cần sudo (SDS 8.1).
        for path in layer_files("adapters"):
            if path.name != "odoo_call_log.py":
                for line, name in self.names(path):
                    self.assertNotEqual(name, "sudo", f"{path.name}:{line} đọc dữ liệu cá nhân không được sudo()")

    def test_nothing_approves_or_refuses(self):  # BR-01
        for layer in ALLOWED:
            for path in layer_files(layer):
                for line, name in self.names(path):
                    self.assertNotIn(name, {"action_approve", "action_refuse", "_action_validate"},
                                     f"{path.name}:{line}")

    def test_errors_are_logged_without_their_message(self):  # BR-11
        # Câu báo lỗi của Odoo và PostgreSQL có thể chứa họ tên, câu hỏi: ghi bằng describe_error().
        for path in [*layer_files("application"), *(MODULE / "controllers").glob("*.py")]:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call):
                    where = f"{path.name}:{node.lineno} dùng describe_error(exc), xem SDS 8.2.2"
                    self.assertNotEqual(getattr(node.func, "attr", None), "exception", where)
                    self.assertNotIn("exc_info", {k.arg for k in node.keywords}, where)

    def test_ports_cannot_ask_about_someone_else(self):  # BR-03
        for path in layer_files("ports"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.FunctionDef):
                    params = {a.arg for a in node.args.args + node.args.kwonlyargs}
                    self.assertFalse(params & IDENTITY_PARAMS, f"{path.name}:{node.lineno} {node.name}")
