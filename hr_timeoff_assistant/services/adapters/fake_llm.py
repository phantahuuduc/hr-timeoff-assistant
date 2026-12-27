"""Bản giả của cổng LlmClient, dùng cho mọi test (NFR-16)."""

from __future__ import annotations

import hashlib
import math
from typing import Any, Callable, Iterable

from ..ports.llm import CURRENT_QUESTION, FALLBACK_INTENT, LlmClient, LlmError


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
        text = text.rpartition(f"{CURRENT_QUESTION}\n")[2]  # kịch bản chỉ ghi câu hiện tại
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
