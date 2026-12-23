"""Các công cụ nghiệp vụ mà mô hình được gọi (SDS 5.4.2).

Mỗi tệp ``.py`` trong thư mục này được nạp tự động, nên thêm công cụ là thêm tệp, không sửa
tệp này. Nhờ vậy hai người thêm công cụ ở hai nhánh không xung đột khi merge.

Công cụ chỉ nói chuyện với các cổng trong ``ToolContext``, không ``import odoo`` và không nhận
``env`` (DEC-14). Cần dữ liệu mới từ Odoo thì thêm phương thức vào cổng và cài đặt ở ``adapters/``.
"""
import pkgutil
from importlib import import_module

from ..tool_registry import registry

for _module in pkgutil.iter_modules(__path__):
    import_module(f"{__name__}.{_module.name}")
