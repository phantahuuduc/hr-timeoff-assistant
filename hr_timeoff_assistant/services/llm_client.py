"""HTA-9: lớp trừu tượng gọi mô hình ngôn ngữ (SDS mục 5.1).

Toàn module chỉ nói chuyện với mô hình qua ``LlmClient``. Đổi nhà cung cấp là
viết thêm một lớp con rồi ``register_provider()``; phần còn lại không đổi.

Phần trong tệp này KHÔNG phụ thuộc nhà cung cấp:
- giao diện ``LlmClient`` (classify, generate, embed) và định dạng kết quả;
- các lỗi có mã (dùng cho câu dự phòng, SDS mục 9.1 và phụ lục mã lỗi);
- quy tắc thử lại: chỉ thử lại 1 lần khi quá thời gian chờ (MAX_RETRY = 1);
- ``FakeLlmClient`` cho toàn bộ bộ kiểm thử (NFR-16: không cần internet, không tốn token).

Cài đặt cho nhà cung cấp thật (OpenAI, Claude, ...) viết sau khi nhóm chốt lại
DEC-02 theo tư vấn của mentor. SDK của nhà cung cấp chỉ được import trong lớp
cài đặt đó, không import ở nơi khác (AGENTS.md mục 3).
"""

from __future__ import annotations

import hashlib
import json
import math
from abc import ABC, abstractmethod
from typing import Any, Callable, Iterable

INTENT_LABELS = ("policy_query", "data_action", "out_of_scope")
FALLBACK_INTENT = "out_of_scope"
MESSAGE_ROLES = ("user", "assistant", "tool")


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
    return {"intent": data["intent"], "confidence": min(max(conf, 0.0), 1.0)}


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


# ------------------------------------------------------------------ chọn nhà cung cấp

_PROVIDERS: dict[str, type[LlmClient]] = {}


def register_provider(name: str, cls: type[LlmClient]) -> None:
    """Lớp cài đặt nhà cung cấp tự đăng ký, ví dụ ``register_provider('openai', OpenAIClient)``."""
    _PROVIDERS[name.strip().lower()] = cls


def create_llm_client(provider: str | None, *, api_key: str | None = None, **options: Any) -> LlmClient:
    """Tạo client theo cấu hình (biến ``AI_PROVIDER`` hoặc Settings).

    Không gọi mạng. Thiếu khóa hoặc nhà cung cấp chưa có cài đặt thì ném
    ``LlmNotConfigured`` để trả câu "Trợ lý chưa được cấu hình" (SDS 9.1)."""
    name = (provider or "").strip().lower()
    if name == "fake":
        return FakeLlmClient(**options)
    if not name:
        raise LlmNotConfigured("Chưa chọn nhà cung cấp AI.")
    if not api_key:
        raise LlmNotConfigured("Chưa cấu hình khóa API.")
    cls = _PROVIDERS.get(name)
    if cls is None:
        raise LlmNotConfigured(f"Chưa có cài đặt cho nhà cung cấp '{name}' (chờ chốt DEC-02).")
    return cls(api_key=api_key, **options)


# ------------------------------------------------------------------ bản giả cho test


class FakeLlmClient(LlmClient):
    """Trả kịch bản dựng sẵn, không gọi mạng (SDS 11.1, Testing Strategy).

    - ``intents``: dict câu hỏi → nhãn (hoặc ``(nhãn, độ tin cậy)``), hoặc hàm ``text -> nhãn``.
      Câu không có trong kịch bản: ``out_of_scope``.
    - ``replies``: danh sách phản hồi lần lượt cho ``generate``. Mỗi phần tử là chuỗi
      (câu trả lời), dict ``{'tool_call': {...}}`` hoặc ``{'text': ...}``, một ngoại lệ
      ``LlmError`` (để giả lập sự cố), hoặc hàm ``(system, messages, tools) -> phản hồi``.
      Hết kịch bản thì trả ``default_text``.
    - ``fail_with``: ngoại lệ ném ra ở MỌI lần gọi (timeout, 429, khóa sai...).
    - ``calls``: ghi lại mọi lần gọi để test khẳng định.
    """

    def __init__(
        self,
        *,
        intents: dict | Callable[[str], Any] | None = None,
        replies: Iterable[Any] = (),
        default_text: str = "",
        embed_dim: int = 8,
        fail_with: LlmError | None = None,
        api_key: str | None = None,  # nhận để create_llm_client gọi giống lớp thật
    ):
        self.intents = intents if intents is not None else {}
        self.replies = list(replies)
        self.default_text = default_text
        self.embed_dim = embed_dim
        self.fail_with = fail_with
        self.calls: list[tuple[str, dict]] = []

    def _fail(self) -> None:
        if self.fail_with is not None:
            raise self.fail_with

    def _classify(self, text, labels):
        self.calls.append(("classify", {"text": text, "labels": labels}))
        self._fail()
        found = self.intents(text) if callable(self.intents) else self.intents.get(text, FALLBACK_INTENT)
        intent, conf = found if isinstance(found, tuple) else (found, 1.0)
        return {"intent": intent, "confidence": conf}

    def _generate(self, system, messages, tools):
        self.calls.append(("generate", {"system": system, "messages": messages, "tools": tools}))
        self._fail()
        reply = self.replies.pop(0) if self.replies else self.default_text
        if callable(reply) and not isinstance(reply, LlmError):
            reply = reply(system, messages, tools)
        if isinstance(reply, LlmError):
            raise reply
        if isinstance(reply, str):
            reply = {"text": reply}
        token_in = sum(len(m["content"].split()) for m in messages) + len((system or "").split())
        out = dict(reply)
        out.setdefault("text", "")
        out.setdefault("tool_call", None)
        out.setdefault("token_in", token_in)
        out.setdefault("token_out", len(out["text"].split()))
        return out

    def _embed(self, texts):
        self.calls.append(("embed", {"texts": texts}))
        self._fail()
        return [_hash_vector(t, self.embed_dim) for t in texts]


def _hash_vector(text: str, dim: int) -> list[float]:
    """Vector cố định theo nội dung, chuẩn hóa độ dài 1: cùng câu → cùng vector."""
    digest = b""
    counter = 0
    while len(digest) < dim * 4:
        digest += hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
        counter += 1
    raw = [int.from_bytes(digest[i * 4:(i + 1) * 4], "big") / 2**32 - 0.5 for i in range(dim)]
    norm = math.sqrt(sum(x * x for x in raw)) or 1.0
    return [x / norm for x in raw]
