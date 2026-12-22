"""Ghi nhật ký khi quản trị đọc dữ liệu hội thoại của người khác.

Truy vết: HTA-52 → REQ-SEC-03 (F-02) → SDS 8.2.1, 4.7 → T-SEC-09.

Ba model ``conversation``, ``message``, ``draft`` kế thừa lớp này. Quản trị viên
(``base.group_system``) được record rule ``rule_*_system_read`` cho đọc dữ liệu của mọi người
để hỗ trợ; REQ-SEC-03 đòi mỗi lần đọc như vậy phải để lại một dòng nhật ký.

Ghi ở tầng model chứ không ở controller: controller ``chat/*`` đã lọc ``user_id = env.uid``,
nên quản trị không đọc được phiên người khác qua widget. Đường còn lại là ORM — backend và RPC.

Hai hàm trả nội dung được móc: ``read`` (backend đi qua ``web_search_read`` → ``web_read`` →
``read``) và ``search_read`` (Odoo 19 không cho nó đi qua ``read``). Giới hạn đã biết, như
``search_fetch`` / ``fetch`` gọi thẳng qua RPC, ghi ở SDS 8.2.1.
"""
from collections import defaultdict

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
