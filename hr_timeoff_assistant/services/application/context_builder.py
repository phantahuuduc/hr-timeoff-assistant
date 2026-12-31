"""Bối cảnh các lượt trước, để trợ lý hiểu câu hỏi nối tiếp (HTA-72, SDS 5.6).

Truy vết: HTA-72 → REQ-CHAT-04, REQ-SEC-05 → SDS 5.6 → T-CHAT-04, T-CHAT-05.

Một lượt là một câu của người dùng cùng câu trả lời của trợ lý. Sáu lượt gần nhất gửi nguyên văn, các
lượt cũ hơn rút thành một dòng liệt kê câu đã hỏi. Việc rút gọn do Python làm: gọi mô hình tóm tắt thì
mỗi tin nhắn tốn thêm một lượt gọi, vượt giới hạn ba lượt của SDS 5.4.3.

Mọi chữ lấy từ lịch sử đều qua ``sanitize`` (HTA-28). Hai loại câu trả lời không gửi lại: câu có họ tên
đồng nghiệp (DEC-16, SDS 5.5), và câu có số liệu đổi theo thời gian như số dư. Dặn mô hình đừng chép số cũ
thì nó vẫn chép (đo với DeepSeek ngày 29/12/2026), nên không đưa số cũ cho nó. Hai loại này được kể lại thành một
lần gọi công cụ có kết quả bị ẩn: viết thành câu trả lời thì mô hình chép luôn câu đó, còn thấy lần trước đã gọi
công cụ thì nó gọi lại. Riêng câu báo vừa gửi đơn thì gửi lại không kèm trạng thái, vì đơn có thể đã được duyệt.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ..domain.date_normalizer import NormalizedDates, continue_dates, normalize_dates
from ..domain.leave_request import SUBMITTED, SUBMITTED_BEFORE
from ..domain.request_edit import IsHoliday, is_a_range_question, no_holidays
from ..ports.conversation import PastMessage
from ..ports.llm import CURRENT_QUESTION, PREVIOUS_TURNS
from .prompt_builder import sanitize

MAX_TURNS = 6  # REQ-CHAT-04
MAX_MESSAGE_CHARS = 800
# Phân loại ý định chỉ cần biết trợ lý vừa hỏi gì; gửi ít để bước này vẫn nhanh.
CLASSIFY_TURNS = 2
MAX_CLASSIFY_MESSAGE_CHARS = 250
SUMMARY_QUESTIONS = 10
MAX_SUMMARY_QUESTION_CHARS = 80

# Mở đầu chung để ``ToolLoop`` nhận ra khi mô hình chép lại ghi chú này làm câu trả lời.
HISTORY_NOTE = "(Ghi chú hệ thống:"
WITHHELD_REPLY = (
    f"{HISTORY_NOTE} trợ lý đã trả lời xong câu này. Nội dung có dữ liệu riêng nên không ghi lại ở đây, không trả "
    "lời lại câu này; người dùng hỏi lại thì gọi lại công cụ.)")
OUTDATED_REPLY = (
    f"{HISTORY_NOTE} trợ lý đã tra và báo số liệu tại lúc đó. Số liệu có thể đã đổi nên không ghi lại ở đây; người "
    "dùng hỏi lại thì gọi lại công cụ.)")
ROLE_NAMES = {"user": "Người dùng", "assistant": "Trợ lý", "tool": "Trợ lý"}


@dataclass(frozen=True)
class ChatContext:
    """Phần của lịch sử được phép gửi cho mô hình, và ngày người dùng đã nêu."""

    messages: tuple[dict, ...] = ()  # cũ trước mới sau, cùng khuôn với ``LlmClient.generate``
    summary: str = ""
    dates: NormalizedDates | None = None

    def for_classifier(self, text: str) -> str:
        """Câu cần phân loại, kèm vài lượt trước. Không có lịch sử thì giữ nguyên câu."""
        users = [i for i, m in enumerate(self.messages) if m["role"] == "user"]
        recent = self.messages[users[-CLASSIFY_TURNS:][0]:] if users else self.messages[-1:]
        if not recent:
            return text
        lines = [f"{ROLE_NAMES[m['role']]}: {_shorten(m['content'], MAX_CLASSIFY_MESSAGE_CHARS)}"
                 for m in recent if "tool_call" not in m]
        return "\n".join([PREVIOUS_TURNS, *lines, CURRENT_QUESTION, text])


EMPTY_CONTEXT = ChatContext()


def build_context(past: Iterable[PastMessage], is_private: Callable[[str], bool],
                  is_live: Callable[[str], bool] = lambda name: False,
                  is_holiday: IsHoliday = no_holidays) -> ChatContext:
    """``past``: tin nhắn trước câu hiện tại, cũ trước mới sau. ``is_private``: công cụ mang tên này có
    trả dữ liệu không được gửi ra ngoài không. ``is_live``: kết quả của nó có sớm lỗi thời không.
    ``is_holiday``: ngày lễ trong lịch công ty, để tính lại lời sửa ở các câu trước đúng như lúc hiện thẻ."""
    turns: list[list[PastMessage]] = []
    for message in past:
        if message.role == "user" or not turns:
            turns.append([])
        turns[-1].append(message)
    older, recent = turns[:-MAX_TURNS], turns[-MAX_TURNS:]

    dates = None
    messages = []
    for message in (m for turn in recent for m in turn):
        if message.role == "user":
            dates = continue_dates(dates, normalize_dates(message.text, message.on), message.text, is_holiday)
        note = _hidden(message, is_private, is_live)
        if note:
            name, call_id = message.tool_names[-1], f"past_{len(messages)}"
            messages += [
                {"role": "assistant", "content": "", "tool_call": {"name": name, "arguments": {}, "call_id": call_id}},
                {"role": "tool", "content": note, "name": name, "call_id": call_id},
            ]
        else:
            text = message.text.replace(SUBMITTED, SUBMITTED_BEFORE) if message.role == "assistant" else message.text
            messages.append({"role": message.role, "content": _shorten(sanitize(text), MAX_MESSAGE_CHARS)})
    return ChatContext(tuple(messages), _summarize(older), dates)


def _hidden(message: PastMessage, is_private: Callable[[str], bool], is_live: Callable[[str], bool]) -> str:
    """Ghi chú thay cho câu trả lời không được gửi lại; rỗng nếu gửi lại được."""
    tools = message.tool_names if message.role == "assistant" else ()
    if is_a_range_question(message.text):
        return ""  # chỉ có ngày do người dùng nêu; giấu đi thì câu đáp "đúng" không còn biết đáp cho câu nào
    if any(is_private(name) for name in tools):
        return WITHHELD_REPLY
    # Chỉ xét công cụ chạy sau cùng: tra số dư rồi mới lập đơn thì câu trả lời là của bước lập đơn, có thể đang
    # hỏi lại loại phép, phải giữ.
    if tools and is_live(tools[-1]):
        return OUTDATED_REPLY
    return ""


def _summarize(turns: list[list[PastMessage]]) -> str:
    """Chỉ nhắc lại câu người dùng đã hỏi: số liệu trong câu trả lời cũ có thể không còn đúng."""
    questions = [m.text for turn in turns for m in turn if m.role == "user"]
    quoted = [f'"{_shorten(sanitize(q), MAX_SUMMARY_QUESTION_CHARS)}"' for q in questions[-SUMMARY_QUESTIONS:]]
    return f"Trước đó người dùng đã hỏi: {'; '.join(quoted)}." if quoted else ""


def _shorten(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else f"{text[:limit - 1].rstrip()}…"
