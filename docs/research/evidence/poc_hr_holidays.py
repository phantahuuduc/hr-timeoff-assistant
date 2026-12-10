# POC-01..07: hanh vi cua hr_holidays tren Odoo 19 Community, chay bang `odoo-bin shell`.
# Moi buoc in ra PASS/FAIL va ly do; khong commit du lieu.
import json, datetime
from odoo.exceptions import AccessError, UserError, ValidationError

results = []
def rec(code, title, ok, detail):
    results.append({"code": code, "title": title, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})

Users = env['res.users'].with_context(no_reset_password=True)
grp_user = env.ref('base.group_user')
def mk_user(login, name):
    return Users.create({'name': name, 'login': login, 'group_ids': [(6, 0, [grp_user.id])]})

u_mgr = mk_user('poc_quanly', 'POC Quan Ly')
u_nv1 = mk_user('poc_nhanvien1', 'POC Nhan Vien 1')
u_nv2 = mk_user('poc_nhanvien2', 'POC Nhan Vien 2')
Emp = env['hr.employee']
e_mgr = Emp.create({'name': 'POC Quan Ly', 'user_id': u_mgr.id})
e_nv1 = Emp.create({'name': 'POC Nhan Vien 1', 'user_id': u_nv1.id, 'parent_id': e_mgr.id})
e_nv2 = Emp.create({'name': 'POC Nhan Vien 2', 'user_id': u_nv2.id})
rec('POC-00', 'leave_manager_id tu dong lay theo parent_id',
    e_nv1.leave_manager_id == u_mgr, f"leave_manager_id={e_nv1.leave_manager_id.login}")
rec('POC-00b', 'Quan ly duoc them vao group_hr_holidays_responsible',
    u_mgr.has_group('hr_holidays.group_hr_holidays_responsible'), f"has_group={u_mgr.has_group('hr_holidays.group_hr_holidays_responsible')}")

lt = env.ref('hr_holidays.leave_type_compensatory_days')  # Compensatory Days: requires allocation, manager validation
rec('INFO', 'Loai phep dung cho POC', True,
    f"{lt.name}: requires_allocation={lt.requires_allocation}, validation={lt.leave_validation_type}, unit={lt.request_unit}")
alloc = env['hr.leave.allocation'].create({
    'name': 'POC 5 ngay', 'employee_id': e_nv1.id, 'holiday_status_id': lt.id,
    'number_of_days': 5, 'date_from': datetime.date(2026, 1, 1)})
alloc.action_approve()
rec('INFO', 'Cap 5 ngay phep cho nhan vien 1', alloc.state == 'validate', f"allocation state={alloc.state}")

# POC-01 so du phep qua API chinh thuc
data = lt.with_user(u_nv1).get_allocation_data(e_nv1.with_user(u_nv1), datetime.date(2027, 1, 11))
info = data[e_nv1][0][1] if data.get(e_nv1) else {}
rec('POC-01', 'Nhan vien doc so du bang hr.leave.type.get_allocation_data()',
    info.get('max_leaves') == 5 and info.get('virtual_remaining_leaves') == 5,
    {k: info.get(k) for k in ('max_leaves', 'remaining_leaves', 'virtual_remaining_leaves', 'leaves_taken')})

# POC-02 tao don voi quyen nhan vien
Leave1 = env['hr.leave'].with_user(u_nv1)
leave = Leave1.create({'holiday_status_id': lt.id, 'employee_id': e_nv1.id,
                       'request_date_from': datetime.date(2027, 1, 11), 'request_date_to': datetime.date(2027, 1, 12),
                       'name': 'POC nghi 2 ngay'})
rec('POC-02', 'Nhan vien tao hr.leave bang quyen cua chinh minh, trang thai mac dinh',
    leave.state == 'confirm', f"id={leave.id} state={leave.state} number_of_days={leave.number_of_days}")

# POC-03 nhan vien khong tu duyet duoc
try:
    leave.with_user(u_nv1).action_approve()
    rec('POC-03', 'Nhan vien khong tu duyet don cua minh', False, 'action_approve chay duoc - SAI')
except (UserError, AccessError) as e:
    rec('POC-03', 'Nhan vien khong tu duyet don cua minh', True, f"{type(e).__name__}: {e}")
env.invalidate_all()

# POC-04 vuot so du
try:
    with env.cr.savepoint():
        Leave1.create({'holiday_status_id': lt.id, 'employee_id': e_nv1.id,
                       'request_date_from': datetime.date(2027, 2, 1), 'request_date_to': datetime.date(2027, 2, 12)})
    rec('POC-04', 'Odoo tu chan don vuot so du phep', False, 'tao duoc don 10 ngay khi con 3 ngay - SAI')
except ValidationError as e:
    rec('POC-04', 'Odoo tu chan don vuot so du phep', True, f"ValidationError: {e}")

# POC-05 trung ngay
try:
    with env.cr.savepoint():
        Leave1.create({'holiday_status_id': lt.id, 'employee_id': e_nv1.id,
                       'request_date_from': datetime.date(2027, 1, 12), 'request_date_to': datetime.date(2027, 1, 12)})
    rec('POC-05', 'Odoo tu chan don trung ngay', False, 'tao duoc don trung ngay - SAI')
except ValidationError as e:
    rec('POC-05', 'Odoo tu chan don trung ngay', True, f"ValidationError: {e}")

# POC-06 record rule: nhan vien 2 khong doc duoc don cua nhan vien 1
visible = env['hr.leave'].with_user(u_nv2).search([('id', '=', leave.id)])
rec('POC-06', 'Nhan vien khac khong thay don cua nhan vien 1 (record rule)', not visible, f"search tra ve {len(visible)} ban ghi")
try:
    leave.with_user(u_nv2).read(['name'])
    rec('POC-06b', 'Doc truc tiep theo id cung bi chan', False, 'read() thanh cong - SAI')
except AccessError as e:
    rec('POC-06b', 'Doc truc tiep theo id cung bi chan', True, 'AccessError')
env.invalidate_all()

# POC-07 quan ly thay va duyet don cua cap duoi
pending = env['hr.leave'].with_user(u_mgr).search([('state', '=', 'confirm'), ('employee_id.leave_manager_id', '=', u_mgr.id)])
leave_m = leave.with_user(u_mgr)
rec('POC-07', 'Quan ly thay don cho duyet cua cap duoi', leave in pending, f"so don cho duyet={len(pending)}, can_approve={leave_m.can_approve}, can_validate={leave_m.can_validate}")
leave_m.action_approve()
env.invalidate_all()
rec('POC-07b', 'Quan ly duyet duoc don (validation=manager)', leave.state == 'validate', f"state sau duyet={leave.state}")
data2 = lt.get_allocation_data(e_nv1, datetime.date(2027, 1, 13))[e_nv1][0][1]
rec('POC-07c', 'So du giam sau khi duyet', data2.get('virtual_remaining_leaves') == 3,
    {k: data2.get(k) for k in ('remaining_leaves', 'virtual_remaining_leaves', 'leaves_taken')})

# POC-08 ngay le chung (resource.calendar.leaves, resource_id rong)
ph = env['resource.calendar.leaves'].search([('resource_id', '=', False)], limit=3)
rec('POC-08', 'Ngay le chung luu o resource.calendar.leaves voi resource_id rong', True,
    f"so ban ghi demo={env['resource.calendar.leaves'].search_count([('resource_id','=',False)])}; vi du={[ (p.name, str(p.date_from)) for p in ph]}")

print("POC_RESULT_JSON=" + json.dumps(results, ensure_ascii=False))
env.cr.rollback()
