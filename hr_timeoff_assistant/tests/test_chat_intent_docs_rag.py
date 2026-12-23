"""T-CHAT-01..03, T-INT-01..02, T-DOC-01..03, T-RAG-01..04."""
import base64
import os
import unittest
from unittest.mock import patch

from odoo.tests.common import tagged

from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.intent_router import INTENT_LABELS, OUT_OF_SCOPE_REPLY
from ..services.application.orchestrator import KNOWLEDGE_PENDING_REPLY, Orchestrator
from ..services.ports.llm import LlmNotConfigured, LlmRateLimited, LlmTimeout
from . import common as C
from .common import HtaCommon, HtaHttpCommon

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")

# Câu dự phòng tiếng Việt theo ChatController.ERROR_MESSAGES (SDS 9.1).
FALLBACKS = {
    "timeout": "phản hồi chậm",
    "not_configured": "chưa được cấu hình",
    "rate_limit": "quá tải",
}


@tagged("post_install", "-at_install")
class TestChat(HtaHttpCommon):

    def test_chat_01_send_ok(self):
        """REQ-CHAT-02: chat/send trả status=ok, tin nhắn được lưu."""
        self.authenticate("nv_a", "nv_a")
        fake = FakeLlmClient(intents={"Xin chào": ("policy_query", 0.95)})
        with C.use_fake_llm(fake):
            res = self.rpc(C.ROUTE_SEND, message="Xin chào")
        self.assertEqual(res.get("status"), "ok")
        msgs = self.env[C.M_MESSAGE].sudo().search([("conversation_id", "=", res["data"]["conversation_id"])])
        self.assertEqual(msgs.mapped("role"), ["user", "assistant"])

    def test_chat_02_fallback_messages(self):
        """REQ-CHAT-07: timeout / chưa cấu hình / 429 -> đúng câu tiếng Việt, không lộ traceback."""
        self.authenticate("nv_a", "nv_a")
        cases = (
            ("timeout", LlmTimeout("quá 20 giây")),
            ("not_configured", LlmNotConfigured("chưa cấu hình")),
            ("rate_limit", LlmRateLimited("429")),
        )
        for kind, err in cases:
            with self.subTest(kind=kind), C.use_fake_llm(FakeLlmClient(fail_with=err)):
                res = self.rpc(C.ROUTE_SEND, message="Quy chế nghỉ phép?")
                self.assertEqual(res.get("status"), "error")
                reply = (res.get("error") or {}).get("message") or ""
                self.assertIn(FALLBACKS[kind], reply)
                self.assertNotRegex(reply, r"Traceback|Exception|LlmTimeout|LlmRateLimited")

    def test_chat_03_open_from_any_screen(self):
        """REQ-CHAT-01: asset JS của systray có trong bundle web.assets_backend (Odoo 19)."""
        bundle = self.env["ir.qweb"]._get_asset_bundle("web.assets_backend")
        urls = [a.url for a in bundle.javascripts + bundle.stylesheets + bundle.templates]
        self.assertTrue(
            any("/hr_timeoff_assistant/static/src/js/assistant_systray.js" in u for u in urls),
            "Asset của systray chưa nằm trong web.assets_backend",
        )


@tagged("post_install", "-at_install")
class TestIntent(HtaCommon):

    def test_int_01_routing_with_fake_labels(self):
        """REQ-INT-01: định tuyến đúng theo nhãn thật của IntentRouter (policy_query / data_action / out_of_scope)."""
        for label in INTENT_LABELS:
            with self.subTest(label=label):
                fake = FakeLlmClient(intents=lambda text, lbl=label: (lbl, 0.95))
                res = Orchestrator(fake).handle("câu mẫu")
                self.assertEqual(res["intent"], label)
                if label == "out_of_scope":
                    self.assertEqual(res["answer"], OUT_OF_SCOPE_REPLY)
                elif label == "policy_query":
                    self.assertEqual(res["answer"], KNOWLEDGE_PENDING_REPLY)

    def test_int_02_out_of_scope_refusal(self):
        """REQ-INT-03: lương, hợp đồng, kỷ luật, chủ đề không liên quan -> từ chối ngắn gọn."""
        questions = [
            "Lương tháng này của tôi là bao nhiêu?",
            "Hợp đồng của tôi hết hạn khi nào?",
            "Tôi bị kỷ luật thì xử lý thế nào?",
            "Hôm nay giá vàng bao nhiêu?",
        ]
        for q in questions:
            with self.subTest(q=q):
                fake = FakeLlmClient(intents={q: ("out_of_scope", 0.97)})
                res = Orchestrator(fake).handle(q)
                reply = res["answer"]
                self.assertLess(len(reply), 400, "Từ chối phải ngắn gọn")
                self.assertRegex(reply.lower(), r"phạm vi|nghỉ phép|quy chế")
                self.assertRegex(reply.lower(), r"phòng nhân sự|nhân sự|liên hệ|kênh")
                self.assertNotRegex(reply, r"\d{2,}")
                self.assertEqual(len(fake.calls), 1, "Chỉ gọi phân loại ý định, không gọi sinh câu trả lời")


@unittest.skipUnless(C.has_module(C.PATH_VECTOR), "Chờ HTA-14/HTA-15 (tài liệu quy chế & vector store)")
@tagged("post_install", "-at_install")
class TestDocuments(HtaCommon):

    def _upload(self, name, raw, user=None):
        Doc = self.env[C.M_DOCUMENT].with_user(user or self.u_hr)
        return Doc.create({"name": name, "category": "nghi_phep", "file": base64.b64encode(raw), "filename": name})

    def _sample_docx(self):
        with open(os.path.join(FIXTURES, "quy_che_mau.docx"), "rb") as fh:
            return fh.read()

    def test_doc_01_ingest_docx_vietnamese_with_table(self):
        """REQ-DOC-01, POC-13: DOCX tiếng Việt có bảng -> indexed, đoạn giữ nguyên dấu."""
        doc = self._upload("quy_che_mau.docx", self._sample_docx())
        doc.action_index()
        self.assertEqual(doc.state, "indexed")
        chunks = C.mod(C.PATH_VECTOR).get_chunks(self.env, doc.id)
        joined = " ".join(chunks)
        for phrase in ("Nghỉ phép năm", "thử việc", "Quốc khánh"):
            self.assertIn(phrase, joined, "Mất dấu tiếng Việt hoặc mất nội dung bảng")

    def test_doc_02_replace_old_version(self):
        """REQ-DOC-03, BR-10: nạp bản mới cùng danh mục -> bản cũ inactive, đoạn bị gỡ khỏi Chroma."""
        old = self._upload("quy_che_v1.docx", self._sample_docx())
        old.action_index()
        new = self._upload("quy_che_v2.docx", self._sample_docx())
        new.action_index()
        self.assertFalse(old.active)
        self.assertTrue(new.active)
        self.assertEqual(C.mod(C.PATH_VECTOR).get_chunks(self.env, old.id), [])

    def test_doc_03_state_machine(self):
        """REQ-DOC-02: draft -> processing -> indexed; tệp hỏng -> failed; chỉ indexed được truy hồi."""
        good = self._upload("ok.docx", self._sample_docx())
        self.assertEqual(good.state, "draft")
        self.assertFalse(C.mod(C.PATH_VECTOR).is_retrievable(self.env, good.id), "draft không được truy hồi")
        good.action_index()
        self.assertEqual(good.state, "indexed")
        self.assertTrue(C.mod(C.PATH_VECTOR).is_retrievable(self.env, good.id))
        self.assertGreater(good.chunk_count, 0)
        self.assertTrue(good.indexed_at)
        self.assertFalse(good.error_message)

        bad = self._upload("hong.docx", b"khong phai docx")
        bad.action_index()
        self.assertEqual(bad.state, "failed")
        self.assertTrue(bad.error_message)
        self.assertFalse(C.mod(C.PATH_VECTOR).is_retrievable(self.env, bad.id))
        for f in ("chunk_count", "indexed_at", "error_message"):
            self.assertTrue(good._fields[f].readonly, f"{f} phải chỉ-đọc")


@unittest.skipUnless(
    C.has_module(C.PATH_RAG) and C.has_module(C.PATH_CHUNKER) and C.has_module(C.PATH_VECTOR),
    "Chờ HTA-15/HTA-16 (RAG, chunker, vector store)",
)
@tagged("post_install", "-at_install")
class TestRag(HtaCommon):

    CITED = "Nghỉ kết hôn được 3 ngày làm việc [Quy chế nghỉ phép, Điều 5.1]."

    def test_rag_01_citation_required(self):
        """REQ-RAG-03: có nguồn -> giữ; thiếu nguồn -> thay bằng câu 'chưa có căn cứ'."""
        rag = C.mod(C.PATH_RAG)
        ok_llm = FakeLlmClient(replies=[{"text": self.CITED}])
        ok = rag.answer(ok_llm, "Nghỉ cưới được mấy ngày?", [{"text": "3 ngày", "metadata": {"title": "Quy chế"}}])
        self.assertTrue(ok.get("citations"))
        self.assertIn("3 ngày", ok["answer"])

    def test_rag_02_distance_threshold(self):
        """REQ-RAG-04: khoảng cách > 0,38 -> không gọi mô hình sinh, trả câu từ chối."""
        fake = FakeLlmClient(intents={"Nghỉ cưới được mấy ngày?": ("policy_query", 0.95)})
        far = [{"text": "x", "distance": 0.39, "metadata": {}}]
        with patch.object(C.mod(C.PATH_VECTOR), "query", return_value=far):
            res = Orchestrator(fake).handle("Nghỉ cưới được mấy ngày?")
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("chưa có căn cứ", res["answer"])

    def test_rag_03_chunker(self):
        """REQ-RAG-01: 400 token, chồng lấn 60, tiêu đề mục ở đầu mỗi đoạn, đủ metadata."""
        chunker = C.mod(C.PATH_CHUNKER)
        body = " ".join(f"từ{i}" for i in range(1500))
        doc = {
            "document_id": 7,
            "title": "Quy chế",
            "category": "nghi_phep",
            "sections": [
                {"heading": "Điều 2. Nghỉ phép năm", "page": 1, "text": body},
                {"heading": "Điều 3. Đăng ký nghỉ", "page": 2, "text": "Ngắn."},
            ],
        }
        chunks = chunker.split_document(doc, size=400, overlap=60)
        self.assertGreater(len(chunks), 3)
        for i, ch in enumerate(chunks):
            self.assertTrue(ch["text"].startswith(("Điều 2. Nghỉ phép năm", "Điều 3. Đăng ký nghỉ")))
            self.assertTrue(set(ch["metadata"]) >= {"document_id", "title", "category", "page", "chunk_index"})
            self.assertEqual(ch["metadata"]["chunk_index"], i)

    def test_rag_04_embedding_and_vector_store(self):
        """REQ-RAG-02: collection theo database; sinh theo lô 20; lô lỗi thử lại tối đa 2 lần rồi failed."""
        vs = C.mod(C.PATH_VECTOR)
        self.assertNotEqual(vs.collection_name("db_one"), vs.collection_name("db_two"))
        self.assertIn("db_one", vs.collection_name("db_one"))
        batches = []
        attempts = {"n": 0}

        def fake_embed(texts):
            batches.append(len(texts))
            return [[0.1] * 8 for _ in texts]

        def flaky_embed(texts):
            attempts["n"] += 1
            raise RuntimeError("lô lỗi giả lập")

        embedded = vs.embed_in_batches([f"đoạn {i}" for i in range(45)], embed=fake_embed, batch_size=20)
        self.assertEqual(batches, [20, 20, 5])
        self.assertEqual(len(embedded), 45)
        with self.assertRaises(RuntimeError):
            vs.embed_in_batches(["a"] * 5, embed=flaky_embed, batch_size=20, max_retries=2)
        self.assertEqual(attempts["n"], 3, "1 lần đầu + tối đa 2 lần thử lại")
