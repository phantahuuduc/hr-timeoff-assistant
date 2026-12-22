"""Các công cụ nghiệp vụ mà mô hình được gọi (SDS 5.4.2).

Mỗi tệp ``.py`` trong thư mục này được nạp tự động, nên thêm công cụ là thêm tệp, không sửa
tệp này. Nhờ vậy hai người thêm công cụ ở hai nhánh không xung đột khi merge.

Công cụ dùng ORM và có thể ``import odoo``: test Python thuần không import gói này.
"""
import pkgutil
from importlib import import_module

from ..tool_registry import registry

for _module in pkgutil.iter_modules(__path__):
    import_module(f"{__name__}.{_module.name}")
