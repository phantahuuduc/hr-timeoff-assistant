"""Kiểm thử HTA-16 — RagService và tích hợp Orchestrator._knowledge (Python thuần, không cần Odoo).

Truy vết: HTA-16 → REQ-RAG-03, REQ-RAG-04, REQ-RAG-05, BR-04, BR-05, DEC-17, DEC-18
→ SDS 5.2, 5.3.3, 7.4 → T-RAG-01, T-RAG-02.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest services.tests.test_rag_service
"""

from __future__ import annotations

import unittest

from ..adapters.fake_knowledge import FakeKnowledgeIndex
from ..adapters.fake_llm import FakeLlmClient
from ..application.embedding_service import EmbeddingService
from ..application.intent_router import OUT_OF_SCOPE_REPLY
from ..application.orchestrator import TOOLS_PENDING_REPLY, Orchestrator
from ..application.rag_service import (
    DEFAULT_TOP_K,
    NO_DOCUMENTS_REPLY,
    NO_GROUNDING_REPLY,
    RagService,
)
from ..ports.knowledge import KnowledgeError, KnowledgeHit, KnowledgeItem, PolicySource
from ..ports.llm import LlmNotConfigured


class _RecordingIndex(FakeKnowledgeIndex):
    def __init__(self, hits=None, *, fail_with: KnowledgeError | None = None):
        super().__init__(fail_with=fail_with)
        self._preset_hits = hits
        self.search_calls: list[tuple[list[int], int]] = []

    def search(self, vector, document_ids, k=5):
        allowed = list(document_ids)
        self.search_calls.append((allowed, k))
        if self.fail_with:
            raise self.fail_with
        if self._preset_hits is not None:
            return list(self._preset_hits)[:k]
        return super().search(vector, allowed, k=k)


class _ModelEmbedder:
    """Giả lập mô hình embedding có embed_query() và ngưỡng min_score riêng (DEC-18)."""

    def __init__(self, min_score: float = 0.85):
        self.min_score = min_score
        self.calls: list[str] = []

    def embed(self, texts):
        self.calls.append("embed")
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, question):
        self.calls.append("embed_query")
        return [1.0, 0.0]


def _item(doc_id=10, chunk_index=0, section="Điều 5. Nghỉ kết hôn", text="Được nghỉ 03 ngày.", page=0):
    source = PolicySource(doc_id, "Quy chế nghỉ phép 2027", "leave", "2027-01-01")
    return KnowledgeItem(source=source, chunk_index=chunk_index, section_title=section, text=text, page=page)


class TestRagService(unittest.TestCase):
    def _service(self, llm, index, allowed_ids=(10,), *, min_score=None, embedding=None):
        embed_svc = embedding if embedding is not None else EmbeddingService(llm, sleep=lambda _: None)
        return RagService(llm, embed_svc, index, lambda: allowed_ids, k=DEFAULT_TOP_K, min_score=min_score)

    def test_no_allowed_documents_skips_embed_and_llm(self):
        llm = FakeLlmClient(replies=["Không được gọi"])
        index = _RecordingIndex()
        result = self._service(llm, index, allowed_ids=()).answer("Nghỉ cưới mấy ngày?")
        self.assertEqual(result["answer"], NO_DOCUMENTS_REPLY)
        self.assertEqual(result["citations"], [])
        self.assertEqual((result["token_in"], result["token_out"]), (0, 0))
        self.assertEqual(llm.calls, [])
        self.assertEqual(index.search_calls, [])

    def test_uses_embed_query_and_embedder_min_score(self):
        """DEC-18: gọi embed_query() và dùng ngưỡng min_score của mô hình khi không truyền đè."""
        embedder = _ModelEmbedder(min_score=0.85)
        llm = FakeLlmClient(replies=["Câu trả lời bị cấm"])
        index = _RecordingIndex(hits=[KnowledgeHit(_item(), score=0.80)])

        result = self._service(
            llm, index, allowed_ids=(10,), embedding=EmbeddingService(embedder, sleep=lambda _: None)
        ).answer("Câu hỏi ngoài quy chế?")

        self.assertEqual(embedder.calls, ["embed_query"])
        self.assertEqual(result["answer"], NO_GROUNDING_REPLY)
        self.assertEqual(result["citations"], [])
        self.assertEqual(llm.calls, [])

    def test_below_threshold_refuses_without_calling_generate(self):
        """T-RAG-02: dưới ngưỡng tương đồng của mô hình thì từ chối, không gọi llm.generate."""
        llm = FakeLlmClient(replies=["Câu trả lời bị cấm"])
        index = _RecordingIndex(hits=[KnowledgeHit(_item(), score=0.61)])
        result = self._service(llm, index, allowed_ids=(10,)).answer("Công ty có cấp cổ phiếu không?")
        self.assertEqual(result["answer"], NO_GROUNDING_REPLY)
        self.assertEqual(result["citations"], [])
        self.assertEqual([kind for kind, _ in llm.calls], ["embed"])
        self.assertEqual(index.search_calls, [([10], 5)])

    def test_grounded_answer_returns_citations_with_chunk_index_and_tokens(self):
        """T-RAG-01: lọc đúng ngưỡng, trả câu trả lời kèm nguồn có chunk_index và URL mở tài liệu."""
        llm = FakeLlmClient(replies=["Nhân viên kết hôn được nghỉ 03 ngày hưởng lương [1]."])
        high_hit = KnowledgeHit(_item(doc_id=10, chunk_index=2, page=3), score=0.88)
        low_hit = KnowledgeHit(_item(doc_id=11, chunk_index=1, text="Đoạn không liên quan."), score=0.45)
        index = _RecordingIndex(hits=[high_hit, low_hit])

        result = self._service(llm, index, allowed_ids=(10, 11)).answer("Nghỉ kết hôn được mấy ngày?")

        self.assertEqual(index.search_calls, [([10, 11], 5)])
        self.assertEqual([kind for kind, _ in llm.calls], ["embed", "generate"])
        self.assertIn("03 ngày", result["answer"])
        self.assertGreater(result["token_in"], 0)
        self.assertGreater(result["token_out"], 0)
        self.assertEqual(len(result["citations"]), 1)
        citation = result["citations"][0]
        self.assertEqual(citation["document_id"], 10)
        self.assertEqual(citation["chunk_index"], 2)
        self.assertEqual(citation["vector_id"], "doc10_c2")
        self.assertEqual(citation["title"], "Quy chế nghỉ phép 2027")
        self.assertEqual(citation["section_title"], "Điều 5. Nghỉ kết hôn")
        self.assertEqual(citation["page"], 3)
        self.assertEqual(citation["score"], 0.88)
        self.assertEqual(citation["url"], "/odoo/hr.timeoff.assistant.document/10")

    def test_model_sentinel_or_empty_reply_becomes_refusal(self):
        for reply in ("", "   ", "CHUA_CO_CAN_CU"):
            llm = FakeLlmClient(replies=[reply])
            index = _RecordingIndex(hits=[KnowledgeHit(_item(), score=0.9)])
            result = self._service(llm, index).answer("Câu hỏi khó")
            self.assertEqual(result["answer"], NO_GROUNDING_REPLY)
            self.assertEqual(result["citations"], [])

    def test_prompt_label_never_reaches_the_user(self):
        """HTA-72: DeepSeek chép nhãn "NGỮ CẢNH" của lời dặn vào câu trả lời, 12/12 lần với câu dưới."""
        for reply, expected in (
            ("- Được nghỉ 3 ngày [2].\n- NGỮ CẢNH không nêu có lương hay không.",
             "- Được nghỉ 3 ngày [2].\n- Quy chế không nêu có lương hay không."),
            ("Không có quy định riêng trong NGỮ CẢNH; phải báo trước 5 ngày [1].",
             "Không có quy định riêng trong quy chế; phải báo trước 5 ngày [1]."),
            ("Nghỉ 3 ngày [1]. Phần ngữ cảnh được cung cấp không nói về thưởng.",
             "Nghỉ 3 ngày [1]. Quy chế không nói về thưởng."),
            ("Quy chế trong NGỮ CẢNH không nêu.", "Quy chế không nêu."),
        ):
            with self.subTest(reply):
                llm = FakeLlmClient(replies=[reply])
                index = _RecordingIndex(hits=[KnowledgeHit(_item(), score=0.9)])
                result = self._service(llm, index).answer("Bố tôi mất thì được nghỉ mấy ngày, có lương không?")
                self.assertEqual(result["answer"], expected)
                self.assertEqual(len(result["citations"]), 1)


class TestOrchestratorRagIntegration(unittest.TestCase):
    def test_policy_query_delegates_to_rag(self):
        llm = FakeLlmClient(
            intents={"Nghỉ cưới mấy ngày?": ("policy_query", 0.95)},
            replies=["Được nghỉ 03 ngày [1]."],
        )
        index = _RecordingIndex(hits=[KnowledgeHit(_item(doc_id=7), score=0.85)])
        rag = RagService(llm, EmbeddingService(llm, sleep=lambda _: None), index, lambda: [7])
        result = Orchestrator(llm, rag=rag).handle("Nghỉ cưới mấy ngày?")
        self.assertEqual(result["intent"], "policy_query")
        self.assertIn("03 ngày", result["answer"])
        self.assertEqual(len(result["citations"]), 1)
        self.assertEqual(result["citations"][0]["url"], "/odoo/hr.timeoff.assistant.document/7")

    def test_knowledge_error_returns_friendly_message(self):
        llm = FakeLlmClient(intents=lambda _: ("policy_query", 0.95))
        index = _RecordingIndex(fail_with=KnowledgeError("Kho quy chế tạm thời gián đoạn."))
        rag = RagService(llm, EmbeddingService(llm, sleep=lambda _: None), index, lambda: [7])
        result = Orchestrator(llm, rag=rag).handle("Nghỉ cưới mấy ngày?")
        self.assertEqual(result["answer"], "Kho quy chế tạm thời gián đoạn.")
        self.assertEqual(result["citations"], [])

    def test_lazy_embedding_failure_only_affects_knowledge_branch(self):
        def missing_openai():
            raise LlmNotConfigured("Chưa cấu hình OPENAI_API_KEY.")

        llm = FakeLlmClient(intents={
            "Lương tháng này?": ("out_of_scope", 0.95),
            "Còn mấy ngày phép?": ("data_action", 0.95),
            "Nghỉ cưới mấy ngày?": ("policy_query", 0.95),
        })
        rag = RagService(llm, missing_openai, _RecordingIndex(), lambda: [7])
        orch = Orchestrator(llm, rag=rag)

        self.assertEqual(orch.handle("Lương tháng này?")["answer"], OUT_OF_SCOPE_REPLY)
        self.assertEqual(orch.handle("Còn mấy ngày phép?")["answer"], TOOLS_PENDING_REPLY)
        with self.assertRaises(LlmNotConfigured) as ctx:
            orch.handle("Nghỉ cưới mấy ngày?")
        self.assertEqual(ctx.exception.branch, "knowledge")


if __name__ == "__main__":
    unittest.main()
