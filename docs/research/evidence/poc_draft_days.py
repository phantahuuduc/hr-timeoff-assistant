# POC-16: tinh so ngay nghi cho ban nhap ma KHONG tao hr.leave (ban ghi ao bang new())
import json, datetime
results = []
def rec(code, title, ok, detail):
    results.append({"code": code, "title": title, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
Users = env['res.users'].with_context(no_reset_password=True)
u = Users.create({'name': 'POC D', 'login': 'poc_d', 'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
e = env['hr.employee'].create({'name': 'POC D', 'user_id': u.id})
lt = env.ref('hr_holidays.leave_type_unpaid')
before = env['hr.leave'].search_count([])
cases = [((2027,1,8),(2027,1,11),'thu Sau -> thu Hai, vat qua cuoi tuan'), ((2027,1,11),(2027,1,15),'thu Hai -> thu Sau')]
for i,(a,b,label) in enumerate(cases):
    v = env['hr.leave'].with_user(u).new({'holiday_status_id': lt.id, 'employee_id': e.id,
         'request_date_from': datetime.date(*a), 'request_date_to': datetime.date(*b)})
    rec(f'POC-16{"ab"[i]}', f'Ban ghi ao tinh so ngay: {label}', True, f"number_of_days={v.number_of_days}, duration_display={v.duration_display}")
after = env['hr.leave'].search_count([])
rec('POC-16c', 'Khong co hr.leave nao duoc tao', before == after, f"truoc={before} sau={after}")
print("POC_RESULT_JSON=" + json.dumps(results, ensure_ascii=False))
env.cr.rollback()
