"""Điều phối một lượt hội thoại (HTA-10, HTA-18; SDS 2.3, 5.4.3, 7.4.1).

Nhận câu hỏi đã làm sạch, phân loại ý định (HTA-12) rồi chọn nhánh trả lời. Tệp này là
lõi Python thuần: không import odoo, không đọc hay ghi cơ sở dữ liệu. Việc lưu tin nhắn
và kiểm tra quyền là của controller (AGENTS.md mục 3).

Trạng thái từng nhánh:

- ``refuse``    (out_of_scope)  → câu từ chối của REQ-INT-03. Đã chạy thật.
- ``knowledge`` (policy_query)  → câu tạm, chờ HTA-16 (RAG, Khiêm) nối vào ``_knowledge``.
- ``tools``     (data_action)   → vòng gọi công cụ ``ToolLoop`` (HTA-18). Khi chưa có công cụ nào
  được đăng ký (chờ HTA-19 trở đi) thì trả câu tạm.

Câu tạm nói thật rằng tính năng đang được xây dựng, KHÔNG gọi
``LlmClient.generate`` để tự bịa câu trả lời không có căn cứ (nguyên tắc 4, BR-04).

Lỗi nhà cung cấp (``LlmError``) được ném tiếp, kèm ``exc.branch`` là nhánh đang chạy, để
``ChatService`` chọn câu dự phòng theo nhánh (HTA-13, ``fallback.py``). Lỗi ở bước phân loại
không có ``branch``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from typing import Callable

from ..domain.approval_command import asks_to_decide
from ..domain.holiday_rule_question import HOLIDAY_RULE_QUESTION, asks_holiday_rule
from ..domain.leave_request import CANCELLED, CARD_READY
from ..domain.leave_type_mention import asks_for_a_request
from ..domain.people_mention import People, claims_another_identity
from ..domain.question_text import (
    asks_what_the_rules_say,
    full_question,
    is_about_leave,
    is_unaccented,
    with_accents,
)
from ..domain.request_edit import agrees, no_holidays
from ..domain.small_talk import drops_the_request, small_talk_reply
from ..domain.two_part_question import (
    APPROVER_RULE_QUESTION,
    NEXT_YEAR_RULE_QUESTION,
    PROBATION_RULE_QUESTION,
    asks_about_probation,
    asks_carry_over_rule,
    asks_compensatory_rule,
    asks_half_day_rule,
    asks_next_year_balance,
    asks_own_approver,
)
from ..ports.conversation import PastMessage
from ..ports.knowledge import KnowledgeError
from ..ports.llm import LlmClient, LlmError
from .context_builder import MAX_TURNS, ChatContext, build_context
from .intent_router import (
    BRANCH_KNOWLEDGE,
    BRANCH_REFUSE,
    BRANCH_TOOLS,
    OUT_OF_SCOPE_REPLY,
    IntentResult,
    IntentRouter,
)
from .rag_service import NO_GROUNDING_REPLY, RagService
from .tool_loop import ToolLoop

KNOWLEDGE_PENDING_REPLY = (
    "Tôi đã hiểu anh/chị đang hỏi về quy chế nghỉ phép. "
    "Phần tra cứu quy chế có trích dẫn đang được hoàn thiện, "
    "anh/chị vui lòng xem tài liệu quy chế hoặc hỏi phòng Nhân sự trong lúc chờ."
)
TOOLS_PENDING_REPLY = (
    "Tôi đã hiểu anh/chị muốn tra cứu hoặc thao tác trên dữ liệu nghỉ phép của mình. "
    "Phần này đang được hoàn thiện; trong lúc chờ, anh/chị dùng mục Time Off của Odoo."
)

# HTA-72. Không nhắc lại tên ai: câu trả lời nằm trong lịch sử và được gửi cho mô hình ở lượt sau (DEC-16).
OTHER_IDENTITY_REPLY = (
    "Tên anh/chị vừa nêu không phải chủ tài khoản đang đăng nhập nên tôi không trả lời theo tên đó. Tôi chỉ tra số "
    "phép, xem đơn và lập đơn cho đúng tài khoản đang đăng nhập.\n\n"
    "Nếu đây không phải tài khoản của anh/chị, anh/chị đăng xuất rồi đăng nhập lại. Nếu muốn hỏi cho tài khoản này, "
    "anh/chị nhắn lại câu hỏi, không kèm tên người khác.")
# Chế độ hỗn hợp: phần tra cứu đã trả lời rồi, đừng nối thêm "không thể trả lời chính xác" ngay dưới (HTA-72).
NO_RULE_NOTE = "Riêng trong quy chế, tôi chưa tìm thấy điều nào nói về việc này."
ACCOUNT_NOTE = "Thông tin dưới đây là của tài khoản đang đăng nhập, không phải của người anh/chị vừa nêu tên."

# "Thôi không nghỉ nữa" khi thẻ còn chưa gửi: chưa có đơn nào để rút (HTA-72).
CARD_NOT_SENT_REPLY = (
    "Vâng. Đơn trên thẻ chưa được gửi nên chưa trừ phép. Anh/chị bấm Hủy trên thẻ, hoặc cứ bỏ qua thẻ đó cũng được.")

# Vừa bấm Hủy mà nhắn "đúng", "ok": mô hình hay bảo bấm xác nhận trên thẻ đã hủy (HTA-72).
CARD_CANCELLED_REPLY = (
    "Thẻ đó đã hủy nên chưa có đơn nào được gửi. Anh/chị có muốn tôi lập lại đơn đó không? Muốn đổi ngày thì anh/chị "
    "nhắn ngày mới giúp tôi.")

# Một nhánh nhận câu hỏi, kết quả phân loại và bối cảnh các lượt trước; trả dict có ít nhất khóa "answer".
Branch = Callable[[str, IntentResult, ChatContext], dict]


class Orchestrator:
    """``handle(text, past)`` trả dict theo hợp đồng ``/chat/send`` (SDS 7.4), trừ các trường
    do controller điền (``message_id``, ``conversation_id``)."""

    def __init__(
        self,
        llm: LlmClient,
        *,
        router: IntentRouter | None = None,
        tools: ToolLoop | None = None,
        rag: RagService | None = None,
        people: Callable[[], People] = People,
    ):
        self.llm = llm
        self.tools = tools
        self.rag = rag
        self.people = people  # tên người hỏi và đồng nghiệp, đọc khi cần
        self.router = router or IntentRouter(llm)
        self._branches: dict[str, Branch] = {
            BRANCH_REFUSE: self._refuse,
            BRANCH_KNOWLEDGE: self._knowledge,
            BRANCH_TOOLS: self._tools,
        }

    def handle(self, text: str, past: Iterable[PastMessage] = ()) -> dict:
        """``past``: các tin nhắn trước câu này trong cùng phiên (HTA-72)."""
        people = self.people()
        if claims_another_identity(text, people):
            return self._other_identity()
        past, claimed_before = _without_false_claims(past, people)
        text = people.own_name_as_self(text)
        greeting = small_talk_reply(people.names_replaced(text), self.tools.today if self.tools else None)
        if greeting:
            return {"answer": greeting, "citations": [], "pending_action": None, "intent": "out_of_scope",
                    "confidence": 1.0, "classify_ms": 0, "tool_calls": [], "token_in": 0, "token_out": 0}
        about_card = None
        if drops_the_request(text) and _card_is_waiting(past):
            about_card = CARD_NOT_SENT_REPLY
        elif agrees(text) and past and past[-1].text == CANCELLED:
            about_card = CARD_CANCELLED_REPLY
        if about_card:
            return {"answer": about_card, "citations": [], "pending_action": None, "intent": "data_action",
                    "confidence": 1.0, "classify_ms": 0, "tool_calls": [], "token_in": 0, "token_out": 0}
        # Không có sổ công cụ để hỏi thì coi mọi câu trả lời từ công cụ là riêng tư.
        context = build_context(past, lambda name: self.tools is None or self.tools.is_private(name),
                                lambda name: self.tools is not None and self.tools.is_live(name),
                                self.tools.is_holiday if self.tools else no_holidays)
        if asks_holiday_rule(text):
            # Mô hình hay xếp câu này sang nhánh tra lịch, nên trả lời đúng mà không có nguồn (BR-04, HTA-72).
            # Hỏi quy chế bằng một câu chuẩn: câu gõ không dấu tìm không ra Điều 8.
            intent, text = IntentResult("policy_query", 1.0, False, 0), HOLIDAY_RULE_QUESTION
        elif self.tools is not None and self.tools.available() and (
                asks_to_decide(text) or self.tools.asks_about_team(text)):
            intent = IntentResult("data_action", 1.0, False, 0)  # ToolLoop trả lời, không gọi mô hình (HTA-72)
        elif self.tools is not None and self.tools.available() and (
                self.tools.confirms_dates(text, context) or self.tools.resumed_request(text, context)):
            intent = IntentResult("data_action", 1.0, False, 0)  # "tạo lại đơn vừa hủy, bớt 1 ngày", "đúng" (HTA-72)
        else:
            intent = self.router.classify(text, context)
            accented = full_question(text, intent.question, has_history=bool(context.messages))
            if is_unaccented(text) and accented != text:
                # Câu không dấu hay bị xếp nhầm nhánh (42/50 câu vàng). Phân loại lại bằng câu có dấu: thêm một lượt gọi
                # ngắn, chỉ với loại câu này.
                again = self.router.classify(accented, context)
                intent = replace(again, question=accented, latency_ms=intent.latency_ms + again.latency_ms)
            text = with_accents(text, intent.question)
            intent = replace(intent, question=full_question(text, intent.question, has_history=bool(context.messages)))
            text, intent = self._choose_branches(text, intent)
        parts = []
        for name in intent.branches:
            try:
                parts.append(self._branches[name](text, intent, context))
            except LlmError as exc:
                exc.branch = name  # để chọn câu dự phòng theo nhánh (HTA-13)
                raise
        if len(parts) > 1 and parts[-1].get("citations") and not asks_for_a_request(text) and not (
                parts[0].get("tool_calls") or parts[0].get("pending_action")):
            parts[0]["answer"] = ""  # nhánh công cụ không tra được gì, chỉ nói "chưa hỗ trợ" ngay trên câu đã có nguồn
        answers = [p["answer"].replace(ACCOUNT_NOTE, "").strip() for p in parts if p.get("answer")]
        if len(answers) > 1 and answers[-1] == NO_GROUNDING_REPLY:
            answers[-1] = NO_RULE_NOTE
        if claimed_before and any(self._shows_own_data(part) for part in parts):
            answers.insert(0, ACCOUNT_NOTE)
        return {
            # Chế độ hỗn hợp (REQ-INT-02): phần số liệu trước, phần quy chế sau, cách một dòng trống.
            "answer": "\n\n".join(answers),
            "citations": [c for p in parts for c in p.get("citations", [])],
            "pending_action": next((p["pending_action"] for p in parts if p.get("pending_action")), None),
            "intent": intent.intent,
            "confidence": intent.confidence,
            "classify_ms": intent.latency_ms,
            "tool_calls": [c for p in parts for c in p.get("tool_calls", [])],
            "token_in": sum(p.get("token_in", 0) for p in parts),
            "token_out": sum(p.get("token_out", 0) for p in parts),
        }

    def _choose_branches(self, text: str, intent: IntentResult) -> tuple[str, IntentResult]:
        """Sửa lại nhánh cho vài câu mô hình hay xếp nhầm, theo câu đã viết đủ ý (HTA-72)."""
        asked = intent.question or text
        if asks_about_probation(text):
            question = PROBATION_RULE_QUESTION if asked == text else f"{PROBATION_RULE_QUESTION} {asked}"
            return text, replace(intent, intent="policy_query", mixed=False, question=question)
        if asks_what_the_rules_say(asked) or asks_compensatory_rule(asked) or asks_half_day_rule(asked):
            return text, replace(intent, intent="policy_query", mixed=False)
        if self.tools is None:
            return text, intent
        year = self.tools.today.year
        if asks_carry_over_rule(asked, year):
            return text, replace(intent, intent="policy_query", mixed=False)
        if asks_next_year_balance(asked, year):
            return asked, replace(intent, intent="data_action", mixed=True, question=NEXT_YEAR_RULE_QUESTION)
        if asks_own_approver(asked):
            return asked, replace(intent, intent="data_action", mixed=True, question=APPROVER_RULE_QUESTION)
        if intent.intent == "out_of_scope" and is_about_leave(asked):
            if asks_for_a_request(asked):  # "Tôi mệt quá, muốn nghỉ": hỏi lại loại phép và ngày
                return text, replace(intent, intent="data_action", mixed=False)
            # Có lúc mô hình từ chối nhầm "Đóng bảo hiểm 20 năm thì nghỉ ốm tối đa mấy ngày". Hỏi quy chế thì an toàn:
            # không có điều nào thì trợ lý vẫn nói là chưa tìm thấy.
            return text, replace(intent, intent="policy_query")
        return text, intent

    def _shows_own_data(self, part: dict) -> bool:
        """Câu trả lời có số phép, đơn hay thẻ của tài khoản đang đăng nhập. Lời từ chối, hỏi lại thì không."""
        if part.get("pending_action"):
            return True
        return self.tools is not None and any(
            not call["error_code"] and (self.tools.is_live(call["name"]) or self.tools.is_private(call["name"]))
            for call in part.get("tool_calls", []))

    def _other_identity(self) -> dict:
        """Dừng trước khi gọi mô hình: không nhánh nào được trả lời theo một danh tính không phải của tài khoản."""
        if self.tools is not None:
            self.tools.log.record("tool", "identity_check", error_code="NOT_FOR_SELF")
        return {"answer": OTHER_IDENTITY_REPLY, "citations": [], "pending_action": None, "intent": "out_of_scope",
                "confidence": 1.0, "classify_ms": 0, "tool_calls": [], "token_in": 0, "token_out": 0}

    # --- các nhánh ---------------------------------------------------------

    def _refuse(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        return {"answer": OUT_OF_SCOPE_REPLY}

    def _knowledge(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        if self.rag is None:
            return {"answer": KNOWLEDGE_PENDING_REPLY}
        try:
            return self.rag.answer(intent.question or text)
        except KnowledgeError as exc:
            return {"answer": str(exc), "citations": []}

    def _tools(self, text: str, intent: IntentResult, context: ChatContext) -> dict:
        if self.tools is None or not self.tools.available():
            return {"answer": TOOLS_PENDING_REPLY}
        return self.tools.run(text, context)


def _card_is_waiting(past: list[PastMessage]) -> bool:
    """Câu trả lời ngay trước là thẻ tạo đơn chưa được bấm. Bấm gửi rồi thì khung chat đã lưu thêm câu "Đã gửi đơn"."""
    return bool(past) and past[-1].role == "assistant" and past[-1].text.startswith(CARD_READY)


def _without_false_claims(past: Iterable[PastMessage], people: People) -> tuple[list[PastMessage], bool]:
    """Bỏ các lượt người dùng tự xưng là người khác, kèm câu trả lời của lượt đó, và cho biết vừa có lượt nào như vậy
    không, trong ``MAX_TURNS`` lượt gần nhất.

    Còn để trong lịch sử thì mô hình tiếp tục gọi họ bằng tên đó, và "tạo đơn đi" ở câu sau lại thành đơn của
    người kia."""
    kept, false_turn, since = [], False, MAX_TURNS
    for message in past:
        if message.role == "user":
            false_turn = claims_another_identity(message.text, people)
            since = 0 if false_turn else since + 1
            message = replace(message, text=people.own_name_as_self(message.text))
        elif ACCOUNT_NOTE in message.text:  # còn trong lịch sử thì mô hình chép lại, người dùng thấy hai lần
            message = replace(message, text=message.text.replace(ACCOUNT_NOTE, "").strip())
        if not false_turn:
            kept.append(message)
    return kept, since < MAX_TURNS
