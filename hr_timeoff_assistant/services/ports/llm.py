"""HTA-9: lớp trừu tượng gọi mô hình ngôn ngữ (SDS mục 5.1).

Toàn module chỉ nói chuyện với mô hình qua ``LlmClient``. Đổi nhà cung cấp là
viết thêm một lớp con rồi ``register_provider()``; phần còn lại không đổi.

Phần trong tệp này KHÔNG phụ thuộc nhà cung cấp:
- giao diện ``LlmClient`` (classify, generate, embed) và định dạng kết quả;
- các lỗi có mã (dùng cho câu dự phòng, SDS mục 9.1 và phụ lục mã lỗi);
- quy tắc thử lại: chỉ thử lại 1 lần khi quá thời gian chờ (MAX_RETRY = 1);
- ``FakeLlmClient`` cho toàn bộ bộ kiểm thử (NFR-16: không cần internet, không tốn token).

Cài đặt cho nhà cung cấp thật nằm ở ``adapters/`` (DeepSeek cho chat: DEC-15). Embedding của nhánh tra
quy chế đi qua cổng riêng ``ports/embedding.py`` (DEC-18). SDK của nhà cung cấp chỉ được import trong lớp
cài đặt đó, không import ở nơi khác (AGENTS.md mục 3).
"""

from __future__ import annotations

import json
import math
from abc import ABC, abstractmethod
from typing import Any, Callable, Iterable

INTENT_LABELS = ("policy_query", "data_action", "out_of_scope")
FALLBACK_INTENT = "out_of_scope"
MESSAGE_ROLES = ("user", "assistant", "tool")

# Hai dòng ngăn khi câu cần phân loại có kèm các lượt trước (HTA-72). Prompt dưới đây nhắc tới chúng.
PREVIOUS_TURNS = "Hội thoại trước đó:"
CURRENT_QUESTION = "Câu cần phân loại:"

# Prompt phân loại ý định (SDS 5.2). Nằm ở cổng vì lớp cài đặt ở adapters/ (DeepSeek, OpenAI) cần
# dùng làm system prompt mà không được import tầng application (DEC-14, HTA-62).
CLASSIFY_PROMPT = """\
Bạn là bộ phân loại ý định cho trợ lý nghỉ phép của một doanh nghiệp Việt Nam.
Đọc câu hỏi của nhân viên và trả về DUY NHẤT một đối tượng JSON:
{"intent": "<nhãn>", "confidence": <số thực 0-1>, "question": "<câu viết lại, hoặc chuỗi rỗng>"}

Ba nhãn hợp lệ:
- policy_query : hỏi về quy định, chế độ, điều kiện, thủ tục nghỉ phép.
                 Ví dụ: "nghỉ cưới mấy ngày", "nghỉ ốm cần giấy gì",
                 "nghỉ việc thì phép còn lại có được trả tiền không",
                 "liên hệ phòng nhân sự thế nào", "quy chế có nói về thưởng không".
- data_action  : tra cứu hoặc thao tác trên dữ liệu nghỉ phép trong hệ thống:
                 số dư và đơn nghỉ của người hỏi, đơn chờ người hỏi duyệt,
                 lịch nghỉ của đồng nghiệp cùng phòng, danh sách các loại
                 nghỉ phép hiện có, ngày lễ trên lịch công ty, một khoảng
                 ngày cụ thể thì mất mấy ngày phép, một ngày, một dịp lễ,
                 ngày nghỉ bù hay ngày cuối tuần có bị trừ phép không.
                 Ví dụ: "tôi còn mấy ngày phép", "tạo đơn nghỉ thứ hai",
                 "đơn của tôi duyệt chưa", "mai nhóm mình ai vắng mặt",
                 "sắp tới được nghỉ lễ ngày nào", "Tết 2027 nghỉ mấy ngày",
                 "nghỉ từ 31/12 đến 04/01 thì mất mấy ngày phép", "liệt kê các loại phép",
                 "nghỉ ngày 01/01 có bị trừ phép năm không", "nghỉ Tết có mất phép không",
                 "có nên duyệt đơn của An không", "từ chối đơn của An giúp tôi".
- out_of_scope : mọi chủ đề khác, kể cả lương, hợp đồng, kỷ luật.

Nếu câu hỏi chứa cả yếu tố quy định và yếu tố dữ liệu cá nhân, trả về
data_action và đặt confidence dưới 0.8 để hệ thống chạy thêm nhánh tri thức.
Có thể có phần "Hội thoại trước đó:". Chỉ dùng phần đó để hiểu câu nối tiếp, và chỉ phân loại câu nằm sau
dòng "Câu cần phân loại:". Câu trả lời ngắn cho điều trợ lý vừa hỏi ("phép năm", "thứ hai", "đúng rồi")
hoặc câu hỏi tiếp ("thế còn tháng sau?") nhận nhãn của việc đang nói tới. Câu chỉ xin nghỉ, chọn loại
phép, nêu ngày hay hỏi ngày lễ có bị trừ phép không thì không có yếu tố quy định, confidence từ 0.8 trở
lên. Câu mới chuyển sang chủ đề khác thì phân loại theo chủ đề mới.
"question" dùng để tìm trong quy chế: viết lại câu cần phân loại thành một câu tiếng Việt có dấu, đủ ý khi đọc
một mình. Câu gõ không dấu thì luôn phải viết lại, kể cả khi nhãn là out_of_scope: chỉ thêm dấu, giữ nguyên
từng chữ. Có "Hội thoại trước đó:" mà câu hỏi không nhắc lại
loại nghỉ hay việc đang nói tới thì phải viết thêm vào: trước đó hỏi nghỉ thai sản, nay hỏi "sinh đôi thì sao?" thì
viết "Sinh đôi thì nghỉ thai sản được bao lâu?"; trước đó hỏi nghỉ cưới, nay hỏi "cần giấy gì không?" thì viết "Nghỉ
cưới cần nộp giấy tờ gì?". Không thêm ý người dùng không hỏi, không trả lời câu hỏi. Câu đã có dấu và đủ ý thì để
chuỗi rỗng "".
Không giải thích. Không thêm chữ nào ngoài JSON."""


# ------------------------------------------------------------------ lỗi


class LlmError(Exception):
    """Lỗi chung khi gọi nhà cung cấp. ``code`` khớp phụ lục mã lỗi của SDS."""

    code = "PROVIDER_ERROR"
    retryable = False


class LlmNotConfigured(LlmError):
    """Chưa cấu hình khóa API hoặc nhà cung cấp. Không gọi mạng."""

    code = "PROVIDER_NOT_CONFIGURED"


class LlmAuthError(LlmError):
    """Nhà cung cấp từ chối khóa (401/403). Không thử lại."""

    code = "PROVIDER_ERROR"


class LlmRateLimited(LlmError):
    """Nhà cung cấp trả 429. Không thử lại ngay; nơi gọi tạm dừng (SDS 9.1)."""

    code = "PROVIDER_RATE_LIMITED"


class LlmTimeout(LlmError):
    """Quá TIMEOUT giây (NFR-04). Được thử lại đúng 1 lần."""

    code = "PROVIDER_TIMEOUT"
    retryable = True


class LlmBadResponse(LlmError):
    """Nhà cung cấp trả dữ liệu không đọc được (ví dụ arguments không phải JSON)."""

    code = "PROVIDER_ERROR"


# ------------------------------------------------------------------ giao diện


class LlmClient(ABC):
    """Giao diện duy nhất để gọi mô hình. Lớp con cài ba phương thức ``_classify``,
    ``_generate``, ``_embed``; lớp cha lo kiểm tra đầu vào, thử lại và chuẩn hóa đầu ra."""

    TIMEOUT = 20  # giây, NFR-04
    MAX_RETRY = 1  # chỉ thử lại khi quá thời gian chờ
    # Ngưỡng tương đồng khi lớp này làm cổng ``Embedder``: 0,62 cho text-embedding-3-small (POC-12).
    min_score = 0.62

    # --- API công khai -------------------------------------------------

    def classify(self, text: str, labels: Iterable[str] = INTENT_LABELS) -> dict:
        """Trả ``{'intent': str, 'confidence': float}``. Nhãn lạ hoặc JSON hỏng
        thì trả ``out_of_scope`` (SDS 5.2: chọn phương án an toàn thay vì đoán)."""
        labels = tuple(labels)
        raw = self._with_retry(lambda: self._classify(text, labels))
        return coerce_intent(raw, labels)

    def generate(self, system: str, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """Trả ``{'text': str, 'tool_call': dict | None, 'token_in': int, 'token_out': int}``.

        ``tool_call`` (nếu có) là ``{'name': str, 'arguments': dict, 'call_id': str}``;
        ``arguments`` luôn là dict, đã parse từ chuỗi JSON nếu nhà cung cấp trả chuỗi.
        Tham số này vẫn là dữ liệu KHÔNG tin cậy: ToolRegistry phải kiểm JSON Schema."""
        check_messages(messages)
        raw = self._with_retry(lambda: self._generate(system, messages, tools or None))
        return normalize_generate_result(raw)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Trả một vector cho mỗi đoạn văn, cùng thứ tự đầu vào."""
        texts = list(texts)
        if not texts:
            return []
        vectors = self._with_retry(lambda: self._embed(texts))
        if len(vectors) != len(texts):
            raise LlmBadResponse(f"Nhận {len(vectors)} vector cho {len(texts)} đoạn văn.")
        return [list(map(float, v)) for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        """Vector của một câu hỏi. Mặc định mã hóa như một đoạn văn, đúng với mô hình của OpenAI."""
        return self.embed([text])[0]

    # --- lớp con cài đặt ------------------------------------------------

    @abstractmethod
    def _classify(self, text: str, labels: tuple[str, ...]) -> str | dict:
        """Trả JSON thô (chuỗi hoặc dict) có ``intent`` và ``confidence``."""

    @abstractmethod
    def _generate(self, system: str, messages: list[dict], tools: list[dict] | None) -> dict:
        """Trả dict có ``text``, ``tool_call`` (arguments có thể là chuỗi JSON), ``token_in``, ``token_out``."""

    @abstractmethod
    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Trả danh sách vector."""

    # --- thử lại ----------------------------------------------------------

    def _with_retry(self, fn: Callable[[], Any]) -> Any:
        attempt = 0
        while True:
            try:
                return fn()
            except LlmError as exc:
                if not exc.retryable or attempt >= self.MAX_RETRY:
                    raise
                attempt += 1


# ------------------------------------------------------------------ tiện ích dùng chung


def coerce_intent(raw: str | dict | None, labels: Iterable[str] = INTENT_LABELS) -> dict:
    """Đọc kết quả phân loại một cách phòng thủ (REQ-INT-01)."""
    labels = tuple(labels)
    fallback = FALLBACK_INTENT if FALLBACK_INTENT in labels else (labels[-1] if labels else FALLBACK_INTENT)
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except ValueError:
            return {"intent": fallback, "confidence": 0.0}
    if not isinstance(data, dict) or data.get("intent") not in labels:
        return {"intent": fallback, "confidence": 0.0}
    try:
        conf = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    if math.isnan(conf):
        conf = 0.0
    result = {"intent": data["intent"], "confidence": min(max(conf, 0.0), 1.0)}
    question = data.get("question")
    if isinstance(question, str) and question.strip():
        result["question"] = question.strip()  # chỉ là gợi ý: domain/question_text.py quyết định có dùng không
    return result


def parse_tool_arguments(raw: str | dict | None) -> dict:
    """``arguments`` của OpenAI là chuỗi JSON, của Claude là object: đưa về dict."""
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise LlmBadResponse(f"Tham số công cụ không phải JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise LlmBadResponse("Tham số công cụ phải là object JSON.")
    return data


def normalize_generate_result(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise LlmBadResponse("Kết quả generate phải là dict.")
    call = raw.get("tool_call")
    tool_call = None
    if call:
        name = call.get("name")
        if not isinstance(name, str) or not name:
            raise LlmBadResponse("Lời gọi công cụ thiếu tên.")
        tool_call = {
            "name": name,
            "arguments": parse_tool_arguments(call.get("arguments")),
            "call_id": str(call.get("call_id") or ""),
        }
    return {
        "text": str(raw.get("text") or ""),
        "tool_call": tool_call,
        "token_in": int(raw.get("token_in") or 0),
        "token_out": int(raw.get("token_out") or 0),
    }


def check_messages(messages: list[dict]) -> None:
    """Lịch sử hội thoại gửi cho mô hình: mỗi phần tử có ``role`` hợp lệ và ``content`` là chuỗi."""
    if not isinstance(messages, list):
        raise ValueError("messages phải là list.")
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict) or msg.get("role") not in MESSAGE_ROLES:
            raise ValueError(f"messages[{i}] có role không hợp lệ.")
        if not isinstance(msg.get("content"), str):
            raise ValueError(f"messages[{i}].content phải là chuỗi.")
