"""Ghi nhật ký khi quản trị đọc dữ liệu hội thoại của người khác.

Truy vết: HTA-52 → REQ-SEC-03 (F-02) → SDS 8.2.1, 4.7 → T-SEC-09.

Ba model ``conversation``, ``message``, ``draft`` kế thừa lớp này. Quản trị viên
(``base.group_system``) được record rule ``rule_*_system_read`` cho đọc dữ liệu của mọi người
để hỗ trợ; REQ-SEC-03 đòi mỗi lần đọc như vậy phải để lại một dòng nhật ký.

Ghi ở tầng model chứ không ở controller: controller ``chat/*`` đã lọc ``user_id = env.uid``,
nên quản trị không đọc được phiên người khác qua widget. Đường còn lại là ORM — backend và RPC.

Các đường trả nội dung được móc (SDS 8.2.1):

- ``read`` — backend đi qua ``web_search_read`` → ``web_read`` → ``read``.
- ``search_read`` — Odoo 19 không cho nó đi qua ``read``.
- ``export_data`` — nút Xuất dữ liệu; ``/web/export/*`` gọi hàm này.
- ``copy_data`` — trả nguyên giá trị các trường, ``copy()`` cũng đi qua đây.
- ``name_search`` — trả tên hiển thị; tên phiên là 60 ký tự đầu của tin nhắn đầu tiên.
- Các hàm nhóm ``read_group``, ``formatted_read_group``, ``formatted_read_grouping_sets``,
  ``web_read_group`` — **chỉ khi** nhóm theo hoặc gộp một trường mang nội dung (xem
  ``_audit_content_fields``). Nhóm theo trạng thái hay người dùng chỉ ra số đếm, không ghi.

Giới hạn đã biết, như ``search_fetch`` / ``fetch`` gọi thẳng qua RPC, ghi ở SDS 8.2.1.
"""
from collections import defaultdict
from contextlib import contextmanager

from odoo import api, models


def _writable(method):
    """Gắn cờ để ``/web/dataset/call_kw`` mở con trỏ ghi được ngay từ đầu.

    Odoo 19 chạy hàm có ``@api.readonly`` trên con trỏ chỉ-đọc. Ghi nhật ký trong đó làm
    ``_serve_db`` (odoo/http.py) bắt ``ReadOnlySqlTransaction``, in traceback rồi chạy lại cả
    yêu cầu. ``_call_kw_readonly`` (addons/web/controllers/dataset.py) lấy cờ ``_readonly`` của
    lớp đầu tiên theo thứ tự kế thừa, nên gắn ``False`` ở đây là đủ cho riêng ba model này.
    """
    method._readonly = False
    return method


# web_read_group gọi lại formatted_read_group bên trong. Khóa này để lần gọi ngoài cùng ghi
# một lần cho cả yêu cầu, thay vì mỗi tầng lồng nhau ghi thêm một lượt.
_GROUP_GUARD = "hta_admin_group_read_depth"


class AssistantAdminReadAudit(models.AbstractModel):
    _name = "hr.timeoff.assistant.admin.read.audit"
    _description = "Ghi nhật ký khi quản trị đọc hội thoại của người khác"

    # --- mỗi model con cho biết bản ghi thuộc phiên nào, chủ là ai -------------

    def _audit_conversation(self):
        """Phiên hội thoại của bản ghi ``self`` (một bản ghi). Có thể rỗng."""
        raise NotImplementedError

    def _audit_owner(self):
        """Người dùng sở hữu bản ghi ``self`` (một bản ghi)."""
        raise NotImplementedError

    # Trường mang nội dung người dùng viết. Nhóm theo hoặc gộp (``array_agg``, ``max``…) trên
    # các trường này làm hàm nhóm trả nguyên văn, nên phải ghi nhật ký như khi đọc.
    _audit_content_fields = ()

    # --- móc vào hai đường đọc trả nội dung ------------------------------------

    @_writable
    def read(self, fields=None, load="_classic_read"):
        result = super().read(fields=fields, load=load)
        self._log_admin_read()
        return result

    @_writable
    @api.model
    def search_read(self, domain=None, fields=None, offset=0, limit=None, order=None, **read_kwargs):
        result = super().search_read(
            domain=domain, fields=fields, offset=offset, limit=limit, order=order, **read_kwargs)
        self.browse([row["id"] for row in result])._log_admin_read()
        return result

    # web_read và web_search_read rốt cuộc gọi read() nên đã được ghi nhật ký ở trên.
    # Ghi đè ở đây chỉ để gỡ cờ chỉ-đọc, cho giao diện backend khỏi in traceback.

    @_writable
    def web_read(self, specification):
        return super().web_read(specification)

    @_writable
    @api.model
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        return super().web_search_read(
            domain, specification, offset=offset, limit=limit, order=order, count_limit=count_limit)

    # --- các đường đọc khác trả nội dung (nhận xét của Đô sau PR #25) -----------

    def export_data(self, fields_to_export):
        result = super().export_data(fields_to_export)
        self._log_admin_read()
        return result

    def copy_data(self, default=None):
        result = super().copy_data(default=default)
        self._log_admin_read()
        return result

    @_writable
    @api.model
    def name_search(self, name="", domain=None, operator="ilike", limit=100):
        result = super().name_search(name=name, domain=domain, operator=operator, limit=limit)
        self.browse([record_id for record_id, _label in result])._log_admin_read()
        return result

    @_writable
    @api.model
    def web_name_search(self, name, specification, domain=None, operator="ilike", limit=100):
        # Đi qua name_search ở trên nên đã ghi nhật ký; ghi đè chỉ để gỡ cờ chỉ-đọc.
        return super().web_name_search(name, specification, domain=domain, operator=operator, limit=limit)

    # --- các hàm nhóm --------------------------------------------------------------

    @_writable
    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        with self._audit_group_guard() as outermost:
            result = super().read_group(
                domain, fields, groupby, offset=offset, limit=limit, orderby=orderby, lazy=lazy)
        if outermost:
            self._log_admin_group_read(domain, [*_as_list(fields), *_as_list(groupby)])
        return result

    @_writable
    @api.model
    def formatted_read_group(self, domain, groupby=(), aggregates=(), having=(), offset=0,
                             limit=None, order=None):
        with self._audit_group_guard() as outermost:
            result = super().formatted_read_group(
                domain, groupby=groupby, aggregates=aggregates, having=having,
                offset=offset, limit=limit, order=order)
        if outermost:
            self._log_admin_group_read(domain, [*_as_list(groupby), *_as_list(aggregates)])
        return result

    @_writable
    @api.model
    def formatted_read_grouping_sets(self, domain, grouping_sets, aggregates=(), *, order=None):
        with self._audit_group_guard() as outermost:
            result = super().formatted_read_grouping_sets(
                domain, grouping_sets, aggregates=aggregates, order=order)
        if outermost:
            specs = [spec for grouping in grouping_sets for spec in _as_list(grouping)]
            self._log_admin_group_read(domain, [*specs, *_as_list(aggregates)])
        return result

    @_writable
    @api.model
    def web_read_group(self, domain, groupby, aggregates=(), *args, **kwargs):
        with self._audit_group_guard() as outermost:
            result = super().web_read_group(domain, groupby, aggregates, *args, **kwargs)
        if outermost:
            self._log_admin_group_read(domain, [*_as_list(groupby), *_as_list(aggregates)])
        return result

    @contextmanager
    def _audit_group_guard(self):
        cache = self.env.cr.cache
        depth = cache.get(_GROUP_GUARD, 0)
        cache[_GROUP_GUARD] = depth + 1
        try:
            yield depth == 0
        finally:
            cache[_GROUP_GUARD] = depth

    def _audit_spec_reveals_content(self, spec):
        """``spec`` là một phần tử groupby hoặc aggregate của Odoo 19.

        Các dạng gặp: ``content``, ``content:array_agg``, ``create_date:month``,
        ``conversation_id.name``, và ``tong:sum(token_in)`` của ``read_group`` cũ.
        """
        spec = spec.strip()
        if spec.endswith(")") and "(" in spec:
            spec = spec[spec.index("(") + 1:-1]
        path = spec.split(":", 1)[0].strip()
        if path == "__count":
            return False
        fname, _dot, rest = path.partition(".")
        if fname in self._audit_content_fields:
            return True
        field = self._fields.get(fname)
        if field is None or field.type != "many2one":
            return False
        comodel = self.env[field.comodel_name]
        if not hasattr(comodel, "_audit_spec_reveals_content"):
            return False
        if rest:
            return comodel._audit_spec_reveals_content(rest)
        # Nhóm theo many2one thì nhãn nhóm là tên hiển thị của bản ghi đích. Tên phiên lấy
        # từ tin nhắn đầu tiên, nên nhóm tin nhắn theo phiên cũng lộ nội dung.
        return bool(comodel._rec_name) and comodel._rec_name in comodel._audit_content_fields

    def _log_admin_group_read(self, domain, specs):
        if self.env.su or not self.env.user.has_group("base.group_system"):
            return
        if not any(self._audit_spec_reveals_content(spec) for spec in specs):
            return
        # Hàm nhóm không trả danh sách bản ghi, nên tìm lại đúng tập bản ghi mà nó đã gộp.
        self.search(domain or [])._log_admin_read()

    # --- phần ghi ----------------------------------------------------------------

    def _log_admin_read(self):
        # Mã của chính module chạy bằng quyền hệ thống: không phải người đọc, không ghi.
        if not self or self.env.su:
            return
        reader = self.env.user
        # Người dùng thường chỉ đọc được của mình nhờ record rule, nên không có gì để ghi.
        if not reader.has_group("base.group_system"):
            return

        # Gom theo phiên: mỗi phiên của người khác bị đọc trong lần gọi này sinh một dòng.
        groups = defaultdict(list)
        for record in self.sudo():
            owner = record._audit_owner()
            if owner and owner.id != reader.id:
                groups[(record._audit_conversation().id or False, owner.id)].append(record.id)
        if not groups:
            return

        # sudo() để GHI nhật ký: theo SDS 8.1 không nhóm nào có quyền create trên log,
        # kể cả quản trị. Không phải sudo() để đọc dữ liệu cá nhân (AGENTS.md mục 7).
        self.env["hr.timeoff.assistant.log"].sudo().create([{
            "user_id": reader.id,
            "conversation_id": conversation_id,
            "kind": "admin_read",
            "operation": self._name,
            # Chỉ định danh, không nội dung tin nhắn (BR-11).
            "arguments": {"owner_id": owner_id, "record_ids": sorted(record_ids)},
        } for (conversation_id, owner_id), record_ids in groups.items()])


def _as_list(value):
    """``groupby`` của ``read_group`` cũ có thể là một chuỗi đơn."""
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)
