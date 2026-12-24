"""Kiểm thử HTA-14 trong Odoo 19: nạp DOCX, trạng thái tài liệu, thay bản cũ, ACL.

Truy vết: HTA-14 → REQ-DOC-01..03, DEC-04, DEC-05, BR-10 → SDS 3.3.3, 4.4, 4.5 → T-DOC-01..03, T-SEC-08.
"""

from __future__ import annotations

import base64
import io
import zipfile
from unittest.mock import MagicMock

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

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
                      filename="quy_che.docx", raw_bytes=SAMPLE_DOCX):
        attachment = self._new_attachment(filename, raw_bytes)
        return self.Document.create({
            "name": name,
            "category": category,
            "version": version,
            "effective_date": "2027-01-01",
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
