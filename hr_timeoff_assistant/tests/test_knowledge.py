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
from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger

from ..models import assistant_document
from ..models.res_config_settings import DEFAULT_MODEL, KEY_PARAMS, PARAM_PROVIDER
from ..services import bootstrap
from ..services.adapters.chroma_index import ChromaKnowledgeIndex
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.embedding_service import EmbeddingService
from ..services.application.indexing_service import IndexingService
from ..services.ports.knowledge import KnowledgeError, KnowledgeItem, PolicySource
from ..services.ports.llm import LlmBadResponse, LlmNotConfigured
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

    def test_system_admin_without_hr_role_can_index(self):
        """SDS 8.1: quản trị hệ thống toàn quyền trên tài liệu và đoạn, kể cả khi không thuộc nhóm nghỉ phép."""
        admin = new_test_user(self.env, login="hta_sysadmin", groups="base.group_user,base.group_system")
        self.assertFalse(admin.has_group("hr_holidays.group_hr_holidays_user"))
        document = self.new_document().with_user(admin)
        document.action_index()
        document.action_index()  # lần hai còn phải xóa đoạn cũ
        self.assertEqual((document.state, len(document.chunk_ids.mapped("content"))), ("indexed", 2))
        document.unlink()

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
        self.llm.fail_with = LlmBadResponse("hỏng")
        with mute_logger(MODEL_LOG):
            document.action_index()
        self.assertEqual(len(self.llm.calls), 3)  # một lần và hai lần thử lại
        self.assertEqual((document.state, document.chunk_count, document.retry_count), ("failed", 0, 1))
        self.assertIn("Không tạo được embedding", document.error_message)
        self.llm.fail_with = None
        self.assertEqual(self.search("nghỉ ốm", document, k=100), [])

    def test_failed_reindex_keeps_the_document_in_use(self):
        """OpenAI lỗi tạm thời hoặc tệp mới hỏng: trợ lý không được mất tài liệu đang dùng."""
        document = self.new_document()
        document.action_index()
        chunks, indexed_at = document.chunk_ids, document.indexed_at
        broken = self.env["ir.attachment"].create({"name": "hong.docx", "raw": docx_bytes()})
        for number, (reason, fail) in enumerate((
            ("Không tạo được embedding", lambda: setattr(self.llm, "fail_with", LlmBadResponse("hỏng"))),
            ("DOCX", lambda: (document.write({"attachment_id": broken.id}), broken.write({"raw": b"PK hong"}))),
        ), 1):
            with self.subTest(reason), mute_logger(MODEL_LOG):
                fail()
                document.action_index()
                self.llm.fail_with = None
                self.assertEqual((document.state, document.chunk_ids, document.indexed_at, document.retry_count),
                                 ("indexed", chunks, indexed_at, number))
                self.assertIn("vẫn dùng nội dung đã nạp trước đó", document.error_message)
                self.assertIn(reason, document.error_message)
                self.assertEqual(len(self.search("nghỉ ốm", document, k=100)), 2)
        document.attachment_id = self.env["ir.attachment"].create({"name": "moi.docx", "raw": docx_bytes()})
        document.action_index()
        self.assertEqual((document.state, document.error_message), ("indexed", False))

    def test_store_failing_during_reindex_marks_the_document_failed(self):
        """Đoạn cũ đã bị xóa khỏi kho rồi mới lỗi thì không được báo là còn dùng được."""
        document = self.new_document()
        document.action_index()
        with patch.object(self.index, "upsert", side_effect=KnowledgeError("ChromaDB hỏng")), mute_logger(MODEL_LOG):
            document.action_index()
        self.assertEqual((document.state, document.chunk_count), ("failed", 0))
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
        params.set_param(PARAM_PROVIDER, "deepseek")
        params.set_param(KEY_PARAMS["deepseek"], "khoa-deepseek")
        params.set_param(KEY_PARAMS["openai"], False)
        document = self.new_document()
        with patch.dict(os.environ, {"EMBED_PROVIDER": "openai", "OPENAI_API_KEY": "", "AI_PROVIDER": "deepseek"}), \
                mute_logger(MODEL_LOG), \
                patch.object(assistant_document, "indexing_service", bootstrap.indexing_service):
            document.action_index()  # không được mang khóa DeepSeek sang OpenAI
        self.assertEqual(document.state, "failed")
        self.assertIn("OPENAI_API_KEY", document.error_message)

    def test_openai_key_from_settings_is_used_while_chat_uses_deepseek(self):
        """Khóa nhập ở trang cài đặt (HTA-07) dùng được cho embedding, không cần đổi nhà cung cấp chat (DEC-18)."""
        Settings = self.env["res.config.settings"]
        for provider in ("openai", "deepseek"):  # lưu sau cùng là DeepSeek
            Settings.create({"hta_provider": provider, "hta_model": DEFAULT_MODEL[provider],
                             "hta_api_key_input": f"khoa-{provider}"}).set_values()
        for env_key, expected in (("", "khoa-openai"), ("khoa-moi-truong", "khoa-moi-truong")):
            env = {"EMBED_PROVIDER": "openai", "OPENAI_API_KEY": env_key}
            with self.subTest(expected), patch.dict(os.environ, env):
                # Cán bộ nhân sự bấm nút, không có quyền đọc tham số hệ thống.
                service = bootstrap.embedding_service(self.env(user=self.user_hr.id))
                self.assertEqual(service._embedder._api_key, expected)

    def test_default_embedding_needs_no_key(self):
        """DEC-18: máy của thành viên không có khóa nào vẫn dùng được mô hình chạy trong Docker."""
        self.env["ir.config_parameter"].sudo().set_param(KEY_PARAMS["openai"], False)
        with patch.dict(os.environ, {"EMBED_PROVIDER": "", "EMBED_URL": "", "OPENAI_API_KEY": ""}):
            service = bootstrap.embedding_service(self.env(user=self.user_hr.id))
        self.assertEqual((type(service._embedder).__name__, service.min_score), ("LocalEmbedder", 0.85))

    def test_embedding_service_not_ready_is_explained(self):
        """Dịch vụ còn đang tải mô hình: tài liệu báo rõ lý do, không hiện lỗi kỹ thuật."""
        document = self.new_document()
        env = {"EMBED_PROVIDER": "local", "EMBED_URL": "http://127.0.0.1:1"}
        with patch.dict(os.environ, env), mute_logger(MODEL_LOG), \
                patch("odoo.addons.hr_timeoff_assistant.services.application.embedding_service.time.sleep"), \
                patch.object(assistant_document, "indexing_service", bootstrap.indexing_service):
            document.action_index()
        self.assertEqual(document.state, "failed")
        self.assertIn("Dịch vụ embedding chưa sẵn sàng", document.error_message)
        self.assertNotIn("127.0.0.1", document.error_message)

    def test_wrong_provider_name_does_not_block_deleting(self):
        document = self.new_document()
        document.action_index()
        with patch.dict(os.environ, {"EMBED_PROVIDER": "opnai"}):
            with self.assertRaises(LlmNotConfigured):
                bootstrap.embedding_service(self.env)
            self.assertTrue(bootstrap.knowledge_index(self.env))
        document.unlink()

    # --- kho vector -------------------------------------------------------------

    def test_two_embedding_models_never_share_a_collection(self):
        """Vector 384 và 1536 chiều để chung một collection thì Chroma báo lỗi, tài liệu không nạp lại được."""
        database = f"test_{uuid.uuid4().hex}"
        host = os.environ.get("CHROMA_HOST") or "chroma"
        source = PolicySource(1, "Quy chế", "leave", "2027-01-01")
        for space, size in (("policy", 1536), ("e5small", 384)):
            index = ChromaKnowledgeIndex(database, host=host, space=space)
            self.addCleanup(index.drop)
            index.upsert([KnowledgeItem(source, 0, "", space)], [[1.0] * size])
            self.assertEqual([h.item.text for h in index.search([1.0] * size, [1])], [space])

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
