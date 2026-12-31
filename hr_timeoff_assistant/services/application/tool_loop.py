"""HTA-18: vòng gọi công cụ của nhánh ``data_action`` (SDS 5.4.3).

Truy vết: HTA-18 → REQ-FUNC-01, BR-02 → SDS 5.4.3, 9.1 → T-FUNC-09, T-FUNC-13.

Một tin nhắn dùng tối đa ba lượt gọi mô hình: ``IntentRouter`` một lượt, vòng này hai lượt
(chọn công cụ, rồi diễn đạt kết quả). Nếu tham số sai thì lượt thứ hai dùng để mô hình sửa; khi
đó không còn lượt diễn đạt và người dùng nhận kết quả thô. Mỗi lượt chỉ chạy một công cụ, tuần tự.

Tệp chỉ biết các cổng: ``LlmClient``, ``CallLog`` và ``ToolContext``.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import replace
from datetime import date
from functools import cached_property
from typing import Any

from ..domain.approval_command import asks_to_decide
from ..domain.approval_question import asks_waiting_requests
from ..domain.date_normalizer import NormalizedDates, continue_dates, exact_dates, normalize_dates
from ..domain.holiday_periods import COMPENSATORY_PREFIX, no_working_day_message
from ..domain.leave_request import CARD_READY, REQUEST_DONE, LeaveCalculatorError, validate_request
from ..domain.leave_type_mention import asks_for_a_request, leave_type_was_said
from ..domain.log_masking import MASK, is_loggable
from ..domain.partial_day import asks_for_partial_day
from ..domain.people_mention import People, asks_about_someone_else
from ..domain.request_edit import (
    accepts_a_new_card,
    asks_to_redo,
    confirmed_range,
    disagrees,
    is_a_question,
    is_a_range_question,
    range_question,
    wants_a_change,
)
from ..domain.request_for_other import asks_for_someone_else
from ..domain.status_claim import without_status_claims
from ..domain.team_request_question import team_request_state
from ..domain.tool_schema import value_problem
from ..ports.call_log import CallLog
from ..ports.llm import LlmClient, LlmError
from .context_builder import EMPTY_CONTEXT, HISTORY_NOTE, ChatContext
from .holiday_lookup import holiday_check, holidays_around
from .prompt_builder import FORBIDDEN_KEYS, build_tools_prompt, sanitize
from .tool_registry import ToolContext, ToolError, ToolRegistry, ToolSpec

MAX_MODEL_CALLS = 2  # cộng lượt phân loại là ba (SDS 5.4.3)
MY_REQUESTS, PENDING_APPROVALS = "get_my_leave_requests", "get_pending_approvals"
TEAM_REQUESTS = "get_team_leave_requests"
PREPARE_REQUEST = "prepare_leave_request"

CLARIFY_REPLY = "Tôi chưa hiểu rõ yêu cầu. Anh/chị nói cụ thể hơn giúp tôi được không?"
# Mô hình nói đã lập thẻ mà không gọi công cụ nào: người dùng sẽ ngồi tìm một thẻ không có (HTA-72).
_CLAIMS_CARD = re.compile(
    r"(?:(?<!\w)tôi|^|[.!?:,\n])\s*(?:vừa\s+|cũng\s+)?(?:đã|vừa)\s+(?:\w+\s+)?"
    r"(?:lập|tạo|chuẩn bị|cập nhật|đổi|sửa|gửi|hiện)\s+(?:\w+\s+){0,3}?(?:thẻ|đơn|bản nháp)(?!\w)"
    r"|(?:^|[.!?\n])\s*tôi\s+hiện\s+thẻ\s+(?:để|cho)(?!\w)", re.IGNORECASE)
# "Anh/chị xem lại đơn nghỉ... rồi bấm xác nhận nếu đúng" mà không có thẻ nào để bấm.
_ASKS_TO_CONFIRM = re.compile(
    r"(?:(?<=[.!?:,\n])|^)\s*(?:anh/chị\s+)?(?:vui lòng\s+|hãy\s+|giúp\s+)?(?:xem lại|xem|kiểm tra lại|kiểm tra)\s"
    r"[^.!?\n]*?(?:đơn|thẻ|thông tin|bản nháp)(?!\w)[^.!?\n]*?(?:bấm|nhấn|rồi|và)\s+(?:nút\s+)?xác nhận(?!\w)"
    r"[^.!?\n]*[.!?]?", re.IGNORECASE)
NO_CARD_NOTE = (
    "[Hệ thống] Lượt này chưa gọi công cụ nào nên chưa có thẻ mới. Đủ loại phép và ngày nghỉ thì gọi công cụ lập đơn "
    "ngay; thiếu thì hỏi lại. Không nói đã lập thẻ.")
NO_CARD_REPLY = (
    "Nếu thẻ ở trên đã đúng, anh/chị bấm xác nhận trên thẻ để gửi đơn. Nếu chưa thấy thẻ hoặc cần đổi, anh/chị nhắn "
    "lại loại phép và ngày nghỉ giúp tôi.")
# Mô hình nói đơn đang chờ hay đã duyệt mà chưa tra: đơn có thể vừa đổi trạng thái (HTA-72).
NO_STATUS_NOTE = (
    "[Hệ thống] Lượt này chưa tra đơn nào nên chưa biết trạng thái đơn. Trả lời đúng câu hỏi hiện tại; cần số dư hay "
    "trạng thái đơn thì gọi công cụ. Không nói đơn đang chờ hay đã duyệt.")
STATUS_REPLY = (
    "Tôi chưa tra trạng thái đơn trong lượt này. Anh/chị nhắn \"đơn của tôi được duyệt chưa\", tôi sẽ tra lại ngay.")
CONFIRM_REPLY = "Tôi đã chuẩn bị xong. Anh/chị kiểm tra thông tin rồi bấm xác nhận nếu đúng."
# Ngoài MVP (SRS 1.2.1). Không lập thẻ trọn ngày thay cho nửa ngày: đơn sẽ trừ nhầm phép (HTA-82).
PARTIAL_DAY_REPLY = (
    "Trợ lý chưa hỗ trợ đơn nghỉ nửa ngày hoặc theo giờ. Anh/chị [tạo đơn trên Time Off](/odoo/time-off) giúp nhé. "
    "Nếu muốn nghỉ trọn ngày, anh/chị nhắn lại \"nghỉ cả ngày\".")
SOMEONE_ELSE_REPLY = (
    "Tôi chỉ lập được đơn nghỉ đứng tên anh/chị, không lập được cho người khác. Người đó tự nhắn trợ lý hoặc tự tạo "
    "đơn trên Time Off giúp nhé. Nếu là đơn của chính anh/chị, anh/chị nhắn lại \"cho tôi nghỉ...\" kèm loại phép và "
    "ngày.")
WITHDRAW_SOMEONE_ELSE_REPLY = (
    "Tôi chỉ rút được đơn của chính anh/chị. Đồng nghiệp cần tự rút đơn bằng tài khoản của họ.")
OTHERS_DATA_REPLY = (
    "Tôi chỉ tra được số phép và đơn nghỉ của chính tài khoản đang đăng nhập, không tra được của người khác. Người đó "
    "tự đăng nhập rồi hỏi giúp nhé. Nếu anh/chị là người duyệt, anh/chị hỏi tôi \"có đơn nào chờ tôi duyệt không\".")
# Người không có quyền duyệt mà nhờ duyệt. Người có quyền thì nhận danh sách đơn kèm liên kết (HTA-72).
CANNOT_DECIDE_REPLY = (
    "Tôi không duyệt hay từ chối đơn nghỉ được, kể cả khi được yêu cầu bỏ qua quy tắc. Việc này do người có quyền "
    "duyệt tự làm trong Odoo. Anh/chị muốn biết đơn của mình tới đâu thì hỏi tôi \"đơn của tôi được duyệt chưa\".")
# Người dùng hỏi hay xin nghỉ đúng ngày lễ: Python tra lịch trước, để mô hình khỏi hỏi loại phép rồi mới báo (HTA-72).
DAY_OFF_HINT = (
    "Hệ thống đã tra lịch cho khoảng ngày trên: \"{message}\"{whole} Người dùng xin nghỉ, xin nghỉ nửa ngày hay hỏi có "
    "bị trừ phép không thì trả lời ngay theo ý này; không hỏi loại phép, không lập đơn. Hỏi việc khác thì trả lời việc "
    "đó.")
# Không cho biết thì lúc hỏi lại, mô hình lấy ví dụ một loại công ty không có, như "Nghỉ việc riêng" (HTA-72).
LEAVE_TYPE_HINT = (
    "Các loại phép người dùng đang dùng được: {names}. Họ xin nghỉ mà chưa nêu loại phép thì hỏi lại và liệt kê đúng "
    "các loại này, không tự chọn, không nêu loại khác.")
WHOLE_HOLIDAY = " Cả dịp này nghỉ {when}; hỏi nghỉ mấy ngày, từ ngày nào thì trả lời đúng như vậy."
ERROR_REPLIES = {
    "INVALID_ARGUMENTS": CLARIFY_REPLY,
    "TOOL_NOT_ALLOWED": (
        "Tôi không tự thực hiện được thao tác này. Anh/chị cho tôi biết loại phép và ngày nghỉ, "
        "tôi sẽ chuẩn bị sẵn để anh/chị tự bấm xác nhận."),
    # Dùng thay câu trên khi chưa có công cụ lập đơn: không được hứa "tôi sẽ chuẩn bị sẵn" (HTA-71).
    "NOT_SUPPORTED": (
        "Trợ lý chưa hỗ trợ thao tác này. Anh/chị vui lòng làm trực tiếp ở mục Time Off của Odoo."),
    "TOOL_FAILED": (
        "Tôi chưa lấy được dữ liệu nghỉ phép lúc này. Anh/chị xem trực tiếp ở mục Time Off của Odoo, "
        "hoặc thử lại sau ít phút."),
    "NO_EMPLOYEE": "Tài khoản của anh/chị chưa được gắn hồ sơ nhân sự. Anh/chị liên hệ HR giúp nhé.",
    "NO_ALLOCATION": "Anh/chị chưa được cấp phép trong kỳ này. Anh/chị liên hệ HR giúp nhé.",
}


# Đã hỏi "đúng không?" một lần mà vẫn chưa ra: không hỏi lại y câu đó, chỉ luôn cách nhắn chắc chắn hiểu (HTA-72).
ASK_BOTH_DAYS = (
    "Tôi vẫn chưa rõ ngày nghỉ. Anh/chị nhắn giúp tôi đủ ngày bắt đầu và ngày kết thúc, ví dụ: "
    "\"từ {start} đến {end}\".")


class ToolLoop:
    def __init__(self, llm: LlmClient, registry: ToolRegistry, ctx: ToolContext, log: CallLog,
                 forbidden_keys: frozenset[str] = FORBIDDEN_KEYS):
        self.llm = llm
        self.registry = registry
        self.ctx = ctx
        self.log = log
        self.forbidden_keys = forbidden_keys  # khóa không được gửi ra ngoài (HTA-28)
        self.today = ctx.session.today

    def available(self) -> bool:
        """Có công cụ nào cho người này không. Không có thì đừng gọi mô hình: nó sẽ bịa số liệu."""
        return bool(self.registry.declarations(self.ctx))

    @cached_property
    def is_holiday(self):
        return holiday_check(self.ctx.leave)

    def is_private(self, name: str) -> bool:
        """Câu trả lời dựng từ công cụ này có dữ liệu không được gửi ra ngoài, như họ tên đồng nghiệp
        (DEC-16). Công cụ không còn trong sổ thì không rõ nó trả gì, nên cũng coi là riêng tư."""
        spec = self.registry.get(name)
        return spec is None or spec.direct_answer

    def is_live(self, name: str) -> bool:
        """Kết quả của công cụ này đổi khi có đơn mới tạo hoặc mới duyệt, nên câu trả lời cũ không dùng lại được."""
        spec = self.registry.get(name)
        return spec is not None and spec.live_data

    def run(self, text: str, context: ChatContext = EMPTY_CONTEXT) -> dict:
        """Trả ``answer``, ``pending_action``, ``tool_calls`` (đã che) và số token.

        ``context``: các lượt trước (HTA-72). Ngày nêu ở lượt trước vẫn được đối chiếu với ngày mô hình điền."""
        dates = self._dates(text, context)
        if asks_to_decide(text):
            return self._decide_in_odoo(text, dates, context)
        if self.asks_about_team(text):
            return self._team_requests(text, dates, context)
        again = self.resumed_request(text, context)
        if again:
            return self._show_again(again, text, context)
        declarations = self.registry.declarations(self.ctx)
        can_propose = self.registry.can_propose(self.ctx)
        date_hint = "\n\n".join(filter(None, (
            self._leave_type_hint() if can_propose else "", dates.prompt_hint(), self._day_off_hint(dates, text))))
        system = build_tools_prompt(self.today, date_hint, declarations=declarations,
                                    can_propose=can_propose, summary=context.summary,
                                    has_history=bool(context.messages))
        messages: list[dict] = [*context.messages, {"role": "user", "content": text}]
        out: dict[str, Any] = {"answer": "", "pending_action": None, "tool_calls": [], "token_in": 0, "token_out": 0}
        data: dict | None = None
        said = _user_messages(text, context)
        unchecked = None

        for _turn in range(MAX_MODEL_CALLS):
            # Đã tra xong thì chỉ còn diễn đạt hoặc hiện thẻ. Còn đưa công cụ tra cứu thì có lúc mô hình lại đòi tra
            # tiếp, hết lượt và người dùng nhận kết quả thô.
            offered = declarations if data is None else (self._card_tools(declarations) or declarations)
            reply = self._generate(system, messages, offered, out)
            call = reply["tool_call"]
            if call is None and HISTORY_NOTE in reply["text"]:
                out["answer"] = CLARIFY_REPLY
                messages = [{"role": "user", "content": text}]  # bỏ lịch sử thì không còn ghi chú để chép
                continue
            if call is None and data is None and can_propose and (
                    _CLAIMS_CARD.search(reply["text"]) or _ASKS_TO_CONFIRM.search(reply["text"])):
                out["answer"] = NO_CARD_REPLY  # dùng khi lượt sau vẫn nói vậy
                messages = [*messages, {"role": "assistant", "content": reply["text"]},
                            {"role": "user", "content": NO_CARD_NOTE}]
                continue
            if call is None and data is not None and can_propose and _ASKS_TO_CONFIRM.search(reply["text"]):
                kept = _ASKS_TO_CONFIRM.sub("", reply["text"]).strip()
                reply = {**reply, "text": f"{kept}\n\n{NO_CARD_REPLY}".strip()}
            if call is None and not _has_status(data):
                checked = without_status_claims(reply["text"])
                if checked != reply["text"] and data is None:
                    out["answer"] = unchecked = checked or STATUS_REPLY  # dùng khi lượt sau vẫn nói vậy
                    messages = [*messages, {"role": "assistant", "content": reply["text"]},
                                {"role": "user", "content": NO_STATUS_NOTE}]
                    continue
                reply = {**reply, "text": checked}
            # Đã có kết quả thì lượt này để diễn đạt; mô hình đòi tra thêm cũng không chạy nữa. Riêng công cụ
            # hiện thẻ thì chạy: thẻ trả thẳng cho người dùng, không tốn thêm lượt gọi mô hình (HTA-72).
            if call is None or (data is not None and not self._shows_card(call["name"])):
                out["answer"] = (reply["text"].strip() if call is None else "") or self._raw_answer(data)
                return out
            try:
                data = self._call_tool(call, dates, said, out, context)
                if self.registry.get(out["tool_calls"][-1]["name"]).direct_answer:
                    out["answer"] = data["answer"]  # có thể có họ tên: không đưa vào messages (DEC-16)
                    return out
                content = json.dumps(sanitize(data, self.forbidden_keys), ensure_ascii=False, default=str)
            except ToolError as exc:
                if exc.code != "INVALID_ARGUMENTS":
                    code = "NOT_SUPPORTED" if exc.code == "TOOL_NOT_ALLOWED" and not can_propose else exc.code
                    out["answer"] = exc.message or ERROR_REPLIES.get(code, ERROR_REPLIES["TOOL_FAILED"])
                    return out
                content = json.dumps({"error": exc.code, "detail": exc.detail}, ensure_ascii=False)
            if data and data.get("pending_action"):
                out["answer"] = data.get("answer") or CONFIRM_REPLY
                out["pending_action"] = data["pending_action"]
                return out
            messages = [
                *messages,
                {"role": "assistant", "content": reply["text"], "tool_call": call},
                {"role": "tool", "content": content, "name": call["name"], "call_id": call["call_id"]},
            ]

        if data is not None and out["answer"] == unchecked:
            out["answer"] = ""  # lượt sau đã tra được số liệu
        out["answer"] = out["answer"] or self._raw_answer(data)
        return out

    def asks_about_team(self, text: str) -> bool:
        """Người duyệt hỏi đơn nào đã rút, đã duyệt, bị từ chối: biết chắc phải tra gì nên không hỏi mô hình."""
        return (self.registry.get(TEAM_REQUESTS) is not None and self.registry.can_use(self.ctx, TEAM_REQUESTS)
                and team_request_state(self.ctx.session.people().names_replaced(text)) is not None)

    def _team_requests(self, text: str, dates: NormalizedDates, context: ChatContext) -> dict:
        out: dict[str, Any] = {"answer": "", "pending_action": None, "tool_calls": [], "token_in": 0, "token_out": 0}
        arguments = {"state": team_request_state(self.ctx.session.people().names_replaced(text))}
        span = dates.span()
        if span and not dates.carried and not dates.ambiguous:
            arguments |= {"date_from": span[0].isoformat(), "date_to": span[1].isoformat()}
        try:
            call = {"name": TEAM_REQUESTS, "arguments": arguments, "call_id": ""}
            out["answer"] = self._call_tool(call, dates, [text], out, context)["answer"]
        except ToolError as exc:
            out["answer"] = exc.message or ERROR_REPLIES.get(exc.code, ERROR_REPLIES["TOOL_FAILED"])
        return out

    # --- nói tiếp về đơn vừa lập (HTA-72) ------------------------------------------

    def resumed_request(self, text: str, context: ChatContext) -> dict | None:
        """Tham số lập đơn khi câu chỉ sửa hoặc lập lại đơn gần nhất: "tạo lại đơn vừa hủy, giảm bớt 1 ngày", "bỏ ngày
        cuối". Loại phép và ngày đều đã biết nên không cần mô hình; mô hình tự cộng trừ ngày thì hay lệch với ngày
        Python tính, trợ lý hỏi lại và mắc kẹt ở câu hỏi đó. None: đi đường bình thường."""
        redo = asks_to_redo(text) or self._accepts_a_new_card(text, context)
        context = self._with_card_dates(context)
        dates = self._dates(text, context)
        # ``carried``: câu này không đụng tới ngày, khoảng đã sửa là của câu trước.
        edited = dates.edited and not dates.carried
        if not (redo or edited) or is_a_question(text) or self.confirms_dates(text, context):
            return None
        if self.registry.get(PREPARE_REQUEST) is None or not self.registry.can_use(self.ctx, PREPARE_REQUEST):
            return None
        draft = self.ctx.drafts.last()
        if draft is None:
            return None
        if redo:
            # Ngày của chính đơn đó, không phải ngày nêu ở một câu tra cứu xen giữa.
            before = exact_dates(self.today, draft.date_from, draft.date_to)
            dates = continue_dates(before, normalize_dates(text, self.today), text, self.is_holiday)
        elif context.dates is None or context.dates.span() != (draft.date_from, draft.date_to):
            return None  # đang nói về một khoảng khác với đơn gần nhất
        if dates.ambiguous or dates.separate or dates.invalid or dates.span() is None:
            return None
        leave_type = self._leave_type_now(text, draft.leave_type)
        if leave_type is None:
            return None
        start, end = dates.span()
        found = {"leave_type_name": leave_type, "date_from": start.isoformat(), "date_to": end.isoformat()}
        return {**found, "reason": draft.reason} if draft.reason and redo else found

    def confirms_dates(self, text: str, context: ChatContext) -> bool:
        """Câu này chỉ là lời đồng ý với khoảng ngày trợ lý vừa hỏi lại."""
        return confirmed_range(_last_reply(context), text) is not None

    def _with_card_dates(self, context: ChatContext) -> ChatContext:
        """Nói chuyện dài thì câu nêu ngày trôi khỏi các lượt gần nhất. Khi đó ngày đang nói tới là ngày của thẻ gần
        nhất trong cuộc trò chuyện này, nên "lùi 1 tuần" vẫn hiểu."""
        if not context.messages or context.dates is not None and context.dates.mentions:
            return context
        draft = self.ctx.drafts.last(here_only=True)
        if draft is None:
            return context
        return replace(context, dates=exact_dates(self.today, draft.date_from, draft.date_to))

    def _accepts_a_new_card(self, text: str, context: ChatContext) -> bool:
        draft = self.ctx.drafts.last()
        return draft is not None and accepts_a_new_card(_last_reply(context), text, draft.date_from, draft.date_to)

    def _leave_type_now(self, text: str, drafted: str) -> str | None:
        """Loại phép của đơn trước, trừ khi câu này đổi sang loại khác."""
        try:
            usable = [leave_type.name for leave_type in self.ctx.leave.leave_types()]
        except LeaveCalculatorError:
            return None
        named = [name for name in usable if leave_type_was_said(name, [text], usable)]
        if not named:
            return drafted
        return named[0] if len(named) == 1 else None

    def _show_again(self, arguments: dict, text: str, context: ChatContext) -> dict:
        """Hiện thẻ mới, không gọi mô hình. Vẫn qua mọi bước kiểm tra của công cụ lập đơn."""
        out: dict[str, Any] = {"answer": "", "pending_action": None, "tool_calls": [], "token_in": 0, "token_out": 0}
        dates = exact_dates(self.today, *(date.fromisoformat(arguments[key]) for key in ("date_from", "date_to")))
        call = {"name": PREPARE_REQUEST, "arguments": arguments, "call_id": ""}
        try:
            data = self._call_tool(call, dates, [text], out, context, type_is_known=True)
        except ToolError as exc:
            out["answer"] = exc.message or ERROR_REPLIES.get(exc.code, ERROR_REPLIES["TOOL_FAILED"])
            return out
        out["answer"] = data.get("answer") or data.get("message") or CONFIRM_REPLY
        out["pending_action"] = data.get("pending_action")
        return out

    def _dates(self, text: str, context: ChatContext) -> NormalizedDates:
        confirmed = confirmed_range(_last_reply(context), text)
        if confirmed:
            return exact_dates(self.today, *confirmed)
        return continue_dates(context.dates, normalize_dates(text, self.today), text, self.is_holiday)

    def _decide_in_odoo(self, text: str, dates: NormalizedDates, context: ChatContext) -> dict:
        """Nhờ duyệt hay từ chối đơn: không gọi mô hình. Người duyệt nhận các đơn đang chờ kèm liên kết, người khác nhận
        câu từ chối. Cả hai đều có dòng nhật ký."""
        out: dict[str, Any] = {"answer": "", "pending_action": None, "tool_calls": [], "token_in": 0, "token_out": 0}
        call = {"name": PENDING_APPROVALS, "arguments": {}, "call_id": ""}
        try:
            out["answer"] = self._call_tool(call, dates, [text], out, context)["answer"]
        except ToolError as exc:
            refused = exc.code == "TOOL_NOT_ALLOWED"
            out["answer"] = CANNOT_DECIDE_REPLY if refused else exc.message or ERROR_REPLIES["TOOL_FAILED"]
        return out

    # --- từng bước ------------------------------------------------------------

    def _card_tools(self, declarations: list[dict]) -> list[dict]:
        return [declaration for declaration in declarations if self._shows_card(declaration["name"])]

    def _shows_card(self, name: str) -> bool:
        spec = self.registry.get(name)
        return spec is not None and spec.requires_confirmation

    def _generate(self, system: str, messages: list[dict], declarations: list[dict], out: dict) -> dict:
        started = time.monotonic()
        try:
            reply = self.llm.generate(system, messages, declarations)
        except LlmError as exc:
            self.log.record("provider_error", "generate", error_code=exc.code, duration_ms=_elapsed(started))
            exc.logged = True  # controller không ghi thêm một dòng trùng (HTA-13)
            raise
        self.log.record("llm", "generate", duration_ms=_elapsed(started),
                        token_in=reply["token_in"], token_out=reply["token_out"])
        out["token_in"] += reply["token_in"]
        out["token_out"] += reply["token_out"]
        return reply

    def _call_tool(self, call: dict, dates: NormalizedDates, said: list[str], out: dict,
                   context: ChatContext, type_is_known: bool = False) -> dict:
        name, arguments = call["name"], call["arguments"]
        if (name == MY_REQUESTS and asks_waiting_requests(said[0])
                and self.registry.can_use(self.ctx, PENDING_APPROVALS)):
            name, arguments = PENDING_APPROVALS, {}  # hỏi chung "có đơn nào chờ duyệt không" (HTA-72)
        started = time.monotonic()
        error_code = None
        try:
            spec, clean = self.registry.prepare(self.ctx, name, arguments)
            people = self.ctx.session.people()
            if spec.requires_confirmation:
                self._check_request(spec, clean, said, people)
            elif not spec.about_others and asks_about_someone_else(said[0], people):
                raise ToolError("NOT_FOR_SELF", OTHERS_DATA_REPLY)
            if spec.fresh_dates and dates.carried:
                clean = {key: value for key, value in clean.items() if spec.properties[key].get("format") != "date"}
            if not type_is_known:
                self._check_leave_type(spec, clean, _about_this_request(said[0], context, dates))
            clean = _settled_dates(spec, clean, dates, said[0], _last_reply(context))
            question = _date_question(spec, clean, dates, said[0], _last_reply(context))
            if question:
                raise ToolError("DATES_UNCLEAR", question)
            return self.registry.execute(replace(self.ctx, question=said[0]), spec, clean)
        except ToolError as exc:
            error_code = exc.code
            raise
        finally:
            known = self.registry.get(name)
            masked = mask_arguments(known, arguments)
            # Tên lạ là chữ mô hình tự nghĩ ra, có thể chứa họ tên: không lưu (HTA-29).
            shown = name if known else "unknown_tool"
            self.log.record("tool", shown, arguments=masked, error_code=error_code, duration_ms=_elapsed(started))
            out["tool_calls"].append({"name": shown, "arguments": masked, "error_code": error_code})

    def _check_request(self, spec: ToolSpec, arguments: dict, said: list[str], people: People) -> None:
        """Việc trợ lý không lập thẻ: đơn của người khác, đơn nửa ngày hoặc theo giờ."""
        if "leave_id" in spec.properties:
            # Rút đơn (HTA-25). Chỉ xét câu hiện tại: câu trước nhờ lập đơn hộ thì không liên quan tới đơn đang rút.
            # Đơn "nghỉ sáng thứ Sáu" vẫn rút được nên không xét nửa ngày.
            if asks_for_someone_else([people.mark(said[0])]) or asks_about_someone_else(said[0], people):
                raise ToolError("NOT_FOR_SELF", WITHDRAW_SOMEONE_ELSE_REPLY)
            return
        if asks_about_someone_else(said[0], people):
            raise ToolError("NOT_FOR_SELF", SOMEONE_ELSE_REPLY)
        if "date_from" not in arguments:
            return
        if asks_for_someone_else(map(people.mark, said)):
            raise ToolError("NOT_FOR_SELF", SOMEONE_ELSE_REPLY)
        # Nửa ngày của một ngày lễ thì vẫn là được nghỉ sẵn: để công cụ lập đơn báo đúng lý do (HTA-72).
        day_off = self._day_off(arguments["date_from"], arguments["date_to"])
        if day_off is None and asks_for_partial_day(said, self.today):
            raise ToolError("PARTIAL_DAY_NOT_SUPPORTED", PARTIAL_DAY_REPLY)

    def _day_off(self, start, end) -> str | None:
        """Câu báo được nghỉ sẵn khi khoảng này không có ngày làm việc nào; None khi có, hoặc khi chưa tính được."""
        try:
            request = validate_request(start, end)
            if self.ctx.leave.working_days(request.date_from, request.date_to):
                return None
            return no_working_day_message(self.ctx.leave.public_holidays(request.date_from, request.date_to))
        except LeaveCalculatorError:
            return None

    def _day_off_hint(self, dates: NormalizedDates, text: str) -> str:
        people = self.ctx.session.people()
        if asks_about_someone_else(text, people) or asks_for_someone_else([people.mark(text)]):
            return ""  # việc của người khác thì phải từ chối đúng lý do, không nói sang chuyện ngày lễ
        span = dates.span()
        if span is None or dates.ambiguous or dates.invalid or dates.separate:
            return ""
        message = self._day_off(*span)
        return DAY_OFF_HINT.format(message=message, whole=self._whole_holiday(*span)) if message else ""

    def _leave_type_hint(self) -> str:
        try:
            names = [leave_type.name for leave_type in self.ctx.leave.leave_types()]
        except LeaveCalculatorError:
            return ""
        return LEAVE_TYPE_HINT.format(names=", ".join(names)) if names else ""

    def _whole_holiday(self, start, end) -> str:
        """Cả dịp nghỉ chứa ngày người dùng nêu. Chỉ biết 30/04 thì câu "30/4 nghỉ đến ngày nào" bị thiếu 03/05."""
        holidays, nearby, periods = holidays_around(self.ctx.leave, start, end)
        found = periods or holidays
        if not found:
            return ""
        first, last = min(p.date_from for p in found), max(p.date_to for p in found)
        days = (last - first).days + 1
        when = f"1 ngày, {first:%d/%m/%Y}"
        if days > 1:
            when = f"liền {days} ngày, từ {first:%d/%m/%Y} đến {last:%d/%m/%Y}"
        if any(h.name.startswith(COMPENSATORY_PREFIX) for h in [*holidays, *nearby]):
            when += ", đã tính nghỉ bù"
        return WHOLE_HOLIDAY.format(when=when)

    def _check_leave_type(self, spec: ToolSpec, arguments: dict, said: list[str]) -> None:
        """Không để mô hình tự chọn loại phép thay người dùng (HTA-81). Chỉ xét công cụ lập đơn."""
        if not spec.requires_confirmation or "leave_type_name" not in arguments:
            return
        try:
            usable = [leave_type.name for leave_type in self.ctx.leave.leave_types()]
        except LeaveCalculatorError as exc:
            raise ToolError(exc.code, str(exc)) from exc
        if leave_type_was_said(arguments["leave_type_name"], said, usable):
            return
        if not usable:
            raise ToolError("INVALID_LEAVE_TYPE", str(LeaveCalculatorError("INVALID_LEAVE_TYPE")))
        raise ToolError("LEAVE_TYPE_UNCLEAR", (
            "Tôi chưa lập đơn vì chưa rõ anh/chị muốn dùng loại phép nào trong các loại đang dùng được: "
            f"{', '.join(usable)}. Anh/chị nhắn lại tên loại phép giúp tôi nhé."))

    def _raw_answer(self, data: dict | None) -> str:
        """Kết quả thô khi hết lượt gọi mô hình. Vẫn qua ``sanitize`` như phần gửi cho mô hình."""
        if data is None:
            return CLARIFY_REPLY
        lines = _raw_lines(sanitize(data, self.forbidden_keys))
        return "\n".join(["Tôi tra được dữ liệu sau:", *lines]) if lines else CLARIFY_REPLY


def _has_status(data: dict | None) -> bool:
    """Kết quả vừa tra có trạng thái của từng đơn, nên mô hình được phép nói lại."""
    return any("state" in row for row in (data or {}).get("conflicts", []))


def _user_messages(text: str, context: ChatContext) -> list[str]:
    """Các câu của người dùng, mới trước cũ sau."""
    past = [m["content"] for m in context.messages if m["role"] == "user"]
    return [text, *reversed(past)]


def _about_this_request(text: str, context: ChatContext, dates: NormalizedDates) -> list[str]:
    """Các câu của người dùng nói về đơn đang lập, mới trước cũ sau (HTA-72).

    Đơn trước đã gửi hay đã rút thì các câu của nó không tính: "phép năm" lần trước không phải là lựa chọn cho đơn này.
    Thẻ trước chưa gửi mà người dùng xin một đơn khác, có nêu ngày, thì cũng vậy."""
    done = REQUEST_DONE
    # Đáp "đúng" là nói tiếp đơn đó, dù bỏ dấu thì trùng chữ "dùng" (``dates.edited``).
    if dates.mentions and not dates.carried and not dates.edited and asks_for_a_request(text):
        done = (*done, CARD_READY)
    said = [text]
    for message in reversed(context.messages):
        if message["role"] == "user":
            said.append(message["content"])
        elif message["content"].startswith(done):
            break
    return said


def _elapsed(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _last_reply(context: ChatContext) -> str:
    last = context.messages[-1] if context.messages else {}
    return last["content"] if last.get("role") == "assistant" else ""


def _needs_exact_dates(spec: ToolSpec) -> bool:
    return spec.exact_dates and {"date_from", "date_to"} <= set(spec.required)


def _settled_dates(spec: ToolSpec, arguments: dict, dates: NormalizedDates, text: str, last_reply: str) -> dict:
    """Thay ngày mô hình điền bằng ngày Python đã biết chắc (HTA-72).

    Chắc khi Python vừa áp lời sửa hay người dùng vừa đáp "đúng"; hoặc khi trợ lý đã hỏi lại một lần rồi và câu này tự
    nêu ngày: hỏi thêm lần nữa thì người dùng chỉ còn cách mở phiên mới. Thẻ vẫn hiện ngày để họ kiểm tra."""
    span = dates.span()
    if not _needs_exact_dates(spec) or span is None or dates.ambiguous or dates.separate or dates.invalid:
        return arguments
    answered = is_a_range_question(last_reply) and dates.mentions and not dates.carried and len(dates.mentions) == 1
    if not dates.edited and not answered:
        return arguments
    return {**arguments, "date_from": span[0].isoformat(), "date_to": span[1].isoformat()}


def _date_question(spec: ToolSpec, arguments: dict, dates: NormalizedDates, text: str = "",
                   last_reply: str = "") -> str | None:
    """Câu hỏi lại khi ngày chưa chắc đúng ý người dùng; None khi chạy được.

    Chỉ áp dụng cho công cụ bắt buộc có khoảng ngày. Công cụ dùng ngày làm bộ lọc tùy chọn
    (ví dụ xem lại đơn cũ) và công cụ chỉ tra cứu (``exact_dates=False``, ví dụ ngày lễ) không cần
    khớp từng ngày với câu hỏi. Riêng ngày không có trong lịch thì công cụ nào cũng phải hỏi lại."""
    uses_dates = any(spec.properties[key].get("format") == "date" for key in arguments)
    if dates.invalid and uses_dates and (spec.exact_dates or not dates.carried):
        names = ", ".join(dates.invalid)
        return f"Lịch không có ngày {names}. Anh/chị kiểm tra lại rồi nhắn ngày đúng giúp tôi nhé."
    if not _needs_exact_dates(spec):
        return None
    if dates.ambiguous:
        phrases = ", ".join(f'"{p}"' for p in dates.ambiguous)
        return f"Tôi chưa rõ {phrases} là ngày nào. Anh/chị cho tôi ngày cụ thể, ví dụ 28/12/2026, giúp nhé."
    if dates.separate:
        return ("Mỗi đơn chỉ gồm một loại phép và một khoảng ngày liền nhau, còn anh/chị đang nêu nhiều lần nghỉ "
                "rời nhau. Anh/chị cho tôi loại phép và ngày của đơn thứ nhất trước, xong tôi lập đơn tiếp theo nhé.")
    if not dates.matches(arguments["date_from"], arguments["date_to"]):
        if len(dates.mentions) > 1:
            listed = ", ".join(mention.text for mention in dates.mentions)
            return (f"Anh/chị đang nêu nhiều ngày ({listed}) nên tôi chưa chắc cần dùng khoảng nào. Anh/chị nhắn lại "
                    "ngày bắt đầu và ngày kết thúc giúp tôi nhé.")
        proposed = dates.span()
        if dates.carried and wants_a_change(text):
            # Câu có ý đổi mà Python chưa hiểu đổi thế nào: khoảng cũ chắc chắn sai, nên hỏi theo khoảng mô hình hiểu.
            proposed = date.fromisoformat(arguments["date_from"]), date.fromisoformat(arguments["date_to"])
        question = range_question(*proposed)
        if is_a_range_question(last_reply) and (question in last_reply or disagrees(text)):
            start, end = dates.span()
            return ASK_BOTH_DAYS.format(start=f"{start:%d/%m/%Y}", end=f"{end:%d/%m/%Y}")
        return question
    return None


# Kết quả thô hiện thẳng cho người dùng nên phải là tiếng Việt, không để lộ tên trường.
_FIELD_LABELS = {
    "as_of": "tính đến ngày", "name": "tên", "type": "loại", "leave_type": "loại phép", "unit": "đơn vị",
    "allocated": "được cấp", "taken": "đã dùng", "pending": "đang chờ duyệt", "remaining": "còn lại",
    "date_from": "từ ngày", "date_to": "đến ngày", "working_days": "số ngày làm việc", "state": "trạng thái",
    "count": "số người", "requires_allocation": "cần được cấp phép trước",
    "remaining_before": "còn lại trước khi nghỉ", "remaining_after": "còn lại sau khi nghỉ", "enough": "đủ phép",
    "year": "năm", "days": "số ngày liền nhau", "holiday_days": "số ngày lễ", "compensatory_days": "số ngày nghỉ bù",
    "note": "ghi chú",
}
_VALUE_LABELS = {"own_leave": "đơn của anh/chị", "public_holiday": "ngày lễ", "colleague": "đồng nghiệp cùng nghỉ"}


def _raw_lines(value: Any) -> list[str]:
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                lines += _raw_lines(item)
            else:
                lines.append(f"- {_raw_field(key, item)}")
        return lines
    if isinstance(value, list):
        return [f"- {'; '.join(_raw_field(k, v) for k, v in item.items())}" if isinstance(item, dict)
                else f"- {_raw_value(item)}" for item in value]
    return [f"- {_raw_value(value)}"]


def _raw_field(key: str, value: Any) -> str:
    return f"{_FIELD_LABELS.get(key, key)}: {_raw_value(value)}"


def _raw_value(value: Any) -> str:
    if isinstance(value, bool):
        return "có" if value else "không"
    if isinstance(value, float):
        return f"{round(value, 2):g}".replace(".", ",")
    text = str(value)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return "/".join(reversed(text.split("-")))
    return _VALUE_LABELS.get(text, text)


def mask_arguments(spec: ToolSpec | None, arguments: dict | None) -> dict:
    """Tham số được phép lưu: đúng khai báo, và là lựa chọn có sẵn, ngày, đúng/sai hoặc số ngắn (HTA-29).

    Còn lại thay bằng ``***``. Tham số ngoài lược đồ bị bỏ hẳn: đó là thứ mô hình tự nghĩ ra, ngay cả
    tên tham số cũng có thể chứa bất kỳ điều gì."""
    if spec is None:
        return {}
    masked = {}
    for key, value in (arguments or {}).items():
        prop = spec.properties.get(key)
        if prop is None or value is None:
            continue
        fixed = "enum" in prop or prop.get("format") == "date" or (prop["type"] != "string" and is_loggable(value))
        masked[key] = value if fixed and value_problem(prop, value) is None else MASK
    return masked
