"""T-RAG-04 và phần HTA-15 của T-DOC-01, T-DOC-02: lập chỉ mục quy chế trong Odoo với ChromaDB thật.

Truy vết: HTA-15 → REQ-RAG-01, REQ-RAG-02, REQ-DOC-02, REQ-DOC-03 → SDS 2.5, 4.5, 4.9, 5.3.1.

Embedding dùng ``FakeLlmClient`` (không cần khóa, không gọi mạng ngoài). ChromaDB là dịch vụ ``chroma``
trong docker-compose, CI cũng bật dịch vụ này.
"""
import io
import os
import uuid
from unittest.mock import patch

from docx import Document
from odoo.tests import tagged
from odoo.tools import mute_logger

from ..models import assistant_document
from ..services import bootstrap
from ..services.adapters.chroma_index import ChromaKnowledgeIndex
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.embedding_service import EmbeddingService
from ..services.application.indexing_service import IndexingService
from ..services.ports.knowledge import KnowledgeError, KnowledgeItem, PolicySource
from ..services.ports.llm import LlmBadResponse
from .common import AssistantCase

MODEL_LOG = "odoo.addons.hr_timeoff_assistant.models.assistant_document"
CHROMA_LOG = "odoo.addons.hr_timeoff_assistant.services.adapters.chroma_index"
LONG = " ".join(f"Khoản {i} quy định người lao động được nghỉ {i} ngày làm việc hưởng nguyên lương."
                for i in range(1, 160))


def docx_bytes(extra=""):
    """Tệp Word thật do python-docx tạo: tiêu đề kiểu Heading, đoạn văn tiếng Việt, một bảng."""
    document = Document()
    document.add_heading("Điều 5. Nghỉ việc riêng", level=1)
    document.add_paragraph("Người lao động kết hôn được nghỉ 03 ngày hưởng nguyên lương.")
    table = document.add_table(rows=2, cols=2)
    for cell, text in zip(table._cells, ("Trường hợp", "Số ngày", "Con kết hôn", "01"), strict=True):
        cell.text = text
    document.add_heading("Điều 6. Nghỉ ốm", level=1)
    document.add_paragraph("Phải nộp giấy xác nhận của cơ sở y tế. " + extra)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@tagged("post_install", "-at_install", "hta_knowledge")
class TestKnowledge(AssistantCase):

    def setUp(self):
        super().setUp()
        # Collection riêng cho mỗi ca, xóa sau khi xong, không đụng dữ liệu thật của cơ sở dữ liệu nào.
        self.index = self.new_index()
        self.llm = FakeLlmClient()
        for name, value in (
            ("indexing_service", lambda env: IndexingService(
                EmbeddingService(self.llm, sleep=lambda seconds: None), self.index)),
            ("knowledge_index", lambda env: self.index),
        ):
            patcher = patch.object(assistant_document, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def new_index(self):
        index = ChromaKnowledgeIndex(f"test_{uuid.uuid4().hex}", host=os.environ.get("CHROMA_HOST") or "chroma")
        self.addCleanup(index.drop)
        return index

    def new_document(self, category="leave", raw=None, **values):
        attachment = self.env["ir.attachment"].create({"name": "quy_che.docx", "raw": raw or docx_bytes()})
        return self.env["hr.timeoff.assistant.document"].create({
            "name": "Quy chế nghỉ phép 2027", "category": category, "effective_date": "2027-01-01",
            "attachment_id": attachment.id, **values})

    def search(self, text, documents, k=5):
        return self.index.search(self.llm.embed([text])[0], documents.ids, k)

    # --- nút Lập chỉ mục ------------------------------------------------------

    def test_hr_officer_indexes_a_real_word_file(self):
        document = self.new_document().with_user(self.user_hr)
        document.action_index()
        self.assertEqual((document.state, document.chunk_count, document.error_message), ("indexed", 2, False))
        first, second = document.chunk_ids
        self.assertEqual((first.chunk_index, first.section_title), (0, "Điều 5. Nghỉ việc riêng"))
        self.assertIn("Con kết hôn | 01", first.content)
        self.assertEqual((second.section_title, second.vector_id), ("Điều 6. Nghỉ ốm", f"doc{document.id}_c1"))
        self.assertGreater(first.token_count, 0)
        # Tìm lại đúng đoạn, đủ thông tin cho trích dẫn của HTA-16.
        best = self.search(f"{first.section_title}\n{first.content}", document)[0]
        self.assertAlmostEqual(best.score, 1.0, places=3)
        self.assertEqual((best.item.vector_id, best.item.source), (first.vector_id, PolicySource(
            document.id, "Quy chế nghỉ phép 2027", "leave", "2027-01-01")))
        self.assertTrue(best.item.text.startswith("Điều 5. Nghỉ việc riêng\n"))

    def test_long_document_goes_in_batches_of_twenty(self):
        document = self.new_document(raw=docx_bytes(" ".join([LONG] * 4)))
        document.action_index()
        sizes = [len(call["texts"]) for name, call in self.llm.calls if name == "embed"]
        self.assertGreater(document.chunk_count, 20)
        self.assertEqual((sum(sizes), set(sizes[:-1])), (document.chunk_count, {20}))
        self.assertLessEqual(max(document.chunk_ids.mapped("token_count")), 400)
        self.assertEqual(len(self.search("nghỉ ốm", document, k=100)), document.chunk_count)

    def test_indexing_again_replaces_every_chunk(self):
        document = self.new_document(raw=docx_bytes(LONG))
        document.action_index()
        before = document.chunk_count
        document.attachment_id = self.env["ir.attachment"].create({"name": "moi.docx", "raw": docx_bytes()})
        document.action_index()
        self.assertGreater(before, 2)
        self.assertEqual((document.state, document.chunk_count), ("indexed", 2))
        self.assertEqual(len(self.search("nghỉ ốm", document, k=100)), 2)

    def test_new_version_removes_the_old_one_from_chroma(self):
        old, other = self.new_document(), self.new_document(category="rule")
        (old | other).action_index()
        new = self.new_document(version="2.0")
        new.action_index()
        self.assertEqual((old.active, old.chunk_count, other.active, new.active), (False, 0, True, True))
        found = {hit.item.source.document_id for hit in self.search("nghỉ ốm", old | other | new, k=100)}
        self.assertEqual(found, {other.id, new.id})

    # --- lỗi ------------------------------------------------------------------

    def test_batch_failing_three_times_marks_the_document_failed(self):
        document = self.new_document()
        document.action_index()
        self.llm.fail_with = LlmBadResponse("hỏng")
        self.llm.calls.clear()
        with mute_logger(MODEL_LOG):
            document.action_index()
        self.assertEqual(len(self.llm.calls), 3)  # một lần và hai lần thử lại
        self.assertEqual((document.state, document.chunk_count, document.retry_count), ("failed", 0, 1))
        self.assertIn("Không tạo được embedding", document.error_message)
        self.llm.fail_with = None
        self.assertEqual(self.search("nghỉ ốm", document, k=100), [])

    def test_chroma_down_is_reported_and_leaves_nothing_behind(self):
        document = self.new_document()
        self.index = ChromaKnowledgeIndex("x", host="127.0.0.1", port=1)
        with mute_logger(MODEL_LOG, CHROMA_LOG):
            document.action_index()
        self.assertEqual((document.state, document.chunk_count), ("failed", 0))
        self.assertIn("ChromaDB", document.error_message)

    def test_error_after_the_vectors_are_stored_rolls_everything_back(self):
        old, new = self.new_document(), self.new_document(version="2.0")
        old.action_index()
        with patch.object(type(new), "deactivate_previous", side_effect=RuntimeError("chi tiết nội bộ")), \
                mute_logger(MODEL_LOG):
            new.action_index()
        self.assertEqual((new.state, new.chunk_count, old.active, old.chunk_count), ("failed", 0, True, 2))
        self.assertNotIn("nội bộ", new.error_message)
        found = {hit.item.source.document_id for hit in self.search("nghỉ ốm", old | new, k=100)}
        self.assertEqual(found, {old.id})  # bản cũ vẫn dùng được

    def test_missing_openai_key_is_explained(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("hr_timeoff_assistant.ai_provider", "deepseek")
        params.set_param("hr_timeoff_assistant.api_key", "khoa-deepseek")
        document = self.new_document()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "", "AI_PROVIDER": "deepseek"}), mute_logger(MODEL_LOG), \
                patch.object(assistant_document, "indexing_service", bootstrap.indexing_service):
            document.action_index()  # không được mang khóa DeepSeek sang OpenAI
        self.assertEqual(document.state, "failed")
        self.assertIn("OPENAI_API_KEY", document.error_message)
        params.set_param("hr_timeoff_assistant.ai_provider", "openai")
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            self.assertEqual(bootstrap.embedding_service(self.env)._llm._api_key, "khoa-deepseek")

    # --- kho vector -------------------------------------------------------------

    def test_two_databases_never_mix(self):
        other = self.new_index()
        source = PolicySource(1, "Quy chế", "leave", "2027-01-01")
        for index, text in ((self.index, "Công ty A nghỉ 3 ngày"), (other, "Công ty B nghỉ 5 ngày")):
            index.upsert([KnowledgeItem(source, 0, "", text)], self.llm.embed([text]))
        vector = self.llm.embed(["Công ty A nghỉ 3 ngày"])[0]
        self.assertEqual([h.item.text for h in self.index.search(vector, [1])], ["Công ty A nghỉ 3 ngày"])
        other.delete_by_document(1)
        self.assertEqual((len(self.index.search(vector, [1])), other.search(vector, [1])), (1, []))

    def test_search_only_looks_inside_allowed_documents(self):
        for number in (1, 2):
            text = f"Quy chế số {number}"
            self.index.upsert([KnowledgeItem(PolicySource(number, text, "leave", "2027-01-01"), 0, "", text)],
                              self.llm.embed([text]))
        vector = self.llm.embed(["Quy chế số 1"])[0]
        self.assertEqual([h.item.source.document_id for h in self.index.search(vector, [1, 2])], [1, 2])
        self.assertEqual([h.item.source.document_id for h in self.index.search(vector, [2])], [2])
        self.assertEqual(self.index.search(vector, []), [])
        self.assertEqual(len(self.index.search(vector, [1, 2], k=1)), 1)

    def test_deleting_a_document_clears_chroma_after_commit(self):
        document = self.new_document()
        document.action_index()
        kept = document.id
        document.unlink()
        vector = self.llm.embed(["nghỉ ốm"])[0]
        self.assertTrue(self.index.search(vector, [kept]))  # chưa ghi hẳn thì chưa xóa, phòng khi hoàn tác
        self.env.cr.postcommit.run()
        self.assertEqual(self.index.search(vector, [kept]), [])

    def test_vector_store_error_is_a_port_error(self):
        with mute_logger(CHROMA_LOG), self.assertRaises(KnowledgeError):
            ChromaKnowledgeIndex("x", host="127.0.0.1", port=1).search([1.0], [1])
