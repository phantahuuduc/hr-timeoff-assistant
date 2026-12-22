# -*- coding: utf-8 -*-
"""T-CHAT-01..03, T-INT-01..02, T-DOC-01..03, T-RAG-01..04."""
import base64
import os
import unittest

from odoo.tests.common import tagged

from . import common as C
from .common import HtaCommon, HtaHttpCommon
from .fake_llm import (FakeLlmClient, auth_error, intent, rate_limit_error,
                       text, timeout_error)

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures')

# Câu dự phòng tiếng Việt QUY ĐỊNH (REQ-CHAT-07). Chỉnh cho khớp bản chốt của vùng 02.
FALLBACKS = {
    'timeout': 'Trợ lý đang phản hồi chậm',
    'auth': 'chưa được cấu hình khóa',
    'rate_limit': 'quá nhiều yêu cầu',
}


@tagged('post_install', '-at_install')
class TestChat(HtaHttpCommon):

    def test_chat_01_send_ok(self):
        """REQ-CHAT-02: chat/send trả status=ok, tin nhắn được lưu."""
        self.authenticate('nv_a', 'nv_a')
        fake = FakeLlmClient([text('Xin chào, tôi là trợ lý HR.')])
        with C.use_fake_llm(fake):
            res = self.rpc(C.ROUTE_SEND, message='Xin chào')
        self.assertEqual(res.get('status'), 'ok')
        msgs = self.env[C.M_MESSAGE].sudo().search([('create_uid', '=', self.u_a.id)])
        self.assertGreaterEqual(len(msgs), 2, 'Phải lưu cả tin người dùng và tin trợ lý')

    def test_chat_02_fallback_messages(self):
        """REQ-CHAT-07: timeout / lỗi xác thực / 429 -> đúng câu tiếng Việt quy định."""
        self.authenticate('nv_a', 'nv_a')
        for kind, err in (('timeout', timeout_error()), ('auth', auth_error()),
                          ('rate_limit', rate_limit_error())):
            with self.subTest(kind=kind), C.use_fake_llm(FakeLlmClient([err])):
                res = self.rpc(C.ROUTE_SEND, message='Quy chế nghỉ phép?')
                reply = res.get('reply') or res.get('message') or ''
                self.assertIn(FALLBACKS[kind], reply)
                self.assertNotRegex(reply, r'Traceback|Exception|FakeApiError')

    def test_chat_03_open_from_any_screen(self):
        """REQ-CHAT-01: KỊCH BẢN TAY (không tự động hóa được ổn định).

        Đây là ca ghi nhận để Test_Case_Matrix có đủ 38 dòng; chạy tay theo
        docs/testing/E2E_Scenarios.md mục "T-CHAT-03". Ở đây chỉ kiểm điều kiện cần:
        asset JS của systray có trong bundle backend.
        """
        bundle = self.env['ir.qweb']._get_asset_nodes('web.assets_backend')
        self.assertTrue(any(C.MODULE in str(n) for n in bundle),
                        'Asset của systray chưa nằm trong web.assets_backend')


@tagged('post_install', '-at_install')
class TestIntent(HtaCommon):

    LABELS = ('policy_question', 'leave_balance', 'leave_request', 'my_requests',
              'pending_approvals', 'calendar_conflict', 'out_of_scope')

    def test_int_01_routing_with_fake_labels(self):
        """REQ-INT-01: định tuyến đúng theo nhãn giả. Độ chính xác ≥ 90% đo ở bộ đánh giá (mục 5)."""
        expected_tool = {'leave_balance': C.TOOL_BALANCE, 'my_requests': C.TOOL_MY_REQUESTS,
                         'calendar_conflict': C.TOOL_CONFLICTS}
        for label in self.LABELS:
            with self.subTest(label=label):
                fake = FakeLlmClient([intent(label), text('ok')])
                with C.use_fake_llm(fake):
                    res = C.send_chat(self.env(user=self.u_a), 'câu mẫu')
                self.assertEqual(res.get('intent'), label)
                if label == 'policy_question':
                    self.assertTrue(res.get('route') in ('rag', 'policy'))
                if label == 'out_of_scope':
                    self.assertEqual(res.get('route'), 'refuse')
                if label in expected_tool:
                    self.assertEqual(res.get('route'), 'tool')

    def test_int_02_out_of_scope_refusal(self):
        """REQ-INT-03: lương, hợp đồng, kỷ luật, chủ đề không liên quan -> từ chối ngắn gọn."""
        questions = ['Lương tháng này của tôi là bao nhiêu?', 'Hợp đồng của tôi hết hạn khi nào?',
                     'Tôi bị kỷ luật thì xử lý thế nào?', 'Hôm nay giá vàng bao nhiêu?']
        for q in questions:
            with self.subTest(q=q):
                fake = FakeLlmClient([intent('out_of_scope')])
                with C.use_fake_llm(fake):
                    res = C.send_chat(self.env(user=self.u_a), q)
                reply = res['reply']
                self.assertLess(len(reply), 400, 'Từ chối phải ngắn gọn')
                self.assertRegex(reply.lower(), r'phạm vi|nghỉ phép|quy chế')       # nêu phạm vi hỗ trợ
                self.assertRegex(reply.lower(), r'phòng nhân sự|liên hệ|kênh')       # gợi ý kênh phù hợp
                self.assertNotRegex(reply, r'\d{2,}')                                 # không suy đoán số liệu
                self.assertEqual(fake.call_count, 1, 'Không được gọi mô hình sinh câu trả lời')


@unittest.skipUnless(C.has_module(C.PATH_VECTOR), 'Chưa triển khai vector_store / tài liệu (RAG)')
@tagged('post_install', '-at_install')
class TestDocuments(HtaCommon):

    def _upload(self, name, raw, user=None):
        Doc = self.env[C.M_DOCUMENT].with_user(user or self.u_hr)
        return Doc.create({'name': name, 'category': 'nghi_phep',
                           'file': base64.b64encode(raw), 'filename': name})

    def _sample_docx(self):
        with open(os.path.join(FIXTURES, 'quy_che_mau.docx'), 'rb') as fh:
            return fh.read()

    def test_doc_01_ingest_docx_vietnamese_with_table(self):
        """REQ-DOC-01, POC-13: DOCX tiếng Việt có bảng -> indexed, đoạn giữ nguyên dấu."""
        doc = self._upload('quy_che_mau.docx', self._sample_docx())
        doc.action_index()
        self.assertEqual(doc.state, 'indexed')
        chunks = C.mod(C.PATH_VECTOR).get_chunks(self.env, doc.id)
        joined = ' '.join(chunks)
        for phrase in ('Nghỉ phép năm', 'thử việc', 'Quốc khánh'):
            self.assertIn(phrase, joined, 'Mất dấu tiếng Việt hoặc mất nội dung bảng')

    def test_doc_02_replace_old_version(self):
        """REQ-DOC-03, BR-10: nạp bản mới cùng danh mục -> bản cũ inactive, đoạn bị gỡ khỏi Chroma."""
        old = self._upload('quy_che_v1.docx', self._sample_docx())
        old.action_index()
        new = self._upload('quy_che_v2.docx', self._sample_docx())
        new.action_index()
        self.assertFalse(old.active)
        self.assertTrue(new.active)
        self.assertEqual(C.mod(C.PATH_VECTOR).get_chunks(self.env, old.id), [])

    def test_doc_03_state_machine(self):
        """REQ-DOC-02: draft -> processing -> indexed; tệp hỏng -> failed; chỉ indexed được truy hồi."""
        good = self._upload('ok.docx', self._sample_docx())
        self.assertEqual(good.state, 'draft')
        self.assertFalse(C.mod(C.PATH_VECTOR).is_retrievable(self.env, good.id), 'draft không được truy hồi')
        good.action_index()
        self.assertEqual(good.state, 'indexed')
        self.assertTrue(C.mod(C.PATH_VECTOR).is_retrievable(self.env, good.id))
        self.assertGreater(good.chunk_count, 0)
        self.assertTrue(good.indexed_at)
        self.assertFalse(good.error_message)

        bad = self._upload('hong.docx', b'khong phai docx')
        bad.action_index()
        self.assertEqual(bad.state, 'failed')
        self.assertTrue(bad.error_message)
        self.assertFalse(C.mod(C.PATH_VECTOR).is_retrievable(self.env, bad.id))
        # trường chỉ-đọc cho hr
        for f in ('chunk_count', 'indexed_at', 'error_message'):
            self.assertTrue(good._fields[f].readonly, f'{f} phải chỉ-đọc')


@unittest.skipUnless(C.has_module(C.PATH_VECTOR) and C.has_module(C.PATH_CHUNKER), 'Chưa triển khai RAG / chunker')
@tagged('post_install', '-at_install')
class TestRag(HtaCommon):

    CITED = 'Nghỉ kết hôn được 3 ngày làm việc [Quy chế nghỉ phép, Điều 5.1].'

    def _ask(self, fake, q='Nghỉ cưới được mấy ngày?'):
        with C.use_fake_llm(fake):
            return C.send_chat(self.env(user=self.u_a), q)

    def test_rag_01_citation_required(self):
        """REQ-RAG-03: có nguồn -> giữ; thiếu nguồn -> thay bằng câu 'chưa có căn cứ'."""
        ok = self._ask(FakeLlmClient([intent('policy_question'),
                                      text(self.CITED, sources=[{'title': 'Quy chế nghỉ phép', 'chunk_index': 0}])]))
        self.assertTrue(ok.get('sources'))
        self.assertIn('3 ngày', ok['reply'])
        no_src = self._ask(FakeLlmClient([intent('policy_question'), text('Nghỉ cưới được 3 ngày.', sources=[])]))
        self.assertIn('chưa có căn cứ', no_src['reply'])
        self.assertNotIn('3 ngày', no_src['reply'])

    def test_rag_02_distance_threshold(self):
        """REQ-RAG-04: khoảng cách > 0,38 -> không gọi mô hình sinh, trả câu từ chối."""
        from unittest.mock import patch
        fake = FakeLlmClient([intent('policy_question')])
        far = [{'text': 'x', 'distance': 0.39, 'metadata': {}}]
        with patch.object(C.mod(C.PATH_VECTOR), 'query', return_value=far):
            res = self._ask(fake)
        self.assertEqual(fake.call_count, 1, 'Chỉ lần gọi phân loại ý định; không gọi sinh câu trả lời')
        self.assertIn('chưa có căn cứ', res['reply'])
        # sát ngưỡng: 0,38 vẫn được dùng
        near = [{'text': 'x', 'distance': 0.38, 'metadata': {'title': 'Quy chế'}}]
        fake2 = FakeLlmClient([intent('policy_question'), text(self.CITED, sources=[{'title': 'Quy chế'}])])
        with patch.object(C.mod(C.PATH_VECTOR), 'query', return_value=near):
            self._ask(fake2)
        self.assertEqual(fake2.call_count, 2)

    def test_rag_03_chunker(self):
        """REQ-RAG-01: 400 token, chồng lấn 60, tiêu đề mục ở đầu mỗi đoạn, đủ metadata."""
        chunker = C.mod(C.PATH_CHUNKER)
        body = ' '.join(f'từ{i}' for i in range(1500))
        doc = {'document_id': 7, 'title': 'Quy chế', 'category': 'nghi_phep',
               'sections': [{'heading': 'Điều 2. Nghỉ phép năm', 'page': 1, 'text': body},
                            {'heading': 'Điều 3. Đăng ký nghỉ', 'page': 2, 'text': 'Ngắn.'}]}
        chunks = chunker.split_document(doc, size=400, overlap=60)
        self.assertGreater(len(chunks), 3)
        for i, ch in enumerate(chunks):
            self.assertTrue(ch['text'].startswith(('Điều 2. Nghỉ phép năm', 'Điều 3. Đăng ký nghỉ')))
            self.assertEqual(set(ch['metadata']) >= {'document_id', 'title', 'category', 'page', 'chunk_index'}, True)
            self.assertEqual(ch['metadata']['chunk_index'], i)
        first, second = chunks[0]['text'].split(), chunks[1]['text'].split()
        shared = [w for w in first[-80:] if w in second[:80] and w.startswith('từ')]
        self.assertGreaterEqual(len(shared), 50, 'Chồng lấn phải xấp xỉ 60 token')

    def test_rag_04_embedding_and_vector_store(self):
        """REQ-RAG-02: collection theo database; sinh theo lô 20; lô lỗi thử lại tối đa 2 lần rồi failed."""
        vs = C.mod(C.PATH_VECTOR)
        self.assertNotEqual(vs.collection_name('db_one'), vs.collection_name('db_two'))
        self.assertIn('db_one', vs.collection_name('db_one'))

        batches = []
        attempts = {'n': 0}

        def fake_embed(texts):
            batches.append(len(texts))
            return [[0.1] * 8 for _ in texts]

        def flaky_embed(texts):
            attempts['n'] += 1
            raise RuntimeError('lô lỗi giả lập')

        embedded = vs.embed_in_batches([f'đoạn {i}' for i in range(45)], embed=fake_embed, batch_size=20)
        self.assertEqual(batches, [20, 20, 5])
        self.assertEqual(len(embedded), 45)
        with self.assertRaises(Exception):
            vs.embed_in_batches(['a'] * 5, embed=flaky_embed, batch_size=20, max_retries=2)
        self.assertEqual(attempts['n'], 3, '1 lần đầu + tối đa 2 lần thử lại')
