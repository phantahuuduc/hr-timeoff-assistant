"""HTA-18: sổ đăng ký công cụ (SDS 5.4.1, 5.4.2, DEC-14).

Truy vết: HTA-18 → REQ-FUNC-01 (F-04) → SDS 5.4 → T-FUNC-09, T-FUNC-13.

Thêm một công cụ là thêm một hàm có decorator trong ``application/tools/``, không sửa lớp điều phối::

    from ..tool_registry import tool

    @tool(name="get_leave_balance", description="Lấy số ngày phép còn lại của chính người hỏi.",
          schema={"type": "object", "properties": {"leave_type_name": {"type": "string"}}})
    def get_leave_balance(ctx, leave_type_name=None):
        rows = ctx.leave.balances(on=ctx.session.today)
        return {"balances": [{"type": r.leave_type, "remaining": r.remaining} for r in rows]}

Hợp đồng của hàm công cụ:

- tham số đầu là ``ToolContext``: chỉ có cổng, không có ``env`` của Odoo;
- trả về dict. Gặp lỗi nghiệp vụ thì trả ``{"error": "MÃ_LỖI", "message": "câu tiếng Việt"}``
  (``message`` bỏ trống được nếu mã đã có câu sẵn trong ``tool_loop.ERROR_REPLIES``);
- công cụ ``requires_confirmation`` trả ``{"pending_action": {"kind": ..., ...}, "answer": "..."}``
  theo SDS 7.4. Không cần xác nhận nữa (ví dụ đơn đã duyệt) thì trả dict thường;
- công cụ trả dữ liệu của đồng nghiệp hoặc của cả công ty phải khai ``about_others=True``. Không khai thì câu hỏi có
  tên người khác bị từ chối, vì kết quả luôn là của người đang hỏi (HTA-72);
- công cụ bắt buộc có ``date_from``, ``date_to`` chỉ chạy khi ngày khớp đúng câu hỏi. Công cụ chỉ
  tra cứu (ngày lễ, lịch nghỉ của nhóm) khai ``exact_dates=False`` để không bị hỏi lại.

Tệp này không ``import odoo`` và không biết ``env``, nên phần kiểm tra tham số và quyền
test được không cần Docker. Đầu ra của mô hình là dữ liệu không tin cậy, vì vậy tên công cụ,
tham số và quyền đều kiểm lại ở đây, kể cả khi đã khai báo đúng cho mô hình.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from typing import Any, Callable

from ..domain.leave_request import LeaveCalculatorError
from ..domain.tool_schema import NAME_PATTERN, check_schema, validate_arguments
from ..ports.approvals import ApprovalPort
from ..ports.drafts import DraftStore
from ..ports.leave import LeavePort
from ..ports.session import Session
from .error_log import describe_error

_logger = logging.getLogger(__name__)

PENDING_KINDS = ("create_leave", "withdraw_leave")  # SDS 7.4


@dataclass(frozen=True)
class ToolContext:
    """Những gì một công cụ được chạm tới. Thay cho ``env`` của Odoo."""

    session: Session
    leave: LeavePort
    approvals: ApprovalPort
    drafts: DraftStore
    # Câu đang hỏi, để công cụ lọc theo tên người ngay trong Python: tham số đi qua mô hình và vào nhật ký.
    question: str = ""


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
    exact_dates: bool = True  # False: chỉ tra cứu, ngày mô hình chọn không phải khớp câu hỏi
    # True: công cụ tự soạn ``answer`` cho người dùng và kết quả không gửi lại mô hình. Dành cho kết quả
    # có dữ liệu người hỏi được xem nhưng không được gửi ra ngoài, như họ tên đồng nghiệp (DEC-16).
    direct_answer: bool = False
    # Kết quả sớm lỗi thời, như số dư phép: câu trả lời cũ không gửi lại cho mô hình ở lượt sau (HTA-72).
    live_data: bool = False
    # Ngày chỉ lấy từ câu đang hỏi. Vừa nói chuyện ngày 14/01 rồi hỏi "đơn của tôi duyệt chưa" là hỏi mọi đơn.
    fresh_dates: bool = False
    # Mặc định công cụ chỉ trả dữ liệu của người đang hỏi, nên câu hỏi về người khác bị từ chối. Chỉ khai True cho công
    # cụ mà việc của nó là nói về đồng nghiệp hoặc về cả công ty (HTA-72).
    about_others: bool = False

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
             exact_dates: bool = True, direct_answer: bool = False, live_data: bool = False,
             fresh_dates: bool = False, about_others: bool = False):
        """Decorator đăng ký. Khai báo sai thì ném ``ValueError`` ngay khi nạp module."""
        def decorator(fn):
            spec = ToolSpec(name, (description or "").strip(), copy.deepcopy(schema), fn,
                            requires_confirmation, writes_data, group, expose_to_model, exact_dates,
                            direct_answer, live_data, fresh_dates, about_others)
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
        # Đơn nghỉ sai ngày là lỗi nặng: công cụ dẫn tới ghi dữ liệu luôn phải đối chiếu ngày.
        if not spec.exact_dates and (spec.writes_data or spec.requires_confirmation):
            raise ValueError(f"Công cụ {spec.name} lập đơn hoặc ghi dữ liệu thì không được tắt exact_dates.")
        if spec.direct_answer and spec.requires_confirmation:
            raise ValueError(f"Công cụ {spec.name} có thẻ xác nhận thì không khai direct_answer.")
        check_schema(spec.name, spec.schema)

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def declarations(self, ctx: ToolContext) -> list[dict]:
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
        } for spec in self._tools.values() if spec.expose_to_model and _allowed(ctx, spec)]

    def can_propose(self, ctx: ToolContext) -> bool:
        """Mô hình có công cụ nào hiện thẻ xác nhận cho người này không (HTA-71)."""
        return any(spec.requires_confirmation and spec.expose_to_model and _allowed(ctx, spec)
                   for spec in self._tools.values())

    def can_use(self, ctx: ToolContext, name: str) -> bool:
        spec = self._tools.get(name)
        return spec is not None and _allowed(ctx, spec)

    # --- thực thi ------------------------------------------------------------

    def dispatch(self, ctx: ToolContext, name: str, arguments: dict | None = None, *, from_model: bool = True) -> dict:
        """Kiểm tra rồi chạy công cụ. Trả dict kết quả hoặc ném ``ToolError``.

        ``from_model=False`` chỉ dành cho endpoint chạy sau khi người dùng đã bấm nút
        (``chat/confirm`` gọi ``submit_leave_request``)."""
        spec, clean = self.prepare(ctx, name, arguments, from_model=from_model)
        return self.execute(ctx, spec, clean)

    def prepare(self, ctx: ToolContext, name: str, arguments: dict | None = None, *,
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
        if not _allowed(ctx, spec):
            raise ToolError("TOOL_NOT_ALLOWED", "Tài khoản của anh/chị không có quyền dùng chức năng này.")
        return spec, clean

    def execute(self, ctx: ToolContext, spec: ToolSpec, arguments: dict) -> dict:
        try:
            # savepoint: lỗi SQL trong công cụ không được làm hỏng giao dịch đang lưu tin nhắn.
            with ctx.session.atomic():
                data = spec.fn(ctx, **arguments)
                _check_result(spec, data)
        except LeaveCalculatorError as exc:  # lỗi nghiệp vụ đã có mã và câu tiếng Việt
            raise ToolError(exc.code, str(exc)) from exc
        except Exception as exc:
            if ctx.session.must_retry(exc):
                raise
            _logger.error("Công cụ %s lỗi: %s", spec.name, describe_error(exc))
            raise ToolError("TOOL_FAILED") from exc
        if data.get("error"):
            raise ToolError(str(data["error"]), str(data.get("message") or ""))
        return data


def _allowed(ctx: ToolContext, spec: ToolSpec) -> bool:
    return not spec.group or ctx.session.has_group(spec.group)


def _check_result(spec: ToolSpec, data: Any) -> None:
    if not isinstance(data, dict):
        raise TypeError(f"{spec.name} phải trả dict.")
    if spec.direct_answer and not data.get("error") and not data.get("answer"):
        raise TypeError(f"{spec.name} khai direct_answer thì phải trả answer.")
    pending = data.get("pending_action")
    if pending is None:
        return
    if not spec.requires_confirmation:
        raise TypeError(f"{spec.name} trả pending_action nhưng không khai requires_confirmation.")
    if not isinstance(pending, dict) or pending.get("kind") not in PENDING_KINDS:
        raise TypeError(f"{spec.name}: pending_action.kind phải là một trong {PENDING_KINDS}.")


# Sổ dùng chung của module. Test tạo ToolRegistry() riêng để không lẫn với công cụ thật.
registry = ToolRegistry()
tool = registry.tool
