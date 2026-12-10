# POC-11b: rut don dang cho duyet = xoa (unlink) bang quyen nhan vien
# POC-11c: huy don da duyet, ngay trong tuong lai = _action_user_cancel
import json, datetime
from odoo.exceptions import AccessError, UserError, ValidationError
results = []
def rec(code, title, ok, detail):
    results.append({"code": code, "title": title, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
Users = env['res.users'].with_context(no_reset_password=True)
g = env.ref('base.group_user')
u1 = Users.create({'name': 'POC C', 'login': 'poc_c', 'group_ids': [(6, 0, [g.id])]})
um = Users.create({'name': 'POC QL C', 'login': 'poc_ql_c', 'group_ids': [(6, 0, [g.id])]})
em = env['hr.employee'].create({'name': 'POC QL C', 'user_id': um.id})
e1 = env['hr.employee'].create({'name': 'POC C', 'user_id': u1.id, 'parent_id': em.id})
lt = env['hr.leave.type'].create({'name': 'POC Nghi viec rieng', 'requires_allocation': False,
      'leave_validation_type': 'manager', 'request_unit': 'day'})
lv = env['hr.leave'].with_user(u1).create({'holiday_status_id': lt.id, 'employee_id': e1.id,
      'request_date_from': datetime.date(2027, 3, 15), 'request_date_to': datetime.date(2027, 3, 15)})
lid = lv.id
try:
    lv.with_user(u1).unlink()
    env.invalidate_all()
    rec('POC-11b', 'Nhan vien rut don dang cho duyet bang cach xoa (unlink)', not env['hr.leave'].browse(lid).exists(), 'da xoa')
except (AccessError, UserError, ValidationError) as e:
    rec('POC-11b', 'Nhan vien rut don dang cho duyet bang cach xoa (unlink)', False, f"{type(e).__name__}: {e}")
lv2 = env['hr.leave'].with_user(u1).create({'holiday_status_id': lt.id, 'employee_id': e1.id,
      'request_date_from': datetime.date(2027, 3, 22), 'request_date_to': datetime.date(2027, 3, 22)})
lv2.with_user(um).action_approve()
env.invalidate_all()
rec('INFO', 'Don thu hai da duoc quan ly duyet', lv2.state == 'validate', f"state={lv2.state}")
try:
    lv2.with_user(u1)._action_user_cancel('POC huy don da duyet')
    env.invalidate_all()
    rec('POC-11c', 'Nhan vien huy don DA DUYET, ngay o tuong lai', lv2.state == 'cancel', f"state={lv2.state}")
except (AccessError, UserError, ValidationError) as e:
    rec('POC-11c', 'Nhan vien huy don DA DUYET, ngay o tuong lai', False, f"{type(e).__name__}: {e}")
print("POC_RESULT_JSON=" + json.dumps(results, ensure_ascii=False))
env.cr.rollback()
