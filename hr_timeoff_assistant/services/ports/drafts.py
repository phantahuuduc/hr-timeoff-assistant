"""Cổng: bản nháp đơn nghỉ của chính người đang hỏi (HTA-23, SDS 2.1.2, 2.4).

Bản nháp chưa phải đơn nghỉ: lưu ở đây không tạo ``hr.leave`` (BR-02). HTA-24 thêm phần khóa, đổi
trạng thái và gửi đơn.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class NewDraft:
    leave_type_id: int
    starts_at: datetime  # giờ UTC, không kèm múi giờ, như Odoo lưu
    ends_at: datetime
    number_of_days: float
    reason: str = ""
    warnings: list[dict] = field(default_factory=list)  # [{"code": ..., "text": ...}], SDS 7.4


class DraftStore(ABC):
    @abstractmethod
    def create(self, draft: NewDraft) -> int:
        """Lưu bản nháp chờ xác nhận, trả mã bản nháp. Hạn xác nhận do nơi lưu đặt (15 phút)."""
