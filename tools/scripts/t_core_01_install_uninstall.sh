#!/usr/bin/env bash
# T-CORE-01 (REQ-CORE-01): cài trên DB trống và DB có dữ liệu, gỡ, rồi so số bản ghi hr.leave.
# Dùng: ODOO_BIN=./odoo-bin ADDONS=./addons,./custom ./t_core_01_install_uninstall.sh
set -euo pipefail
ODOO_BIN="${ODOO_BIN:-odoo-bin}"
MOD=hr_timeoff_assistant
count() { psql -At -d "$1" -c "SELECT count(*) FROM hr_leave"; }

run_case() {
  local db="$1" seed="$2"
  dropdb --if-exists "$db"; createdb "$db"
  "$ODOO_BIN" -d "$db" -i hr_holidays --stop-after-init ${ADDONS:+--addons-path="$ADDONS"}
  if [ "$seed" = "yes" ]; then
    # dữ liệu mẫu: tạo 1 đơn nghỉ qua shell Odoo
    "$ODOO_BIN" shell -d "$db" ${ADDONS:+--addons-path="$ADDONS"} <<'PY'
emp = env['hr.employee'].create({'name': 'Seed'})
lt = env['hr.leave.type'].create({'name': 'Seed type', 'requires_allocation': False, 'leave_validation_type': 'no_validation'})
env['hr.leave'].create({'employee_id': emp.id, 'holiday_status_id': lt.id,
                        'request_date_from': '2030-01-07', 'request_date_to': '2030-01-07'})
env.cr.commit()
PY
  fi
  "$ODOO_BIN" -d "$db" -i "$MOD" --stop-after-init ${ADDONS:+--addons-path="$ADDONS"}   # cài: không lỗi
  local before; before=$(count "$db")
  "$ODOO_BIN" shell -d "$db" ${ADDONS:+--addons-path="$ADDONS"} <<PY
env['ir.module.module'].search([('name', '=', '$MOD')]).button_immediate_uninstall()
env.cr.commit()
PY
  local after; after=$(count "$db")
  echo "[$db] hr.leave trước gỡ=$before, sau gỡ=$after"
  [ "$before" = "$after" ] || { echo "KHÔNG ĐẠT: số hr.leave thay đổi"; exit 1; }
}

run_case hta_t_core_01_empty no
run_case hta_t_core_01_data yes
echo "ĐẠT: T-CORE-01"
