# Khung module (HTA-03). Theo docs/design/SDS_HR_TimeOff_Assistant.md mục 3.1, tạm thời rút gọn:
# - "data" chỉ liệt kê tệp đã có; thêm dần theo từng ticket (liệt kê tệp chưa có thì Odoo báo lỗi).
# - chưa có "demo". "assets" thêm ở HTA-11 (widget systray), đúng danh sách SDS 3.1.
# - chưa có "external_dependencies": chỉ thêm sau khi ảnh Docker (HTA-02) có đủ thư viện,
#   nếu không cài module trên ảnh odoo:19.0 gốc sẽ báo thiếu thư viện.
{
    "name": "HR & Time Off Assistant",
    "version": "19.0.1.0.0",
    "category": "Human Resources/Time Off",
    "summary": "Trợ lý hội thoại hỗ trợ tra cứu chính sách và lập đơn nghỉ phép",
    "author": "Nhóm Hi5 — Kiến Vua x ITC",
    "website": "https://github.com/phantahuuduc/hr-timeoff-assistant",
    "license": "LGPL-3",
    "depends": ["base", "hr", "hr_holidays", "mail", "web"],
    "data": [
        # Thứ tự quan trọng: quyền nạp trước view (SDS 3.1)
        "security/ir.model.access.csv",
        "security/security_rules.xml",
        "views/hr_leave_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "hr_timeoff_assistant/static/src/scss/assistant.scss",
            "hr_timeoff_assistant/static/src/js/**/*.js",
            "hr_timeoff_assistant/static/src/xml/**/*.xml",
        ],
    },
    "installable": True,
    "application": True,
    "auto_install": False,
}
