"""Model tài liệu chính sách nhân sự và vòng đời nạp DOCX (HTA-14).

Đáp ứng:
- REQ-DOC-01 & DEC-04: tải tệp DOCX ≤ 20 MB, lưu qua ``ir.attachment``.
- REQ-DOC-02: vòng đời trạng thái ``draft`` → ``processing`` → ``indexed`` / ``failed``.
- REQ-DOC-03 & BR-10: khi bản mới cùng danh mục được lập chỉ mục, bản cũ chuyển
  ``active = False`` và toàn bộ chunk/vector cũ bị gỡ bỏ.
- REQ-RAG-01, REQ-RAG-02 (HTA-15): nút **Lập chỉ mục** tách đoạn, tạo embedding và nạp ChromaDB.
"""

from __future__ import annotations

import base64
import logging
import os

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..services.bootstrap import (
    DocumentExtractionError,
    DocumentValidationError,
    IndexingError,
    KnowledgeError,
    PolicySource,
    extract_docx_blocks,
    extract_docx_text,
    indexing_service,
    knowledge_index,
    validate_policy_file,
)

_logger = logging.getLogger(__name__)


class AssistantDocument(models.Model):
    _name = "hr.timeoff.assistant.document"
    _description = "Tài liệu chính sách nhân sự"
    _order = "category, version desc"

    name = fields.Char(string="Tiêu đề", required=True)
    category = fields.Selection(
        [
            ("general", "Quy chế chung"),
            ("leave", "Nghỉ phép"),
            ("benefit", "Nghỉ chế độ"),
            ("rule", "Nội quy lao động"),
        ],
        string="Danh mục",
        required=True,
        index=True,
    )
    version = fields.Char(string="Phiên bản", default="1.0")
    effective_date = fields.Date(string="Ngày hiệu lực", required=True)
    attachment_id = fields.Many2one(
        "ir.attachment",
        string="Tệp đính kèm",
        required=True,
        ondelete="restrict",
    )
    file_type = fields.Selection(
        [("pdf", "PDF"), ("docx", "DOCX")],
        string="Định dạng",
        compute="_compute_file_type",
        store=True,
    )
    state = fields.Selection(
        [
            ("draft", "Chờ xử lý"),
            ("processing", "Đang xử lý"),
            ("indexed", "Đã lập chỉ mục"),
            ("failed", "Lỗi"),
        ],
        string="Trạng thái",
        default="draft",
        required=True,
        index=True,
    )
    active = fields.Boolean(string="Đang hiệu lực", default=True, index=True)
    chunk_ids = fields.One2many(
        "hr.timeoff.assistant.chunk",
        "document_id",
        string="Đoạn văn bản",
    )
    chunk_count = fields.Integer(
        string="Số đoạn",
        compute="_compute_chunk_count",
        store=True,
    )
    indexed_at = fields.Datetime(string="Lập chỉ mục lúc", readonly=True)
    error_message = fields.Text(string="Thông điệp lỗi", readonly=True)
    retry_count = fields.Integer(string="Số lần thử lại", default=0, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._bind_attachment()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "attachment_id" in vals:
            self._bind_attachment()
        return res

    def _bind_attachment(self):
        """Gắn tệp đính kèm vào tài liệu để nhân viên đọc được khi bấm nguồn trích dẫn (REQ-RAG-03)."""
        for rec in self:
            attachment = rec.attachment_id
            if not attachment:
                continue
            att_sudo = attachment.sudo()
            if att_sudo.res_model == self._name and att_sudo.res_id == rec.id:
                continue
            if attachment.has_access("write"):
                attachment.write({"res_model": self._name, "res_id": rec.id})
            elif not att_sudo.res_model and not att_sudo.res_id:
                # Chỉ gắn tệp quy chế chung chưa thuộc bản ghi nào (không phải dữ liệu cá nhân).
                att_sudo.write({"res_model": self._name, "res_id": rec.id})

    @api.depends("attachment_id", "attachment_id.name")
    def _compute_file_type(self):
        for rec in self:
            filename = rec.attachment_id.name or ""
            ext = os.path.splitext(filename.strip())[1].lower()
            if ext == ".docx":
                rec.file_type = "docx"
            elif ext == ".pdf":
                rec.file_type = "pdf"
            else:
                rec.file_type = False

    @api.depends("chunk_ids")
    def _compute_chunk_count(self):
        for rec in self:
            rec.chunk_count = len(rec.chunk_ids)

    @api.constrains("attachment_id")
    def _check_attachment(self):
        for rec in self:
            if not rec.attachment_id:
                continue
            raw_bytes = rec._get_attachment_bytes()
            try:
                validate_policy_file(
                    rec.attachment_id.name,
                    raw_bytes,
                    allow_pdf=False,
                )
            except DocumentValidationError as exc:
                raise ValidationError(str(exc)) from exc

    def _get_attachment_bytes(self) -> bytes:
        self.ensure_one()
        datas = self.attachment_id.datas
        if not datas:
            return b""
        if isinstance(datas, bytes):
            return base64.b64decode(datas)
        return base64.b64decode(datas.encode("ascii"))

    def extract_docx_blocks(self):
        """Trích các khối văn bản từ tệp DOCX đính kèm (phục vụ HTA-15)."""
        self.ensure_one()
        raw_bytes = self._get_attachment_bytes()
        validate_policy_file(self.attachment_id.name, raw_bytes, allow_pdf=False)
        return extract_docx_blocks(raw_bytes)

    def extract_text(self) -> str:
        """Trích toàn bộ văn bản chuẩn hóa từ tệp DOCX đính kèm."""
        self.ensure_one()
        raw_bytes = self._get_attachment_bytes()
        validate_policy_file(self.attachment_id.name, raw_bytes, allow_pdf=False)
        return extract_docx_text(raw_bytes)

    def deactivate_previous(self, vector_store=None):
        """Vô hiệu hóa các bản quy chế cũ đã lập chỉ mục cùng danh mục (REQ-DOC-03)."""
        for rec in self:
            previous_docs = self.search(
                [
                    ("category", "=", rec.category),
                    ("id", "!=", rec.id),
                    ("state", "=", "indexed"),
                    ("active", "=", True),
                ]
            )
            for old_doc in previous_docs:
                if vector_store is not None:
                    vector_store.delete_by_document(old_doc.id)
                if old_doc.chunk_ids:
                    old_doc.chunk_ids.unlink()
                old_doc.write({"active": False})

    def is_retrievable(self) -> bool:
        """Chỉ tài liệu đang hiệu lực và đã lập chỉ mục mới được truy hồi (REQ-DOC-02, 03)."""
        self.ensure_one()
        return bool(self.active and self.state == "indexed")

    @api.model
    def get_retrievable_documents(self, category: str | None = None):
        """Trả về tập tài liệu được phép tham gia truy hồi RAG (T-DOC-03).

        Loại bỏ hoàn toàn tài liệu ở trạng thái ``draft``, ``processing``,
        ``failed`` hoặc bản cũ đã bị vô hiệu hóa (``active = False``).
        """
        domain = [("state", "=", "indexed"), ("active", "=", True)]
        if category:
            domain.append(("category", "=", category))
        return self.search(domain)

    def action_mark_processing(self):
        """Chuyển trạng thái sang đang xử lý trước khi tách đoạn và lập chỉ mục."""
        self.write({"state": "processing", "error_message": False})

    def action_mark_indexed(self, vector_store=None):
        """Đánh dấu đã lập chỉ mục thành công và vô hiệu hóa bản cũ cùng danh mục."""
        now = fields.Datetime.now()
        for rec in self:
            rec.write(
                {
                    "state": "indexed",
                    "indexed_at": now,
                    "error_message": False,
                }
            )
            rec.deactivate_previous(vector_store=vector_store)

    def action_mark_failed(self, message: str):
        """Đánh dấu lập chỉ mục thất bại, ghi thông điệp tiếng Việt và tăng số lần thử."""
        for rec in self:
            rec.write(
                {
                    "state": "failed",
                    "error_message": message,
                    "retry_count": rec.retry_count + 1,
                }
            )

    def action_keep_indexed(self, message: str):
        """Lập chỉ mục lại không thành nhưng đoạn cũ còn nguyên: trợ lý dùng tiếp, HR thấy cảnh báo."""
        for rec in self:
            rec.write(
                {
                    "state": "indexed",
                    "error_message": "Lần lập chỉ mục gần nhất không thành công, trợ lý vẫn dùng nội dung "
                                     f"đã nạp trước đó. Lý do: {message}",
                    "retry_count": rec.retry_count + 1,
                }
            )

    def action_index(self, indexer=None, vector_store=None):
        """Trích DOCX, tách đoạn, tạo embedding, nạp ChromaDB, rồi vô hiệu hóa bản cũ cùng danh mục.

        Nút trên form gọi không tham số. Test truyền ``indexer(rec, blocks)`` và ``vector_store`` riêng.
        Chạy trong savepoint: lỗi giữa chừng thì không còn đoạn nào của lần này trong PostgreSQL, kho
        vector được dọn theo, tài liệu thành ``failed`` kèm lý do (SDS 2.5). Riêng tài liệu đang dùng mà lỗi
        trước khi đụng tới kho (tệp hỏng, OpenAI quá tải) thì giữ nguyên đoạn cũ và trạng thái ``indexed``.
        """
        for rec in self:
            store = vector_store or (knowledge_index(rec.env) if indexer is None else None)
            touched = bool(rec.chunk_ids)
            in_use = touched and rec.is_retrievable()
            untouched = False
            rec.action_mark_processing()
            try:
                with rec.env.cr.savepoint():
                    blocks = rec.extract_docx_blocks()
                    touched = True
                    (indexer or type(rec)._index_blocks)(rec, blocks)
                    rec.action_mark_indexed(vector_store=store)
            except (DocumentValidationError, DocumentExtractionError, IndexingError, KnowledgeError) as exc:
                _logger.warning("Lỗi nạp tài liệu quy chế #%s: %s", rec.id, exc)
                message = str(exc)
                untouched = isinstance(exc, (DocumentValidationError, DocumentExtractionError)) or getattr(
                    exc, "store_untouched", False)
            except Exception:  # noqa: BLE001
                _logger.exception("Lỗi không xác định khi lập chỉ mục tài liệu #%s", rec.id)
                message = ("Không thể lập chỉ mục tài liệu do lỗi hệ thống. "
                           "Vui lòng thử lại hoặc liên hệ quản trị viên.")
            else:
                continue
            if in_use and untouched:
                rec.action_keep_indexed(message)
                continue
            if touched:
                rec.chunk_ids.unlink()
                _forget(store, rec.ids)
            rec.action_mark_failed(message)

    def _index_blocks(self, blocks):
        """Lưu đoạn vào PostgreSQL để HR xem lại, rồi nạp vector (HTA-15)."""
        self.ensure_one()
        service = indexing_service(self.env)
        chunks = service.split(blocks)
        self.chunk_ids.unlink()
        rows = self.env["hr.timeoff.assistant.chunk"].create([{
            "document_id": self.id,
            "chunk_index": chunk.index,
            "content": chunk.content,
            "section_title": chunk.section_title,
            "page_number": chunk.page,
            "token_count": chunk.token_count,
        } for chunk in chunks])
        source = PolicySource(self.id, self.name, self.category, fields.Date.to_string(self.effective_date))
        for row, vector_id in zip(rows, service.index(source, chunks), strict=True):
            row.vector_id = vector_id

    def unlink(self):
        """Xóa tài liệu thì gỡ luôn nội dung của nó khỏi ChromaDB, sau khi Odoo đã ghi việc xóa."""
        indexed = self.filtered("chunk_ids").ids
        store = knowledge_index(self.env)
        result = super().unlink()
        if indexed:
            self.env.cr.postcommit.add(lambda: _forget(store, indexed))
        return result


def _forget(store, document_ids):
    """Kho vector đang hỏng thì chỉ cảnh báo: đoạn sót lại không tới được câu trả lời, vì tìm kiếm chỉ
    chạy trong danh sách tài liệu lấy từ Odoo (``KnowledgeIndex.search``)."""
    for document_id in document_ids if store else ():
        try:
            store.delete_by_document(document_id)
        except KnowledgeError:
            _logger.warning("Chưa gỡ được tài liệu #%s khỏi kho vector", document_id)
