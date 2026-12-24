"""Kiểm tra và trích xuất văn bản từ tệp tài liệu quy chế DOCX.

Truy vết: HTA-14 → REQ-DOC-01..03, DEC-04 → SDS 3.3.3, 4.4, 4.5, 5.2 → T-DOC-01..03.

Phạm vi MVP:
- Chỉ chấp nhận định dạng DOCX, dung lượng tối đa 20 MB.
- Trích văn bản theo thứ tự tài liệu (đoạn văn và bảng), giữ tiêu đề mục để
  phục vụ tách đoạn ở HTA-15.
- Dùng ``python-docx`` khi có sẵn (ảnh Docker Odoo 19); có bộ đọc dự phòng
  bằng thư viện chuẩn (``zipfile`` + XML) để chạy kiểm thử cục bộ.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree as ET

MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB (REQ-DOC-01)
ALLOWED_EXTENSIONS_MVP = (".docx",)
ALLOWED_EXTENSIONS_WITH_PDF = (".docx", ".pdf")

DOCUMENT_STATES = ("draft", "processing", "indexed", "failed")
DOCUMENT_CATEGORIES = ("general", "leave", "benefit", "rule")

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_NS = {"w": _W_NS}


class DocumentValidationError(ValueError):
    """Tệp tài liệu không hợp lệ (sai định dạng, vượt dung lượng hoặc hỏng)."""


class DocumentExtractionError(ValueError):
    """Không thể trích xuất nội dung văn bản từ tệp tài liệu."""


@dataclass(frozen=True)
class DocumentBlock:
    """Một khối văn bản trích xuất từ DOCX (đoạn văn hoặc bảng)."""

    kind: str  # "heading", "paragraph", "table"
    text: str
    section_title: str = ""


def _normalize_whitespace(text: str) -> str:
    """Chuẩn hóa khoảng trắng nội dòng, giữ nguyên ký tự tiếng Việt."""
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def validate_policy_file(
    filename: str | None,
    content: bytes | None,
    *,
    allow_pdf: bool = False,
) -> str:
    """Kiểm tra tên tệp, định dạng, dung lượng và cấu trúc tệp quy chế.

    Trả về ``file_type`` (``"docx"`` hoặc ``"pdf"``).
    Ném ``DocumentValidationError`` bằng tiếng Việt nếu không hợp lệ.
    """
    if not filename or not filename.strip():
        raise DocumentValidationError("Vui lòng chọn tệp tài liệu có tên hợp lệ.")

    if not content:
        raise DocumentValidationError("Tệp tài liệu đang trống, không thể nạp.")

    ext = os.path.splitext(filename.strip())[1].lower()
    allowed = ALLOWED_EXTENSIONS_WITH_PDF if allow_pdf else ALLOWED_EXTENSIONS_MVP
    if ext not in allowed:
        if ext == ".pdf" and not allow_pdf:
            raise DocumentValidationError(
                "Phiên bản MVP chỉ chấp nhận tệp định dạng DOCX (.docx). "
                "Tệp PDF chưa được bật vì cần bước xem trước đoạn (DEC-04)."
            )
        raise DocumentValidationError(
            "Định dạng tệp không được hỗ trợ. Hệ thống chỉ chấp nhận tệp "
            f"{', '.join(allowed)}."
        )

    if len(content) > MAX_FILE_SIZE_BYTES:
        size_mb = len(content) / (1024 * 1024)
        raise DocumentValidationError(
            f"Tệp vượt quá giới hạn 20 MB (dung lượng hiện tại: {size_mb:.1f} MB)."
        )

    if ext == ".docx":
        _validate_docx_archive(content)
        return "docx"

    return "pdf"


def _validate_docx_archive(content: bytes) -> None:
    """Kiểm tra tệp DOCX có phải gói OOXML hợp lệ chứa ``word/document.xml``."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if "word/document.xml" not in archive.namelist():
                raise DocumentValidationError(
                    "Tệp DOCX không hợp lệ hoặc bị hỏng (thiếu nội dung tài liệu)."
                )
    except zipfile.BadZipFile as exc:
        raise DocumentValidationError(
            "Tệp không phải định dạng DOCX hợp lệ hoặc đã bị hỏng."
        ) from exc


def _is_heading_style(style_name: str) -> bool:
    lowered = style_name.strip().lower()
    return lowered.startswith("heading") or lowered.startswith("title")


def _extract_with_python_docx(content: bytes) -> list[DocumentBlock]:
    """Trích khối văn bản bằng ``python-docx`` theo đúng thứ tự trong body."""
    from docx import Document  # type: ignore[import-not-found]
    from docx.oxml.table import CT_Tbl  # type: ignore[import-not-found]
    from docx.oxml.text.paragraph import CT_P  # type: ignore[import-not-found]
    from docx.table import Table  # type: ignore[import-not-found]
    from docx.text.paragraph import Paragraph  # type: ignore[import-not-found]

    doc = Document(io.BytesIO(content))
    blocks: list[DocumentBlock] = []
    current_section = ""

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = _normalize_whitespace(para.text)
            if not text:
                continue
            style_name = para.style.name if para.style is not None else ""
            if _is_heading_style(style_name):
                current_section = text
                blocks.append(
                    DocumentBlock(
                        kind="heading",
                        text=text,
                        section_title=current_section,
                    )
                )
            else:
                blocks.append(
                    DocumentBlock(
                        kind="paragraph",
                        text=text,
                        section_title=current_section,
                    )
                )
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            rows_text: list[str] = []
            for row in table.rows:
                cells = [
                    _normalize_whitespace(cell.text.replace("\n", " "))
                    for cell in row.cells
                ]
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if rows_text:
                blocks.append(
                    DocumentBlock(
                        kind="table",
                        text="\n".join(rows_text),
                        section_title=current_section,
                    )
                )

    return blocks


def _extract_with_stdlib_xml(content: bytes) -> list[DocumentBlock]:
    """Bộ trích DOCX dự phòng dùng thư viện chuẩn (khi chưa cài ``python-docx``)."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            xml_bytes = archive.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise DocumentExtractionError(
            "Không thể đọc nội dung tệp DOCX (tệp bị hỏng hoặc sai cấu trúc)."
        ) from exc

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise DocumentExtractionError(
            "Không thể phân tích cấu trúc XML của tệp DOCX."
        ) from exc

    body = root.find("w:body", _NS)
    if body is None:
        return []

    blocks: list[DocumentBlock] = []
    current_section = ""

    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            text = _normalize_whitespace("".join(child.itertext()))
            if not text:
                continue
            style_name = ""
            p_pr = child.find("w:pPr", _NS)
            if p_pr is not None:
                p_style = p_pr.find("w:pStyle", _NS)
                if p_style is not None:
                    style_name = p_style.attrib.get(f"{{{_W_NS}}}val", "")
            if _is_heading_style(style_name):
                current_section = text
                blocks.append(
                    DocumentBlock(
                        kind="heading",
                        text=text,
                        section_title=current_section,
                    )
                )
            else:
                blocks.append(
                    DocumentBlock(
                        kind="paragraph",
                        text=text,
                        section_title=current_section,
                    )
                )
        elif tag == "tbl":
            rows_text: list[str] = []
            for row in child.findall("w:tr", _NS):
                cells: list[str] = []
                for cell in row.findall("w:tc", _NS):
                    cell_paras = [
                        _normalize_whitespace("".join(p.itertext()))
                        for p in cell.findall("w:p", _NS)
                    ]
                    cell_paras = [p for p in cell_paras if p]
                    cells.append(" ".join(cell_paras))
                if any(cells):
                    rows_text.append(" | ".join(cells))
            if rows_text:
                blocks.append(
                    DocumentBlock(
                        kind="table",
                        text="\n".join(rows_text),
                        section_title=current_section,
                    )
                )

    return blocks


def extract_docx_blocks(content: bytes) -> list[DocumentBlock]:
    """Trích danh sách khối văn bản (tiêu đề, đoạn, bảng) từ tệp DOCX."""
    _validate_docx_archive(content)
    try:
        blocks = _extract_with_python_docx(content)
    except ImportError:
        blocks = _extract_with_stdlib_xml(content)

    if not blocks:
        raise DocumentExtractionError(
            "Tệp DOCX không có nội dung văn bản để lập chỉ mục."
        )
    return blocks


def extract_docx_text(content: bytes) -> str:
    """Trích toàn bộ văn bản chuẩn hóa từ tệp DOCX."""
    blocks = extract_docx_blocks(content)
    return "\n\n".join(block.text for block in blocks)
