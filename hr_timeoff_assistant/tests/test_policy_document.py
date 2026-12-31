"""Kiểm thử HTA-14 trong Odoo 19: nạp DOCX, trạng thái tài liệu, thay bản cũ, ACL.

Truy vết: HTA-14 → REQ-DOC-01..03, DEC-04, DEC-05, BR-10 → SDS 3.3.3, 4.4, 4.5 → T-DOC-01..03, T-SEC-08.
"""

from __future__ import annotations

import base64
import io
import zipfile
from datetime import timedelta
from unittest.mock import MagicMock, patch

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger

from ..models import assistant_document
from ..services.adapters.odoo_conversation import OdooConversationStore
from ..services.application.indexing_service import IndexingError, IndexingService
from .common import AssistantCase


def _make_docx_bytes(body_xml: str) -> bytes:
    """Tạo tệp DOCX OOXML hợp lệ (kèm styles.xml để tương thích python-docx 1.2)."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Heading1">'
        '<w:name w:val="heading 1"/>'
        '<w:basedOn w:val="Normal"/>'
        "</w:style>"
        "</w:styles>"
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body>"
        "</w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", rels.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels.encode("utf-8"))
        zf.writestr("word/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
    return buf.getvalue()


SAMPLE_DOCX = _make_docx_bytes(
    """
    <w:p>
      <w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
      <w:r><w:t>Điều 1. Nghỉ phép năm</w:t></w:r>
    </w:p>
    <w:p>
      <w:r><w:t>Nhân viên làm đủ 12 tháng được hưởng 12 ngày phép năm.</w:t></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>Loại phép</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Số ngày</w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>Nghỉ cưới</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>3 ngày</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
    """
)
EMPTY_DOCX = _make_docx_bytes("<w:p><w:r><w:t>   </w:t></w:r></w:p>")


@tagged("post_install", "-at_install", "hta_documents")
class TestPolicyDocuments(AssistantCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Document = cls.env["hr.timeoff.assistant.document"]
        cls.Chunk = cls.env["hr.timeoff.assistant.chunk"]
        cls.Attachment = cls.env["ir.attachment"]

    def _new_attachment(self, name, raw_bytes):
        return self.Attachment.create({
            "name": name,
            "raw": raw_bytes,
            "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        })

    def _new_document(self, name="Quy chế mẫu", category="leave", version="1.0",
                      filename="quy_che.docx", raw_bytes=SAMPLE_DOCX, effective_date="2026-01-01"):
        attachment = self._new_attachment(filename, raw_bytes)
        return self.Document.create({
            "name": name,
            "category": category,
            "version": version,
            "effective_date": effective_date,
            "attachment_id": attachment.id,
        })

    # ---------- T-DOC-01 ----------

    def test_t_doc_01_upload_and_extract_vietnamese_docx(self):
        doc = self._new_document(name="Quy chế nghỉ phép 2027")
        self.assertEqual(doc.file_type, "docx")
        self.assertEqual(doc.state, "draft")

        blocks = doc.extract_docx_blocks()
        full_text = "\n".join(b.text for b in blocks)
        self.assertIn("Điều 1. Nghỉ phép năm", full_text)
        self.assertIn("12 ngày phép năm", full_text)
        self.assertIn("Nghỉ cưới | 3 ngày", full_text)

        def fake_indexer(rec, extracted_blocks):
            for idx, block in enumerate(extracted_blocks):
                self.Chunk.create({
                    "document_id": rec.id,
                    "chunk_index": idx,
                    "content": block.text,
                    "section_title": block.section_title,
                })

        doc.action_index(indexer=fake_indexer)
        self.assertEqual(doc.state, "indexed")
        self.assertEqual(doc.chunk_count, len(blocks))
        self.assertTrue(doc.indexed_at)
        self.assertFalse(doc.error_message)

    def test_reject_pdf_and_invalid_files(self):
        pdf_att = self.Attachment.create({
            "name": "quy_che.pdf",
            "datas": base64.b64encode(b"%PDF-1.4 test"),
        })
        with self.assertRaises(ValidationError):
            self.Document.create({
                "name": "PDF không hợp lệ",
                "category": "general",
                "effective_date": "2027-01-01",
                "attachment_id": pdf_att.id,
            })

    # ---------- T-DOC-02 ----------

    def test_t_doc_02_replace_previous_same_category_only(self):
        v1 = self._new_document(name="Phép v1", category="leave", version="1.0")
        other = self._new_document(name="Nội quy v1", category="rule", version="1.0")
        draft_other = self._new_document(name="Phép nháp", category="leave", version="1.5")

        def fake_indexer(rec, blocks):
            self.Chunk.create({
                "document_id": rec.id,
                "chunk_index": 0,
                "content": blocks[0].text,
            })

        v1.action_index(indexer=fake_indexer)
        other.action_index(indexer=fake_indexer)
        self.assertEqual(v1.chunk_count, 1)

        vector_store = MagicMock()
        v2 = self._new_document(name="Phép v2", category="leave", version="2.0")
        v2.action_index(indexer=fake_indexer, vector_store=vector_store)

        self.assertFalse(v1.active)
        self.assertEqual(v1.chunk_count, 0)
        vector_store.delete_by_document.assert_called_once_with(v1.id)
        self.assertTrue(v2.active)
        self.assertTrue(other.active)
        self.assertTrue(draft_other.active)

    # ---------- T-DOC-03 ----------

    def test_t_doc_03_state_lifecycle_and_retrievable_filter(self):
        valid_doc = self._new_document(name="Hợp lệ", category="benefit")
        bad_doc = self._new_document(name="Rỗng", category="general", raw_bytes=EMPTY_DOCX)

        self.assertFalse(valid_doc.is_retrievable())
        self.assertNotIn(valid_doc, self.Document.get_retrievable_documents())

        bad_doc.action_index(indexer=lambda rec, blocks: None)
        self.assertEqual(bad_doc.state, "failed")
        self.assertEqual(bad_doc.retry_count, 1)
        self.assertIn("không có nội dung", bad_doc.error_message)
        self.assertFalse(bad_doc.is_retrievable())
        self.assertNotIn(bad_doc, self.Document.get_retrievable_documents())

        valid_doc.action_index(indexer=lambda rec, blocks: None)  # tách đoạn thật: test_knowledge.py
        self.assertEqual(valid_doc.state, "indexed")
        self.assertTrue(valid_doc.is_retrievable())
        self.assertIn(valid_doc, self.Document.get_retrievable_documents())
        self.assertIn(valid_doc, self.Document.get_retrievable_documents(category="benefit"))
        self.assertNotIn(valid_doc, self.Document.get_retrievable_documents(category="rule"))

    # ---------- Ràng buộc Odoo 19 & ACL ----------

    def test_chunk_unique_constraint_in_postgres(self):
        self.env.cr.execute(
            """
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'hr_timeoff_assistant_chunk'::regclass
              AND contype = 'u'
            """
        )
        names = [row[0] for row in self.env.cr.fetchall()]
        self.assertTrue(any("uniq_document_chunk" in name for name in names), names)

    def test_document_and_chunk_acl(self):
        doc = self._new_document(name="Quy chế ACL", category="general")
        chunk = self.Chunk.create({"document_id": doc.id, "chunk_index": 0, "content": "Nội dung"})

        # Nhân viên chỉ đọc được tài liệu, không đọc chunk và không ghi/tạo/xóa
        self.assertEqual(doc.with_user(self.user_a).read(["name"])[0]["name"], "Quy chế ACL")
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            chunk.with_user(self.user_a).read(["content"])
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            doc.with_user(self.user_a).write({"name": "Sửa trái phép"})
        with mute_logger("odoo.addons.base.models.ir_model"), self.assertRaises(AccessError):
            chunk.with_user(self.user_a).unlink()

        # HR có toàn quyền trên tài liệu và chunk
        doc.with_user(self.user_hr).write({"name": "HR cập nhật"})
        self.assertEqual(doc.name, "HR cập nhật")
        chunk.with_user(self.user_hr).unlink()
        self.assertEqual(doc.chunk_count, 0)


@tagged("post_install", "-at_install", "hta_documents")
class TestPolicyInForce(AssistantCase):
    """T-DOC-04, DEC-21: tải quy chế mới lên thì áp dụng khi nào, và trợ lý dùng bản nào."""

    def setUp(self):
        super().setUp()
        self.Document = self.env["hr.timeoff.assistant.document"].with_user(self.user_hr)
        self.user_mgr = new_test_user(
            self.env, login="hta_quan_ly", groups="base.group_user,hr_holidays.group_hr_holidays_responsible")
        self.today = fields.Date.context_today(self.env.user)
        self.store = MagicMock()
        for name, value in (("knowledge_index", lambda env: self.store),
                            ("indexing_service", lambda env: self._indexer())):
            patcher = patch.object(assistant_document, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.reads = 0
        self.fail_reading = None

    def _indexer(self):
        """Tách đoạn thật, chỉ thay phần embedding và ChromaDB."""
        service = IndexingService(None, None)
        service.index = self._store_chunks
        return service

    def _store_chunks(self, source, chunks):
        self.reads += 1
        if self.fail_reading:
            raise IndexingError(self.fail_reading, store_untouched=True)
        return [f"doc{source.document_id}_c{chunk.index}" for chunk in chunks]

    def upload(self, name, days=0, category="leave", read=True, user=None, **values):
        """Như nhân sự điền form: chọn tệp trong ô tệp, ngày hiệu lực là hôm nay cộng ``days``."""
        document = self.Document.with_user(user or self.user_hr).create({
            "name": name, "category": category, "effective_date": self.today + timedelta(days=days),
            "upload": base64.b64encode(SAMPLE_DOCX), "upload_name": f"{name}.docx", **values})
        if read:
            document.action_index()
        return document

    def in_force(self, user=None):
        return self.Document.with_user(user or self.user_a).get_retrievable_documents().mapped("name")

    def run_cron(self):
        with patch.object(type(self.env["ir.cron"]), "_commit_progress", lambda *args, **kwargs: 100):
            self.env["hr.timeoff.assistant.document"]._cron_read_documents()

    # --- tải lên ---------------------------------------------------------------

    def test_file_chosen_on_the_form_becomes_the_attachment(self):
        document = self.upload("Quy chế 2027", read=False)
        attachment = document.attachment_id
        self.assertEqual((attachment.name, attachment.raw), ("Quy chế 2027.docx", SAMPLE_DOCX))
        self.assertEqual((attachment.res_model, attachment.res_id), (document._name, document.id))
        self.assertEqual((document.upload_name, base64.b64decode(document.upload)), ("Quy chế 2027.docx", SAMPLE_DOCX))
        self.assertEqual(document.with_user(self.user_a).upload_name, "Quy chế 2027.docx")

    def test_who_may_upload(self):
        """Nhân sự và quản trị hệ thống tải lên được; quản lý và nhân viên thì không."""
        admin = new_test_user(self.env, login="hta_quan_tri", groups="base.group_user,base.group_system")
        for user in (self.user_hr, admin):
            with self.subTest(user.login):
                self.assertEqual(self.upload("Quy chế", user=user).usage, "in_force")
        for user in (self.user_a, self.user_mgr):
            with self.subTest(user.login), mute_logger("odoo.addons.base.models.ir_model"), \
                    self.assertRaises(AccessError):
                self.upload("Quy chế", user=user)

    def test_the_list_names_the_uploader_not_the_background_job(self):
        document = self.upload("Quy chế 2027", read=False)
        robot = self.env.ref("base.user_root")
        document.with_user(robot).write({"retry_count": 1})
        self.assertEqual(document.write_uid, robot)
        self.assertEqual(document.uploaded_by, self.user_hr)

    def test_wrong_file_is_refused_on_save(self):
        with self.assertRaises(ValidationError):
            self.Document.create({"name": "Sai", "category": "leave", "upload": base64.b64encode(b"%PDF-1.4"),
                                  "upload_name": "quy_che.pdf"})

    def test_uploading_asks_the_background_job_to_read_right_away(self):
        cron = self.env.ref("hr_timeoff_assistant.cron_read_documents")
        triggers = self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)])
        self.upload("Quy chế 2027", read=False)
        self.assertEqual(self.env["ir.cron.trigger"].search_count([("cron_id", "=", cron.id)]), triggers + 1)

    def test_background_job_reads_and_applies_without_a_click(self):
        self.upload("Bản cũ")
        new = self.upload("Bản mới", read=False)
        self.assertEqual((new.usage, self.in_force()), ("waiting", ["Bản cũ"]))
        self.run_cron()
        self.assertEqual((new.usage, self.in_force()), ("in_force", ["Bản mới"]))

    def test_background_job_gives_up_after_three_failures(self):
        document = self.upload("Quy chế", read=False)
        self.fail_reading = "Dịch vụ embedding chưa sẵn sàng."
        with mute_logger("odoo.addons.hr_timeoff_assistant.models.assistant_document"):
            for _attempt in range(5):
                self.run_cron()
        self.assertEqual((self.reads, document.state, document.usage), (3, "failed", "failed"))
        self.assertIn("chưa sẵn sàng", document.usage_note)
        self.fail_reading = None
        document.action_apply_now()  # nhân sự bấm nút thì đọc lại, đếm lại từ đầu
        self.assertEqual((document.usage, document.retry_count), ("in_force", 0))

    # --- bản nào được dùng -------------------------------------------------------

    def test_new_version_replaces_the_old_one_for_everybody(self):
        old = self.upload("Bản 2026", days=-300)
        new = self.upload("Bản 2027")
        for user in (self.user_a, self.user_mgr, self.user_hr):
            self.assertEqual(self.in_force(user), ["Bản 2027"])
        self.assertEqual((old.active, old.chunk_count, old.usage), (False, 0, "retired"))
        self.store.delete_by_document.assert_called_with(old.id)
        self.assertIn('theo "Bản 2027"', old.usage_note)
        self.assertEqual(new.usage, "in_force")

    def test_future_version_waits_for_its_day(self):
        old = self.upload("Bản 2026", days=-300)
        new = self.upload("Bản 2027", days=30)
        self.assertEqual((self.in_force(), old.active, old.usage, new.usage),
                         (["Bản 2026"], True, "in_force", "upcoming"))
        day = f"{new.effective_date:%d/%m/%Y}"
        self.assertIn(day, old.usage_note)
        self.assertIn(day, new.usage_note)
        shelf = self.Document.with_user(self.user_a).policy_shelf()
        self.assertEqual(([s.title for s in shelf.in_force], [s.title for s in shelf.upcoming]),
                         (["Bản 2026"], ["Bản 2027"]))
        with patch.object(fields.Date, "context_today", staticmethod(lambda record: new.effective_date)):
            self.env.invalidate_all()
            self.assertEqual(self.in_force(), ["Bản 2027"])  # đúng ngày là đổi, chưa cần tác vụ nền
            self.run_cron()
            self.assertEqual((old.active, new.usage), (False, "in_force"))

    def test_older_document_does_not_replace_the_current_one(self):
        self.upload("Bản 2027")
        older = self.upload("Bản 2025", days=-700, read=False)
        self.assertIn("sửa lại ngày hiệu lực", older.usage_note)
        older.action_index()
        self.assertEqual((self.in_force(), older.active, older.usage), (["Bản 2027"], False, "retired"))

    def test_correcting_the_effective_date_takes_effect_at_once(self):
        old, new = self.upload("Bản 2026", days=-300), self.upload("Bản 2027", days=30)
        new.effective_date = self.today
        self.assertEqual((self.in_force(), old.active), (["Bản 2027"], False))

    def test_other_categories_stay(self):
        self.upload("Nội quy", category="rule")
        self.upload("Quy chế")
        self.assertEqual(sorted(self.in_force()), ["Nội quy", "Quy chế"])

    def test_replacing_the_file_stops_the_old_text_at_once(self):
        document = self.upload("Quy chế")
        document.write({"upload": base64.b64encode(SAMPLE_DOCX), "upload_name": "ban_sua.docx"})
        self.assertEqual((document.state, self.in_force()), ("draft", []))
        self.run_cron()
        self.assertEqual((document.usage, self.in_force(), document.attachment_id.name),
                         ("in_force", ["Quy chế"], "ban_sua.docx"))

    def test_saving_other_fields_does_not_read_again(self):
        document = self.upload("Quy chế")
        document.write({"name": "Quy chế nghỉ phép", "version": "1.1"})
        self.assertEqual((document.state, self.reads), ("indexed", 1))
        self.assertEqual(self.Document.policy_shelf().in_force[0].title, "Quy chế nghỉ phép")

    def test_going_back_to_the_previous_version(self):
        """Bản mới tải nhầm: bỏ bản mới, dùng lại bản cũ. Bản cũ đã bị gỡ khỏi kho nên phải đọc lại."""
        old, new = self.upload("Bản 2026", days=-300), self.upload("Bản 2027")
        new.active = False
        self.assertEqual(self.in_force(), [])
        old.active = True
        self.assertEqual(old.state, "draft")
        self.run_cron()
        self.assertEqual((old.usage, self.in_force(), old.chunk_count > 0), ("in_force", ["Bản 2026"], True))

    # --- form ------------------------------------------------------------------

    def test_form_explains_what_will_happen_before_saving(self):
        self.upload("Quy chế 2026", days=-300)
        # Trình duyệt tự điền tên tệp vào ô ẩn khi chọn tệp; ``Form`` không ghi được ô ẩn nên đưa qua giá trị mặc định.
        with Form(self.Document.with_context(default_upload_name="Quy_che_nghi_phep_2027.docx")) as form:
            form.upload = base64.b64encode(SAMPLE_DOCX)
            form.category = "leave"
            self.assertEqual((form.name, form.version, form.effective_date),
                             ("Quy che nghi phep 2027", "2.0", self.today))
            self.assertIn('thay cho "Quy chế 2026"', form.usage_note)
        self.assertEqual(form.record.usage, "waiting")
        result = form.record.action_apply_now()
        self.assertEqual((result["params"]["type"], self.in_force()), ("success", [form.record.name]))

    # --- hội thoại đang mở ----------------------------------------------------------

    def test_answers_given_under_the_old_policy_are_marked(self):
        old = self.upload("Bản 2026", days=-300)
        old.indexed_at = fields.Datetime.now() - timedelta(days=1)
        store = OdooConversationStore(self.env(user=self.user_a))
        conversation = store.create()
        store.add_reply(conversation, {
            "answer": "Được nghỉ 3 ngày [1].", "intent": "policy_query", "confidence": 1.0, "classify_ms": 0,
            "tool_calls": [], "citations": [{"document_id": old.id}], "token_in": 0, "token_out": 0})
        self.assertEqual([m.old_policy for m in store.recent(conversation, 10)], [False])
        self.upload("Bản 2027")
        self.assertEqual([m.old_policy for m in store.recent(conversation, 10)], [True])
