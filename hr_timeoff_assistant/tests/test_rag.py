"""Kiểm thử HTA-16 — hỏi đáp quy chế có trích dẫn và kiểm tra ngưỡng trong Odoo 19.

Truy vết: HTA-16 → REQ-RAG-03, REQ-RAG-04, REQ-RAG-05, BR-04, BR-05, DEC-17, DEC-18
→ SDS 5.2, 5.3.3, 7.4 → T-RAG-01, T-RAG-02.
"""

from odoo.tests import tagged

from ..services.adapters.fake_knowledge import FakeKnowledgeIndex
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.adapters.odoo_conversation import OdooConversationStore
from ..services.application.chat_service import ChatService
from ..services.application.embedding_service import EmbeddingService
from ..services.application.orchestrator import Orchestrator
from ..services.application.rag_service import NO_GROUNDING_REPLY, RagService
from ..services.ports.knowledge import KnowledgeItem, PolicySource
from ..services.ports.llm import LlmNotConfigured
from .common import AssistantCase
from .test_knowledge import docx_bytes


@tagged("post_install", "-at_install", "hta_rag")
class TestRagIntegration(AssistantCase):
    def setUp(self):
        super().setUp()
        attachment = self.env["ir.attachment"].create({"name": "quy_che.docx", "raw": docx_bytes()})
        self.doc = self.env["hr.timeoff.assistant.document"].create({
            "name": "Quy chế nghỉ phép 2027",
            "category": "leave",
            "effective_date": "2026-01-01",
            "attachment_id": attachment.id,
            "state": "indexed",
            "chunk_count": 1,
        })
        self.chunk = self.env["hr.timeoff.assistant.chunk"].create({
            "document_id": self.doc.id,
            "chunk_index": 0,
            "section_title": "Điều 5. Nghỉ kết hôn",
            "content": "Người lao động kết hôn được nghỉ 03 ngày hưởng nguyên lương.",
            "token_count": 15,
            "vector_id": f"doc{self.doc.id}_c0",
        })
        self.index = FakeKnowledgeIndex()
        self.source = PolicySource(self.doc.id, self.doc.name, "leave", "2027-01-01")
        self.item = KnowledgeItem(
            source=self.source,
            chunk_index=0,
            section_title=self.chunk.section_title,
            text=f"{self.chunk.section_title}\n{self.chunk.content}",
            page=0,
        )

    def _chat(self, user, llm, index, embedding_factory=None):
        env = self.env(user=user)
        store = OdooConversationStore(env)
        emb = embedding_factory if embedding_factory is not None else EmbeddingService(llm, sleep=lambda _: None)
        rag = RagService(llm, emb, index, lambda: [self.doc.id])
        orch = Orchestrator(llm, rag=rag)
        return ChatService(store, lambda conversation_id: orch), store

    def test_hr_gets_citations_persisted_and_returned_in_history(self):
        """T-RAG-01, DEC-17: HR hỏi câu khớp quy chế → lưu bản chụp JSON và trả URL mở tài liệu."""
        question = "Nghỉ kết hôn được mấy ngày?"
        llm = FakeLlmClient(
            intents={question: ("policy_query", 0.95)},
            replies=["Người lao động kết hôn được nghỉ 03 ngày hưởng nguyên lương [1]."],
        )
        self.index.upsert([self.item], llm.embed([question]))
        service, store = self._chat(self.user_hr, llm, self.index)

        result = service.send(question)

        self.assertIn("03 ngày", result["answer"])
        self.assertEqual(len(result["citations"]), 1)
        self.assertEqual(result["citations"][0]["chunk_index"], 0)
        self.assertEqual(result["citations"][0]["url"], f"/odoo/hr.timeoff.assistant.document/{self.doc.id}")
        self.assertEqual(result["citations"][0]["title"], "Quy chế nghỉ phép 2027")

        message = self.env["hr.timeoff.assistant.message"].browse(result["message_id"])
        self.assertEqual(len(message.citations), 1)
        self.assertEqual(message.citations[0]["vector_id"], self.chunk.vector_id)

        history = store.messages(result["conversation_id"], 50)
        assistant_msg = history[-1]
        self.assertEqual(len(assistant_msg["citations"]), 1)
        self.assertEqual(assistant_msg["citations"][0]["vector_id"], self.chunk.vector_id)

    def test_employee_gets_citations_in_history_without_chunk_access(self):
        """DEC-17: nhân viên thường không đọc được chunk nhưng mở lại lịch sử vẫn thấy đủ 1 nguồn."""
        question = "Nghỉ kết hôn được mấy ngày?"
        llm = FakeLlmClient(
            intents={question: ("policy_query", 0.95)},
            replies=["Được nghỉ 03 ngày [1]."],
        )
        self.index.upsert([self.item], llm.embed([question]))
        service, store = self._chat(self.user_a, llm, self.index)

        result = service.send(question)

        self.assertIn("03 ngày", result["answer"])
        self.assertEqual(len(result["citations"]), 1)
        self.assertEqual(result["citations"][0]["document_id"], self.doc.id)
        self.assertEqual(result["citations"][0]["chunk_index"], 0)

        history = store.messages(result["conversation_id"], 50)
        self.assertEqual(len(history[-1]["citations"]), 1)
        self.assertEqual(history[-1]["citations"][0]["vector_id"], self.chunk.vector_id)

    def test_citations_survive_document_reindexing(self):
        """DEC-17: xóa chunk cũ khi lập chỉ mục lại tài liệu thì lịch sử vẫn còn nguyên nguồn."""
        question = "Nghỉ kết hôn được mấy ngày?"
        llm = FakeLlmClient(
            intents={question: ("policy_query", 0.95)},
            replies=["Được nghỉ 03 ngày [1]."],
        )
        self.index.upsert([self.item], llm.embed([question]))
        service, store = self._chat(self.user_a, llm, self.index)

        result = service.send(question)
        # Giả lập lập chỉ mục lại tài liệu: các chunk cũ bị xóa.
        self.chunk.unlink()

        history = store.messages(result["conversation_id"], 50)
        self.assertEqual(len(history[-1]["citations"]), 1)
        self.assertEqual(history[-1]["citations"][0]["title"], "Quy chế nghỉ phép 2027")
        self.assertEqual(history[-1]["citations"][0]["section_title"], "Điều 5. Nghỉ kết hôn")

    def test_below_threshold_refuses_without_calling_generate(self):
        """T-RAG-02: câu hỏi không liên quan (điểm dưới ngưỡng) → từ chối, không gọi llm.generate."""
        question = "Quy định cấp cổ phiếu ưu đãi năm 2030?"
        llm = FakeLlmClient(
            intents={question: ("policy_query", 0.95)},
            replies=["Không được phép sinh câu này"],
        )
        q_vec = llm.embed([question])[0]
        llm.calls.clear()
        ortho = [-q_vec[1], q_vec[0]] + [0.0] * (len(q_vec) - 2)
        self.index.upsert([self.item], [ortho])
        service, _ = self._chat(self.user_hr, llm, self.index)

        result = service.send(question)

        self.assertEqual(result["answer"], NO_GROUNDING_REPLY)
        self.assertEqual(result["citations"], [])
        self.assertEqual([kind for kind, _ in llm.calls], ["classify", "embed"])

    def test_missing_openai_key_does_not_break_non_rag_chat(self):
        """Thiếu cấu hình embedding vẫn cho phép nhánh out_of_scope hoạt động nhờ khởi tạo lazy."""
        def missing():
            raise LlmNotConfigured("Chưa cấu hình OPENAI_API_KEY.")

        llm = FakeLlmClient(intents={"Lương tháng này?": ("out_of_scope", 0.95)})
        service, _ = self._chat(self.user_a, llm, self.index, embedding_factory=missing)

        result = service.send("Lương tháng này?")
        self.assertEqual(result["intent"], "out_of_scope")
        self.assertIn("ngoài phạm vi", result["answer"])

    def test_employee_can_open_document_form_and_read_attachment(self):
        """REQ-RAG-03: nhân viên bấm vào nguồn mở được form tài liệu và đọc được tệp, không lỗi AccessError."""
        doc_as_emp = self.doc.with_user(self.user_a)
        view = doc_as_emp.get_view(view_type="form")
        self.assertNotIn('name="chunk_ids"', view["arch"])
        self.assertNotIn('name="action_apply_now"', view["arch"])

        data = doc_as_emp.read(["name", "category", "version", "effective_date", "attachment_id", "file_type",
                                "usage", "usage_note", "upload_name"])
        self.assertEqual(data[0]["name"], "Quy chế nghỉ phép 2027")
        self.assertTrue(doc_as_emp.attachment_id.datas)
        self.assertEqual(doc_as_emp.attachment_id.res_model, "hr.timeoff.assistant.document")
        self.assertEqual(doc_as_emp.attachment_id.res_id, self.doc.id)
