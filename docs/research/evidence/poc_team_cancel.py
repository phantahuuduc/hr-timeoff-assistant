# POC-10: nhan vien xem lich nghi dong nghiep cung phong qua hr.leave.report.calendar
# POC-11: nhan vien tu huy don cua minh qua _action_user_cancel / quyen unlink
import json, datetime
from odoo.exceptions import AccessError, UserError, ValidationError
results = []
def rec(code, title, ok, detail):
    results.append({"code": code, "title": title, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
Users = env['res.users'].with_context(no_reset_password=True)
g = env.ref('base.group_user')
dep = env['hr.department'].create({'name': 'POC Phong Ke Toan'})
u1 = Users.create({'name': 'POC A', 'login': 'poc_a', 'group_ids': [(6, 0, [g.id])]})
u2 = Users.create({'name': 'POC B', 'login': 'poc_b', 'group_ids': [(6, 0, [g.id])]})
e1 = env['hr.employee'].create({'name': 'POC A', 'user_id': u1.id, 'department_id': dep.id})
e2 = env['hr.employee'].create({'name': 'POC B', 'user_id': u2.id, 'department_id': dep.id})
lt = env.ref('hr_holidays.leave_type_unpaid')   # khong can cap phep
lv = env['hr.leave'].with_user(u1).create({'holiday_status_id': lt.id, 'employee_id': e1.id,
      'request_date_from': datetime.date(2027, 3, 8), 'request_date_to': datetime.date(2027, 3, 9)})
env.flush_all()
Cal = env['hr.leave.report.calendar'].with_user(u2)
rows = Cal.search([('start_datetime', '<=', '2027-03-09 23:59:59'), ('stop_datetime', '>=', '2027-03-08 00:00:00'),
                   ('department_id', '=', dep.id)])
rec('POC-10', 'Dong nghiep cung phong doc duoc lich nghi qua hr.leave.report.calendar', bool(rows),
    [(r.name, str(r.start_datetime), r.state) for r in rows])
try:
    rows.read(['description'])
    rec('POC-10b', 'Ly do nghi (description) bi an voi nhan vien thuong', False, 'doc duoc description - can xem lai')
except AccessError:
    rec('POC-10b', 'Ly do nghi (description) bi an voi nhan vien thuong', True, 'AccessError khi doc description')
env.invalidate_all()
direct = env['hr.leave'].with_user(u2).search([('id', '=', lv.id)])
rec('POC-10c', 'Nhung doc hr.leave truc tiep thi khong thay', not direct, f"{len(direct)} ban ghi")
lv_u = lv.with_user(u1)
rec('INFO', 'Trang thai don truoc khi huy', True, f"state={lv_u.state}, can_cancel={lv_u.can_cancel}")
try:
    lv_u._action_user_cancel('POC huy thu')
    env.invalidate_all()
    rec('POC-11', 'Nhan vien tu huy don dang cho duyet bang _action_user_cancel', lv.state == 'cancel', f"state={lv.state}")
except (ValidationError, UserError, AccessError) as e:
    rec('POC-11', 'Nhan vien tu huy don dang cho duyet bang _action_user_cancel', False, f"{type(e).__name__}: {e}")
print("POC_RESULT_JSON=" + json.dumps(results, ensure_ascii=False))
env.cr.rollback()
