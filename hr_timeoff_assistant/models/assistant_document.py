"""Model tài liệu chính sách nhân sự và vòng đời nạp DOCX (HTA-14).

Đáp ứng:
- REQ-DOC-01 & DEC-04: tải tệp DOCX ≤ 20 MB, lưu qua ``ir.attachment``.
- REQ-DOC-02: vòng đời trạng thái ``draft`` → ``processing`` → ``indexed`` / ``failed``.
- REQ-DOC-03 & BR-10: khi bản mới cùng danh mục được lập chỉ mục, bản cũ chuyển
  ``active = False`` và toàn bộ chunk/vector cũ bị gỡ bỏ.
- REQ-RAG-01, REQ-RAG-02 (HTA-15): nút **Áp dụng ngay** tách đoạn, tạo embedding và nạp ChromaDB.
- REQ-DOC-06: tải tệp lên hoặc đổi tệp thì trợ lý tự đọc, không chờ ai bấm nút; lỗi thì thử lại, tối đa ba lần.
- DEC-21: mỗi danh mục chỉ áp dụng một bản, là bản có ngày hiệu lực mới nhất trong các bản đã tới ngày.
"""

from __future__ import annotations

import base64
import logging
import os

from odoo import api, fields, models
from odoo.exceptions import LockError, UserError, ValidationError

from ..services.bootstrap import (
    DocumentExtractionError,
    DocumentValidationError,
    IndexingError,
    KnowledgeError,
    PolicyShelf,
    PolicySource,
    PolicyVersion,
    extract_docx_blocks,
    extract_docx_text,
    in_force,
    indexing_service,
    knowledge_index,
    superseded,
    upcoming,
    validate_policy_file,
)

_logger = logging.getLogger(__name__)

MAX_TRIES = 3  # REQ-DOC-06
BATCH = 5
DEFAULT_VERSION = "1.0"


def _day(value) -> str:
    return f"{value:%d/%m/%Y}" if value else ""


class AssistantDocument(models.Model):
    _name = "hr.timeoff.assistant.document"
    _description = "Tài liệu chính sách nhân sự"
    _order = "category, effective_date desc, id desc"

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
    version = fields.Char(string="Phiên bản", default=DEFAULT_VERSION)
    effective_date = fields.Date(string="Ngày hiệu lực", required=True, default=fields.Date.context_today,
                                 help="Từ ngày này trợ lý trả lời nhân viên theo bản này.")
    attachment_id = fields.Many2one(
        "ir.attachment",
        string="Tệp đính kèm",
        required=True,
        ondelete="restrict",
    )
    # Không dùng người sửa cuối: tác vụ nền đọc tệp xong thì người sửa cuối là OdooBot.
    uploaded_by = fields.Many2one(related="attachment_id.create_uid", string="Người tải lên")
    # Ô chọn tệp trên form. Tệp lưu ở ``attachment_id``; hai trường này không lưu gì.
    upload = fields.Binary(string="Tệp quy chế (DOCX)", compute="_compute_upload", readonly=False)
    upload_name = fields.Char(string="Tên tệp", compute="_compute_upload", readonly=False)
    file_type = fields.Selection(
        [("pdf", "PDF"), ("docx", "DOCX")],
        string="Định dạng",
        compute="_compute_file_type",
        store=True,
    )
    state = fields.Selection(
        [
            ("draft", "Chờ trợ lý đọc"),
            ("processing", "Trợ lý đang đọc"),
            ("indexed", "Trợ lý đã đọc"),
            ("failed", "Trợ lý chưa đọc được"),
        ],
        string="Trạng thái",
        default="draft",
        required=True,
        index=True,
    )
    active = fields.Boolean(string="Còn dùng", default=True, index=True)
    usage = fields.Selection(
        [
            ("in_force", "Đang áp dụng"),
            ("upcoming", "Chờ tới ngày hiệu lực"),
            ("waiting", "Chờ trợ lý đọc"),
            ("failed", "Trợ lý chưa đọc được"),
            ("retired", "Bản cũ, không dùng nữa"),
        ],
        string="Áp dụng",
        compute="_compute_usage",
    )
    usage_note = fields.Text(string="Tình trạng áp dụng", compute="_compute_usage")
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
    indexed_at = fields.Datetime(string="Trợ lý đọc lúc", readonly=True)
    error_message = fields.Text(string="Thông điệp lỗi", readonly=True)
    retry_count = fields.Integer(string="Số lần thử lại", default=0, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create([self._upload_to_attachment(vals) for vals in vals_list])
        records._bind_attachment()
        records._read_soon()
        return records

    def write(self, vals):
        vals = self._upload_to_attachment(vals)
        if "attachment_id" in vals:
            # Nội dung đã khác: không trả lời theo tệp cũ nữa trong lúc chờ đọc tệp mới (DEC-21).
            vals = {"state": "draft", "error_message": False, "retry_count": 0, **vals}
        old_categories = set(self.mapped("category")) if vals.keys() & {"category", "effective_date"} else set()
        res = super().write(vals)
        if "attachment_id" in vals:
            self._bind_attachment()
        if vals.get("active"):
            # Bản cũ bị thay đã được gỡ khỏi kho của trợ lý, dùng lại thì phải đọc lại.
            self.filtered(lambda d: d.state == "indexed" and not d.chunk_ids and d.indexed_at).write({"state": "draft"})
        if "attachment_id" in vals or vals.get("active"):
            self._read_soon()
        if old_categories:
            self._retire_superseded(old_categories | set(self.mapped("category")))
        return res

    def _upload_to_attachment(self, vals):
        """Tệp chọn trên form thành ``ir.attachment``. Bỏ trống tệp thì giữ tệp đang có."""
        if not vals.keys() & {"upload", "upload_name"}:
            return vals
        vals = dict(vals)
        content, name = vals.pop("upload", None), vals.pop("upload_name", None)
        if content:
            vals["attachment_id"] = self.env["ir.attachment"].create(
                {"name": name or self[:1].attachment_id.name or "quy_che.docx", "datas": content}).id
        return vals

    def _read_soon(self):
        """Nhờ tác vụ nền đọc ngay các tài liệu đang chờ. Nút **Áp dụng ngay** làm việc này không cần chờ."""
        if self.filtered(lambda document: document.state == "draft" and document.active):
            cron = self.env.ref("hr_timeoff_assistant.cron_read_documents", raise_if_not_found=False)
            if cron:
                cron._trigger()

    def _bind_attachment(self):
        """Gắn tệp đính kèm vào tài liệu để nhân viên đọc được khi bấm nguồn trích dẫn (REQ-RAG-03)."""
        for rec in self:
            attachment = rec.attachment_id
            if attachment and (attachment.res_model != self._name or attachment.res_id != rec.id):
                attachment.write({"res_model": self._name, "res_id": rec.id})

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

    @api.depends("attachment_id")
    @api.depends_context("bin_size")
    def _compute_upload(self):
        for rec in self:
            rec.upload = rec.attachment_id.datas
            rec.upload_name = rec.attachment_id.name

    @api.onchange("upload_name")
    def _onchange_upload_name(self):
        if self.upload_name and not self.name:
            self.name = " ".join(os.path.splitext(self.upload_name)[0].replace("_", " ").split())

    @api.onchange("category")
    def _onchange_category(self):
        """Gợi ý số phiên bản kế tiếp, để danh sách không có hai bản cùng ghi 1.0."""
        if self._origin or self.version not in (False, DEFAULT_VERSION):
            return
        used = [doc.version or "" for doc in self.with_context(active_test=False).search(
            [("category", "=", self.category)])]
        majors = [int(version.split(".")[0]) for version in used if version.split(".")[0].isdecimal()]
        if majors:
            self.version = f"{max(majors) + 1}.0"

    @api.depends("category", "effective_date", "state", "active", "error_message")
    def _compute_usage(self):
        today = fields.Date.context_today(self)
        read = self._read_documents()
        current, waiting = self._in_force(read, today), self._upcoming(read, today)
        for rec in self:
            mine = rec._origin
            holder = current.filtered(lambda d: d.category == rec.category)
            following = waiting.filtered(lambda d: d.category == rec.category and d != mine)[:1]
            rec.usage, rec.usage_note = rec._describe_usage(today, mine, holder, following)

    def _describe_usage(self, today, mine, holder, following):
        """Trạng thái và một câu giải thích cho nhân sự: bản này có đang được dùng không, từ khi nào, thay bản nào."""
        self.ensure_one()
        other = holder - mine
        used = f"\"{other.name}\""
        still = f" Hiện nhân viên vẫn được trả lời theo {used}." if other else ""
        starts = self.effective_date
        if not self.active:
            return "retired", (f"Trợ lý không dùng bản này.{still}" if other else
                               "Trợ lý không dùng bản này. Danh mục này hiện chưa có bản nào đang áp dụng.")
        if self.state == "indexed":
            if mine and mine in holder:
                note = "Trợ lý đang trả lời nhân viên theo bản này."
                if following:
                    note += f" Từ {_day(following.effective_date)} sẽ tự chuyển sang \"{following.name}\"."
                return "in_force", note
            if starts and starts > today:
                return "upcoming", (
                    f"Trợ lý đã đọc xong. Từ {_day(starts)} trợ lý tự chuyển sang bản này, anh/chị không cần làm gì "
                    f"thêm.{still}")
            return "retired", f"Đã có bản mới hơn thay thế.{still}"
        if self.state == "failed":
            return "failed", f"{self.error_message or 'Trợ lý chưa đọc được tệp này.'}{still}"
        # Chưa đọc, kể cả bản ghi đang nhập chưa lưu: nói trước chuyện gì sẽ xảy ra.
        if other and starts and starts < other.effective_date:
            return "waiting", (
                f"Ngày hiệu lực {_day(starts)} cũ hơn {used} ({_day(other.effective_date)}), nên trợ lý vẫn dùng "
                f"{used}. Đây là bản mới thì anh/chị sửa lại ngày hiệu lực.")
        when = f"từ {_day(starts)}" if starts and starts > today else "ngay khi đọc xong"
        note = f"Lưu xong, trợ lý tự đọc tệp trong khoảng một phút và áp dụng bản này {when}"
        note += f", thay cho {used}." if other else "."
        return "waiting", note + (
            " Tải lại trang để xem kết quả, hoặc bấm Áp dụng ngay để khỏi chờ." if mine else "")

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

    # --- bản nào đang áp dụng (DEC-21) -----------------------------------------

    @api.model
    def _read_documents(self, categories=None):
        """Tài liệu còn dùng và trợ lý đã đọc xong, kể cả bản chờ tới ngày hiệu lực."""
        domain = [("state", "=", "indexed"), ("active", "=", True)]
        if categories:
            domain.append(("category", "in", list(categories)))
        return self.search(domain)

    def _versions(self):
        return [PolicyVersion(doc.id, doc.category, doc.effective_date,
                              (fields.Datetime.to_string(doc.indexed_at) or "",)) for doc in self]

    def _in_force(self, documents, today):
        return self.browse([version.id for version in in_force(documents._versions(), today).values()])

    def _upcoming(self, documents, today):
        return self.browse([version.id for version in upcoming(documents._versions(), today)])

    def _retire_superseded(self, categories, vector_store=None):
        """Cất các bản đã bị thay và gỡ nội dung của chúng khỏi trợ lý (REQ-DOC-03, BR-10)."""
        documents = self._read_documents(categories)
        old = self.browse([v.id for v in superseded(documents._versions(), fields.Date.context_today(self))])
        for document in old:
            _forget(vector_store or knowledge_index(self.env), document.ids)
            document.chunk_ids.unlink()
            document.write({"active": False})
        return old

    def is_retrievable(self) -> bool:
        """Chỉ bản đang áp dụng mới được trợ lý dùng để trả lời (REQ-DOC-02, 03)."""
        self.ensure_one()
        return self in self.get_retrievable_documents()

    @api.model
    def get_retrievable_documents(self, category: str | None = None):
        """Trả về tập tài liệu được phép tham gia truy hồi RAG (T-DOC-03).

        Tính theo ngày hôm nay của người hỏi ở mỗi câu hỏi, nên bản mới thay bản cũ đúng ngày hiệu lực mà không
        phụ thuộc tác vụ nền nào.
        """
        documents = self._read_documents([category] if category else None)
        return self._in_force(documents, fields.Date.context_today(self))

    @api.model
    def policy_shelf(self) -> PolicyShelf:
        today = fields.Date.context_today(self)
        documents = self._read_documents()

        def sources(found):
            return tuple(PolicySource(doc.id, doc.name, doc.category, fields.Date.to_string(doc.effective_date),
                                      doc.version or "") for doc in found)

        return PolicyShelf(sources(self._in_force(documents, today)), sources(self._upcoming(documents, today)))

    def action_mark_processing(self):
        """Chuyển trạng thái sang đang xử lý trước khi tách đoạn và lập chỉ mục."""
        self.write({"state": "processing", "error_message": False})

    def action_mark_indexed(self, vector_store=None):
        """Đánh dấu trợ lý đã đọc xong, rồi cất những bản bị thay trong danh mục."""
        now = fields.Datetime.now()
        for rec in self:
            rec.write(
                {
                    "state": "indexed",
                    "indexed_at": now,
                    "error_message": False,
                    "retry_count": 0,
                }
            )
            rec._retire_superseded([rec.category], vector_store=vector_store)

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
                    "error_message": "Lần đọc lại gần nhất không thành công, trợ lý vẫn dùng nội dung "
                                     f"đã nạp trước đó. Lý do: {message}",
                    "retry_count": rec.retry_count + 1,
                }
            )

    def action_apply_now(self):
        """Nút **Áp dụng ngay**: đọc tệp liền rồi báo kết quả bằng một câu dễ hiểu."""
        try:
            self.lock_for_update()
        except LockError as exc:
            raise UserError("Trợ lý đang đọc tài liệu này. Anh/chị chờ khoảng một phút rồi tải lại trang.") from exc
        self.action_index()
        kinds = {"in_force": "success", "upcoming": "info", "failed": "danger"}
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": kinds.get(self.usage, "warning"),
                "message": self.usage_note,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    @api.model
    def _cron_read_documents(self):
        """Đọc các tài liệu đang chờ, rồi cất bản cũ khi bản thay nó vừa tới ngày hiệu lực (REQ-DOC-06)."""
        waiting = self.search([("state", "in", ("draft", "processing", "failed")), ("retry_count", "<", MAX_TRIES)],
                              order="write_date, id")
        for done, document in enumerate(waiting[:BATCH], start=1):
            if document.try_lock_for_update():  # nhân sự đang bấm Áp dụng ngay thì nhường
                document.action_index()
            self.env["ir.cron"]._commit_progress(1, remaining=len(waiting) - done)
        self._retire_superseded([category for category, _label in self._fields["category"].selection])

    def action_index(self, indexer=None, vector_store=None):
        """Trích DOCX, tách đoạn, tạo embedding, nạp ChromaDB, rồi cất bản bị thay cùng danh mục.

        Nút trên form và tác vụ nền gọi không tham số. Test truyền ``indexer(rec, blocks)`` và ``vector_store`` riêng.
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
                message = ("Trợ lý chưa đọc được tài liệu do lỗi hệ thống. "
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
