"""Cổng: ghi đơn nghỉ của chính người đang bấm nút (HTA-24, HTA-25, SDS 2.1.2, 2.4; BR-02).

Tách khỏi ``LeavePort`` và không đưa vào ``ToolContext``: công cụ, tức là mô hình, không có đường nào chạm
tới lệnh ghi. Chỉ ``LeaveRequestService`` dùng cổng này.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .drafts import StoredDraft


@dataclass(frozen=True)
class CreatedLeave:
    id: int
    state: str  # "confirm"; loại phép không cần duyệt thì Odoo chuyển ngay sang "validate"
    url: str  # đường dẫn nội bộ mở form đơn


class LeaveRefused(Exception):
    """Hệ thống nghỉ phép không nhận đơn, hoặc không cho rút. Không mang câu báo lỗi gốc: câu đó có thể chứa họ tên và
    theo ngôn ngữ của người dùng, nên lõi tự xác định nguyên nhân."""

    def __init__(self, mandatory_day: bool = False):
        self.mandatory_day = mandatory_day  # khoảng nghỉ rơi vào ngày công ty bắt buộc đi làm
        super().__init__("mandatory_day" if mandatory_day else "refused")


class LeaveWriter(ABC):
    @abstractmethod
    def create(self, draft: StoredDraft) -> CreatedLeave:
        """Tạo đơn từ bản nháp, đánh dấu nguồn là trợ lý. Hoặc tạo xong, hoặc không để lại gì.

        Hệ thống từ chối: ``LeaveRefused``. Loại phép không còn dùng được hoặc người hỏi chưa có hồ sơ
        nhân viên: ``LeaveCalculatorError``."""

    @abstractmethod
    def withdraw(self, leave_id: int) -> None:
        """Xóa đơn bằng quyền người bấm nút. Nơi gọi đã kiểm tra đơn là của họ.

        Hệ thống không cho xóa: ``LeaveRefused``, đơn còn nguyên."""

    @abstractmethod
    def url(self, leave_id: int) -> str:
        """Đường dẫn nội bộ mở form đơn, dạng ``/odoo/<màn hình>/<số>`` để khung chat hiện thành liên kết."""
