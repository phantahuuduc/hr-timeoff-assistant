"""Model đoạn văn bản đã tách từ tài liệu chính sách (SDS mục 4.5, HTA-14)."""

from __future__ import annotations

from odoo import fields, models


class AssistantChunk(models.Model):
    _name = "hr.timeoff.assistant.chunk"
    _description = "Đoạn văn bản tài liệu chính sách"
    _order = "document_id, chunk_index asc"

    document_id = fields.Many2one(
        "hr.timeoff.assistant.document",
        string="Tài liệu nguồn",
        required=True,
        ondelete="cascade",
        index=True,
    )
    chunk_index = fields.Integer(string="Thứ tự đoạn", required=True)
    content = fields.Text(string="Nội dung", required=True)
    section_title = fields.Char(string="Tiêu đề mục")
    page_number = fields.Integer(string="Số trang")
    token_count = fields.Integer(string="Số token ước tính")
    vector_id = fields.Char(string="Mã vector", index=True)
    citation_count = fields.Integer(string="Số lần trích dẫn", default=0)

    # Odoo 19 bỏ qua _sql_constraints (DEC-05 / POC-09): bắt buộc dùng models.Constraint.
    _uniq_document_chunk = models.Constraint(
        "UNIQUE(document_id, chunk_index)",
        "Số thứ tự đoạn trong cùng một tài liệu không được trùng.",
    )
