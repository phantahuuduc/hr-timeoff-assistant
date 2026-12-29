"""T-CHAT-01..03, T-INT-01..02, T-RAG-01..02.

Ghi chú: T-DOC-01..03 đã có ở test_policy_document.py (HTA-14);
T-RAG-03..04 nằm ở PR #50 (HTA-15).
"""
import unittest

from odoo.tests.common import tagged

from ..services.adapters.fake_knowledge import FakeKnowledgeIndex
from ..services.adapters.fake_llm import FakeLlmClient
from ..services.application.embedding_service import EmbeddingService
from ..services.application.intent_router import INTENT_LABELS, OUT_OF_SCOPE_REPLY
from ..services.application.orchestrator import KNOWLEDGE_PENDING_REPLY, Orchestrator
from ..services.application.rag_service import NO_GROUNDING_REPLY, RagService
from ..services.ports.knowledge import KnowledgeItem, PolicySource
from ..services.ports.llm import LlmNotConfigured, LlmRateLimited, LlmTimeout
from . import common as C
from .common import HtaCommon, HtaHttpCommon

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


@unittest.skipUnless(C.has_module(C.PATH_RAG), "Chờ HTA-16 (rag_service)")
@tagged("post_install", "-at_install")
class TestRag(HtaCommon):

    CITED = "Nghỉ kết hôn được 3 ngày làm việc [1]."

    def _item(self):
        source = PolicySource(1, "Quy chế nghỉ phép", "leave", "2027-01-01")
        return KnowledgeItem(source=source, chunk_index=0, section_title="Điều 5.1", text="3 ngày", page=0)

    def test_rag_01_citation_required(self):
        """REQ-RAG-03: có nguồn -> giữ; thiếu nguồn -> thay bằng câu 'chưa có căn cứ'."""
        question = "Nghỉ cưới được mấy ngày?"
        ok_llm = FakeLlmClient(replies=[{"text": self.CITED}])
        index = FakeKnowledgeIndex()
        index.upsert([self._item()], ok_llm.embed([question]))
        rag = RagService(ok_llm, EmbeddingService(ok_llm, sleep=lambda _: None), index, lambda: [1])
        ok = rag.answer(question)
        self.assertTrue(ok.get("citations"))
        self.assertEqual(ok["citations"][0]["chunk_index"], 0)
        self.assertIn("3 ngày", ok["answer"])

        empty_llm = FakeLlmClient(replies=[{"text": "CHUA_CO_CAN_CU"}])
        refused = RagService(
            empty_llm, EmbeddingService(empty_llm, sleep=lambda _: None), index, lambda: [1]
        ).answer(question)
        self.assertEqual(refused["answer"], NO_GROUNDING_REPLY)
        self.assertEqual(refused["citations"], [])

    def test_rag_02_distance_threshold(self):
        """REQ-RAG-04: dưới ngưỡng của mô hình embedding -> không gọi mô hình sinh, trả câu từ chối."""
        question = "Nghỉ cưới được mấy ngày?"
        fake = FakeLlmClient(intents={question: ("policy_query", 0.95)}, replies=["Không được sinh"])
        q_vec = fake.embed([question])[0]
        fake.calls.clear()
        ortho = [-q_vec[1], q_vec[0]] + [0.0] * (len(q_vec) - 2)
        index = FakeKnowledgeIndex()
        index.upsert([self._item()], [ortho])
        rag = RagService(fake, EmbeddingService(fake, sleep=lambda _: None), index, lambda: [1])
        res = Orchestrator(fake, rag=rag).handle(question)
        self.assertEqual([kind for kind, _ in fake.calls], ["classify", "embed"])
        self.assertEqual(res["citations"], [])
        self.assertEqual(res["answer"], NO_GROUNDING_REPLY)
