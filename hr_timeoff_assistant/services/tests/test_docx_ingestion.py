"""Kiểm thử thuần Python cho bộ kiểm tra và trích xuất DOCX (HTA-14, DEC-04, T-DOC-01).

Chạy từ thư mục ``hr_timeoff_assistant``:
    python -m unittest services.tests.test_docx_ingestion
"""

from __future__ import annotations

import io
import unittest
import zipfile
from pathlib import Path

from ..adapters import docx_ingestion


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


SAMPLE_POLICY_DOCX = _make_docx_bytes(
    """
    <w:p>
      <w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
      <w:r><w:t>Điều 1. Quy định nghỉ phép năm</w:t></w:r>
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


class TestDocxValidation(unittest.TestCase):
    def test_valid_docx_accepted(self):
        self.assertEqual(
            docx_ingestion.validate_policy_file("quy_che.docx", SAMPLE_POLICY_DOCX),
            "docx",
        )

    def test_empty_filename_rejected(self):
        with self.assertRaises(docx_ingestion.DocumentValidationError):
            docx_ingestion.validate_policy_file("", SAMPLE_POLICY_DOCX)

    def test_empty_content_rejected(self):
        with self.assertRaises(docx_ingestion.DocumentValidationError):
            docx_ingestion.validate_policy_file("quy_che.docx", b"")

    def test_pdf_rejected_in_mvp(self):
        with self.assertRaises(docx_ingestion.DocumentValidationError) as ctx:
            docx_ingestion.validate_policy_file("quy_che.pdf", b"%PDF-1.4 sample")
        self.assertIn("DOCX", str(ctx.exception))

    def test_unsupported_extension_rejected(self):
        for bad_name in ("quy_che.txt", "quy_che.doc", "quy_che.xlsx", "khong_duoi"):
            with self.subTest(filename=bad_name):
                with self.assertRaises(docx_ingestion.DocumentValidationError):
                    docx_ingestion.validate_policy_file(bad_name, b"hello")

    def test_oversized_file_rejected(self):
        too_big = b"0" * (docx_ingestion.MAX_FILE_SIZE_BYTES + 1)
        with self.assertRaises(docx_ingestion.DocumentValidationError) as ctx:
            docx_ingestion.validate_policy_file("lon_hon_20mb.docx", too_big)
        self.assertIn("20 MB", str(ctx.exception))

    def test_corrupted_docx_rejected(self):
        with self.assertRaises(docx_ingestion.DocumentValidationError):
            docx_ingestion.validate_policy_file("gia_mao.docx", b"not a zip file")

    def test_zip_without_document_xml_rejected(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("readme.txt", "hello")
        with self.assertRaises(docx_ingestion.DocumentValidationError):
            docx_ingestion.validate_policy_file("thieu_xml.docx", buf.getvalue())


class TestDocxExtraction(unittest.TestCase):
    def test_extracts_heading_paragraph_and_table_in_order(self):
        blocks = docx_ingestion.extract_docx_blocks(SAMPLE_POLICY_DOCX)
        self.assertEqual(len(blocks), 3)
        self.assertEqual(blocks[0].kind, "heading")
        self.assertEqual(blocks[0].text, "Điều 1. Quy định nghỉ phép năm")
        self.assertEqual(blocks[1].kind, "paragraph")
        self.assertEqual(blocks[1].section_title, "Điều 1. Quy định nghỉ phép năm")
        self.assertIn("12 ngày phép năm", blocks[1].text)
        self.assertEqual(blocks[2].kind, "table")
        self.assertIn("Nghỉ cưới | 3 ngày", blocks[2].text)

    def test_extract_text_joins_all_blocks(self):
        text = docx_ingestion.extract_docx_text(SAMPLE_POLICY_DOCX)
        self.assertIn("Điều 1. Quy định nghỉ phép năm", text)
        self.assertIn("Nghỉ cưới | 3 ngày", text)

    def test_empty_docx_raises_extraction_error(self):
        empty_docx = _make_docx_bytes("<w:p><w:r><w:t>   </w:t></w:r></w:p>")
        with self.assertRaises(docx_ingestion.DocumentExtractionError):
            docx_ingestion.extract_docx_blocks(empty_docx)

    def test_real_repo_docx_sample(self):
        sample = Path(__file__).resolve().parents[3] / "docs" / "research" / "evidence" / "quyche.docx"
        if not sample.exists():
            self.skipTest("Không có tệp quyche.docx mẫu")
        content = sample.read_bytes()
        self.assertEqual(docx_ingestion.validate_policy_file(sample.name, content), "docx")
        text = docx_ingestion.extract_docx_text(content)
        self.assertTrue(text.strip())
