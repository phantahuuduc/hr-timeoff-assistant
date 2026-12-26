"""T-RAG-04 (phần Python thuần): embedding theo lô, thử lại, dọn khi lỗi, bộ chuyển đổi Chroma (HTA-15)."""

import unittest
from types import SimpleNamespace

from ..adapters.chroma_index import ChromaKnowledgeIndex, collection_name
from ..adapters.fake_knowledge import FakeKnowledgeIndex
from ..adapters.fake_llm import FakeLlmClient
from ..application.embedding_service import EmbeddingService
from ..application.indexing_service import IndexingError, IndexingService
from ..domain.chunker import Chunk
from ..ports.embedding import EmbeddingUnavailable
from ..ports.knowledge import KnowledgeError, KnowledgeItem, PolicySource
from ..ports.llm import LlmAuthError, LlmBadResponse, LlmError, LlmNotConfigured, LlmRateLimited, LlmTimeout

SOURCE = PolicySource(7, "Quy chế nghỉ phép 2027", "leave", "2027-01-01")
SECRET = "khoa-bi-mat"


class FlakyLlm(FakeLlmClient):
    """Mỗi lần gọi ``embed`` lấy một lỗi trong ``errors``; None là chạy bình thường."""

    def __init__(self, *errors):
        super().__init__()
        self.errors = list(errors)

    def _embed(self, texts):
        vectors = super()._embed(texts)
        error = self.errors.pop(0) if self.errors else None
        if error:
            raise error
        return vectors


def service(llm, index=None):
    waits = []
    return IndexingService(EmbeddingService(llm, sleep=waits.append), index or FakeKnowledgeIndex()), waits


def chunks(count):
    return [Chunk(i, "Điều 5. Nghỉ việc riêng", f"Nội dung số {i}.") for i in range(count)]


class TestEmbeddingBatches(unittest.TestCase):
    def test_twenty_per_batch_in_order(self):
        llm = FakeLlmClient()
        texts = [f"đoạn {i}" for i in range(45)]
        vectors = EmbeddingService(llm).embed(texts)
        self.assertEqual([len(call["texts"]) for _, call in llm.calls], [20, 20, 5])
        self.assertEqual(vectors, FakeLlmClient().embed(texts))

    def test_failed_batch_is_retried_twice_then_given_up(self):
        llm = FlakyLlm(None, LlmRateLimited("429"), LlmBadResponse("hỏng"))  # lô 2 hỏng hai lần rồi được
        waits = []
        self.assertEqual(len(EmbeddingService(llm, sleep=waits.append).embed(["a"] * 30)), 30)
        self.assertEqual(([len(c["texts"]) for _, c in llm.calls], waits), ([20, 10, 10, 10], [1, 2]))
        llm = FlakyLlm(*[LlmError("hỏng")] * 5)
        with self.assertRaises(LlmError):
            EmbeddingService(llm, sleep=waits.append).embed(["a"])
        self.assertEqual(len(llm.calls), 3)

    def test_useless_retries_are_skipped(self):
        # Khóa sai: một lần. Quá thời gian chờ: LlmClient đã tự thử lại một lần, tầng này không thử thêm.
        for error, calls in ((LlmAuthError("401"), 1), (LlmTimeout("chậm"), 2)):
            llm = FlakyLlm(*[error] * 5)
            with self.assertRaises(type(error)):
                EmbeddingService(llm, sleep=self.fail).embed(["a"])
            self.assertEqual(len(llm.calls), calls)


class TestIndexing(unittest.TestCase):
    def test_indexed_text_carries_the_title_and_metadata(self):
        index = FakeKnowledgeIndex()
        ids = service(FakeLlmClient(), index)[0].index(SOURCE, chunks(45))
        self.assertEqual((ids[0], ids[-1], index.batches), ("doc7_c0", "doc7_c44", [20, 20, 5]))
        item = index.rows["doc7_c3"][0]
        self.assertEqual(item.text, "Điều 5. Nghỉ việc riêng\nNội dung số 3.")
        self.assertEqual((item.source, item.chunk_index, item.section_title), (SOURCE, 3, "Điều 5. Nghỉ việc riêng"))

    def test_reindexing_leaves_no_orphans(self):
        index = FakeKnowledgeIndex()
        indexing, _ = service(FakeLlmClient(), index)
        indexing.index(SOURCE, chunks(9))
        indexing.index(SOURCE, chunks(2))
        self.assertEqual(sorted(index.rows), ["doc7_c0", "doc7_c1"])

    def test_embedding_failure_keeps_the_old_chunks_and_explains_in_vietnamese(self):
        other = PolicySource(8, "Nội quy", "rule", "2027-01-01")
        cases = ((LlmNotConfigured(SECRET), "OPENAI_API_KEY"), (LlmAuthError(SECRET), "từ chối khóa"),
                 (EmbeddingUnavailable(SECRET), "chưa sẵn sàng"),
                 (LlmRateLimited(SECRET), "quá tải"), (LlmTimeout(SECRET), "Không tạo được embedding"))
        for error, expected in cases:
            index = FakeKnowledgeIndex()
            service(FakeLlmClient(), index)[0].index(other, chunks(1))
            service(FakeLlmClient(), index)[0].index(SOURCE, chunks(3))
            with self.assertRaises(IndexingError) as caught:
                service(FakeLlmClient(fail_with=error), index)[0].index(SOURCE, chunks(3))
            self.assertIn(expected, str(caught.exception))
            self.assertNotIn(SECRET, str(caught.exception))
            # Chưa có vector mới thì chưa xóa đoạn cũ: tài liệu đang dùng vẫn tra được.
            self.assertTrue(caught.exception.store_untouched)
            self.assertEqual(sorted(index.rows), ["doc7_c0", "doc7_c1", "doc7_c2", "doc8_c0"])

    def test_vector_store_down_midway_cleans_up(self):
        class BreaksOnSecondBatch(FakeKnowledgeIndex):
            def upsert(self, items, vectors):
                if self.batches:
                    raise KnowledgeError("Kho tri thức đang hỏng.")
                super().upsert(items, vectors)

        index = BreaksOnSecondBatch()
        with self.assertRaisesRegex(IndexingError, "Kho tri thức") as caught:
            service(FakeLlmClient(), index)[0].index(SOURCE, chunks(25))
        self.assertFalse(caught.exception.store_untouched)
        self.assertEqual(index.rows, {})

    def test_document_without_text_is_refused(self):
        with self.assertRaisesRegex(IndexingError, "không có nội dung"):
            service(FakeLlmClient())[0].split([])


class TestChromaAdapter(unittest.TestCase):
    """Chroma thật nằm ở tests/test_knowledge.py; ở đây chỉ kiểm phần chuyển đổi."""

    def test_collection_name_is_valid_and_unique_per_database(self):
        self.assertEqual(collection_name("hta_test"), "hr_timeoff_policy_hta_test")
        databases = ("công ty", "cong ty", "c_ng_ty", "a.b", "a_b", "x" * 300, "x" * 301, "-")
        names = [collection_name(db) for db in databases]
        self.assertEqual(len(set(names)), len(names))
        # Cùng cơ sở dữ liệu, khác mô hình embedding thì khác collection (DEC-18).
        names += [collection_name(db, "e5small") for db in databases]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[A-Za-z0-9][A-Za-z0-9._-]{1,510}[A-Za-z0-9]$")

    def test_no_allowed_document_means_no_call(self):
        self.assertEqual(ChromaKnowledgeIndex("db", client=object()).search([1.0], []), [])

    def test_any_chroma_error_becomes_a_clean_message(self):
        def broken(*args, **kwargs):
            raise RuntimeError(f"http://chroma:8000 {SECRET}")

        index = ChromaKnowledgeIndex("db", client=SimpleNamespace(get_or_create_collection=broken))
        for call in (lambda: index.search([1.0], [1]), lambda: index.delete_by_document(1),
                     lambda: index.upsert([KnowledgeItem(SOURCE, 0, "", "a")], [[1.0]])):
            with self.assertLogs("services.adapters.chroma_index", "WARNING"), self.assertRaises(KnowledgeError) as err:
                call()
            self.assertNotIn(SECRET, str(err.exception))


if __name__ == "__main__":
    unittest.main()
