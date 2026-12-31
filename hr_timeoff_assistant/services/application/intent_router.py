"""HTA-12: phân loại ý định ba nhãn (SDS 5.2; REQ-INT-01, REQ-INT-02, REQ-INT-03; T-INT-01, T-INT-02).

Mỗi câu hỏi được gán đúng một nhãn trong ``INTENT_LABELS`` để Orchestrator chọn nhánh:

- ``policy_query``  → nhánh tri thức (RAG, HTA-16);
- ``data_action``   → nhánh công cụ (Function Calling, HTA-18);
- ``out_of_scope``  → từ chối lịch sự (REQ-INT-03).

Tệp này là lõi Python thuần: KHÔNG import odoo, chỉ nói chuyện với mô hình qua
``LlmClient`` (AGENTS.md mục 3), nên test chạy không cần Docker.

Lớp cài đặt nhà cung cấp thật (OpenAI, Claude) dùng ``CLASSIFY_PROMPT`` làm system
prompt trong ``_classify``. Kết quả thô đi qua ``coerce_intent`` của ``ports/llm.py``:
JSON hỏng hoặc nhãn lạ đều thành ``out_of_scope`` — chọn phương án an toàn thay vì đoán.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Callable, Iterable

# CLASSIFY_PROMPT nằm ở cổng để lớp cài đặt ở adapters/ dùng được (HTA-62); nhập lại ở đây để mã
# và test cũ vẫn tìm thấy nó cạnh bộ phân loại.
from ..ports.llm import CLASSIFY_PROMPT, FALLBACK_INTENT, INTENT_LABELS, LlmClient  # noqa: F401
from .context_builder import EMPTY_CONTEXT, ChatContext

# Câu dài hơn mức này bị cắt trước khi gửi đi phân loại: controller đã chặn ở 2.000 ký tự
# (SDS 7.3), cắt thêm ở đây để chi phí phân loại không phụ thuộc người dùng gõ dài hay ngắn.
MAX_CLASSIFY_CHARS = 1000

# data_action có độ tin cậy dưới ngưỡng này thì chạy thêm nhánh tri thức (REQ-INT-02, SDS 5.2).
MIXED_THRESHOLD = 0.8

# Nhánh xử lý theo nhãn. Orchestrator đọc bảng này, không tự viết lại if/else.
BRANCH_KNOWLEDGE = "knowledge"
BRANCH_TOOLS = "tools"
BRANCH_REFUSE = "refuse"


# Câu từ chối cho nhãn out_of_scope (REQ-INT-03): ngắn, nêu phạm vi hỗ trợ, gợi ý kênh khác,
# không suy đoán nội dung câu hỏi. HTA-13 (câu dự phòng) có thể chuyển câu này sang fallback.py.
OUT_OF_SCOPE_REPLY = (
    "Xin lỗi, câu này nằm ngoài phạm vi của trợ lý nghỉ phép. "
    "Tôi có thể giúp anh/chị tra quy chế nghỉ phép, xem số ngày phép còn lại, "
    "lập đơn nghỉ và theo dõi trạng thái đơn. "
    "Với câu hỏi về lương, hợp đồng hay kỷ luật, anh/chị vui lòng liên hệ phòng Nhân sự."
)


@dataclass(frozen=True)
class IntentResult:
    """Kết quả phân loại một câu hỏi."""

    intent: str
    confidence: float
    mixed: bool  # True: chạy nhánh công cụ rồi nhánh tri thức (REQ-INT-02)
    latency_ms: int  # thời gian gọi mô hình; HTA-12 yêu cầu dưới 2.000 ms
    question: str = ""  # câu viết lại đủ dấu, đủ ý; rỗng khi câu gốc đã dùng được (HTA-72)

    @property
    def branches(self) -> tuple[str, ...]:
        """Các nhánh Orchestrator phải chạy, theo đúng thứ tự."""
        if self.intent == "policy_query":
            return (BRANCH_KNOWLEDGE,)
        if self.intent == "data_action":
            return (BRANCH_TOOLS, BRANCH_KNOWLEDGE) if self.mixed else (BRANCH_TOOLS,)
        return (BRANCH_REFUSE,)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["branches"] = list(self.branches)
        return data


class IntentRouter:
    """Gọi ``LlmClient.classify`` và chuẩn hóa kết quả thành ``IntentResult``.

    Lỗi của nhà cung cấp (``LlmError``: quá thời gian, 429, chưa cấu hình…) KHÔNG bị nuốt ở
    đây: Orchestrator bắt và trả câu dự phòng theo SDS 9.1, để người dùng biết hệ thống đang
    lỗi thay vì nhận một câu từ chối "ngoài phạm vi" sai sự thật.
    """

    def __init__(self, llm: LlmClient, *, clock: Callable[[], float] = time.monotonic):
        self.llm = llm
        self._clock = clock

    def classify(self, text: str, context: ChatContext = EMPTY_CONTEXT) -> IntentResult:
        """``context``: các lượt trước, để "phép năm" hay "thế còn tháng sau?" không bị coi là lạc đề (HTA-72)."""
        cleaned = normalize_text(text)
        if not cleaned:
            # Câu rỗng: không tốn một lượt gọi mô hình.
            return IntentResult(FALLBACK_INTENT, 0.0, False, 0)
        started = self._clock()
        raw = self.llm.classify(context.for_classifier(cleaned[:MAX_CLASSIFY_CHARS]), INTENT_LABELS)
        latency_ms = int(round((self._clock() - started) * 1000))
        intent = raw["intent"]
        confidence = raw["confidence"]
        mixed = intent == "data_action" and confidence < MIXED_THRESHOLD
        return IntentResult(intent, confidence, mixed, latency_ms, raw.get("question", ""))


def normalize_text(text) -> str:
    """Gộp khoảng trắng thừa; giá trị không phải chuỗi coi như rỗng."""
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())


def evaluate(router: IntentRouter, samples: Iterable[dict]) -> dict:
    """Chấm bộ câu mẫu có nhãn (T-INT-01). Mỗi mẫu là ``{'id', 'question', 'label'}``.

    Trả ``{'total', 'correct', 'accuracy', 'max_latency_ms', 'wrong': [...]}``. Dùng cho
    script đánh giá với mô hình thật (ngưỡng đạt: accuracy ≥ 0,9; độ trễ < 2.000 ms).
    """
    total = correct = max_latency = 0
    wrong = []
    for sample in samples:
        result = router.classify(sample["question"])
        total += 1
        max_latency = max(max_latency, result.latency_ms)
        if result.intent == sample["label"]:
            correct += 1
        else:
            wrong.append({"id": sample.get("id"), "expected": sample["label"], "got": result.intent})
    return {
        "total": total,
        "correct": correct,
        "accuracy": (correct / total) if total else 0.0,
        "max_latency_ms": max_latency,
        "wrong": wrong,
    }
