# POC-17: chay dung ham get_leave_balance trong SDS 1.1 (muc 5.4.1) bang quyen nhan vien
import json, datetime
from odoo import fields
def get_leave_balance(env, leave_type_name=None):
    employee = env.user.employee_id
    if not employee:
        return {"error": "NO_EMPLOYEE"}
    leave_types = env["hr.leave.type"].search([("requires_allocation", "=", True)])
    if leave_type_name:
        leave_types = leave_types.filtered(lambda lt: leave_type_name.lower() in lt.name.lower())
    data = leave_types.get_allocation_data(employee, fields.Date.today())
    rows = []
    for name, info, *_ in data.get(employee, []):
        if not info.get("max_leaves"):
            continue
        rows.append({"type": name, "allocated": info["max_leaves"], "taken": info["leaves_taken"],
                     "pending": info["leaves_requested"], "remaining": info["virtual_remaining_leaves"]})
    return {"balances": rows}
Users = env['res.users'].with_context(no_reset_password=True)
u = Users.create({'name': 'POC E', 'login': 'poc_e', 'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
e = env['hr.employee'].create({'name': 'POC E', 'user_id': u.id})
lt = env.ref('hr_holidays.leave_type_compensatory_days')
a = env['hr.leave.allocation'].create({'name': 'POC', 'employee_id': e.id, 'holiday_status_id': lt.id, 'number_of_days': 5, 'date_from': datetime.date(2026, 1, 1)})
a.action_approve()
env['hr.leave'].with_user(u).create({'holiday_status_id': lt.id, 'employee_id': e.id,
    'request_date_from': datetime.date(2027, 1, 11), 'request_date_to': datetime.date(2027, 1, 12)})
env.flush_all()
r1 = get_leave_balance(env(user=u))
r2 = get_leave_balance(env(user=u), "compensatory")
r3 = get_leave_balance(env(user=u), "khong ton tai")
ok = r1["balances"] and r1["balances"][0]["allocated"] == 5 and r1["balances"][0]["pending"] == 2 and r1["balances"][0]["remaining"] == 3
print("POC_RESULT_JSON=" + json.dumps([{"code": "POC-17", "result": "PASS" if ok and r2["balances"] and not r3["balances"] else "FAIL",
      "title": "Ham get_leave_balance cua SDS 1.1 chay bang quyen nhan vien", "detail": {"tat_ca": r1, "loc_ten": r2, "ten_sai": r3}}], ensure_ascii=False, default=str))
env.cr.rollback()
