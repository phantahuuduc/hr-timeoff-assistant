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

from ..ports.llm import FALLBACK_INTENT, INTENT_LABELS, LlmClient

# Câu dài hơn mức này bị cắt trước khi gửi đi phân loại: controller đã chặn ở 2.000 ký tự
# (SDS 7.3), cắt thêm ở đây để chi phí phân loại không phụ thuộc người dùng gõ dài hay ngắn.
MAX_CLASSIFY_CHARS = 1000

# data_action có độ tin cậy dưới ngưỡng này thì chạy thêm nhánh tri thức (REQ-INT-02, SDS 5.2).
MIXED_THRESHOLD = 0.8

# Nhánh xử lý theo nhãn. Orchestrator đọc bảng này, không tự viết lại if/else.
BRANCH_KNOWLEDGE = "knowledge"
BRANCH_TOOLS = "tools"
BRANCH_REFUSE = "refuse"

CLASSIFY_PROMPT = """\
Bạn là bộ phân loại ý định cho trợ lý nghỉ phép của một doanh nghiệp Việt Nam.
Đọc câu hỏi của nhân viên và trả về DUY NHẤT một đối tượng JSON:
{"intent": "<nhãn>", "confidence": <số thực 0-1>}

Ba nhãn hợp lệ:
- policy_query : hỏi về quy định, chế độ, điều kiện, thủ tục nghỉ phép.
                 Ví dụ: "nghỉ cưới mấy ngày", "nghỉ ốm cần giấy gì".
- data_action  : tra cứu hoặc thao tác trên dữ liệu của chính người hỏi.
                 Ví dụ: "tôi còn mấy ngày phép", "tạo đơn nghỉ thứ hai",
                 "đơn của tôi duyệt chưa".
- out_of_scope : mọi chủ đề khác, kể cả lương, hợp đồng, kỷ luật.

Nếu câu hỏi chứa cả yếu tố quy định và yếu tố dữ liệu cá nhân, trả về
data_action và đặt confidence dưới 0.8 để hệ thống chạy thêm nhánh tri thức.
Không giải thích. Không thêm chữ nào ngoài JSON."""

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

    def classify(self, text: str) -> IntentResult:
        cleaned = normalize_text(text)
        if not cleaned:
            # Câu rỗng: không tốn một lượt gọi mô hình.
            return IntentResult(FALLBACK_INTENT, 0.0, False, 0)
        started = self._clock()
        raw = self.llm.classify(cleaned[:MAX_CLASSIFY_CHARS], INTENT_LABELS)
        latency_ms = int(round((self._clock() - started) * 1000))
        intent = raw["intent"]
        confidence = raw["confidence"]
        mixed = intent == "data_action" and confidence < MIXED_THRESHOLD
        return IntentResult(intent, confidence, mixed, latency_ms)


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
