# Khung module (HTA-03). Theo docs/design/SDS_HR_TimeOff_Assistant.md mục 3.1, tạm thời rút gọn:
# - "data" chỉ liệt kê tệp đã có; thêm dần theo từng ticket (liệt kê tệp chưa có thì Odoo báo lỗi).
# - chưa có "demo". "assets" thêm ở HTA-11 (widget systray), đúng danh sách SDS 3.1.
# - "external_dependencies" khớp Dockerfile (HTA-02). Cài module trên ảnh odoo:19.0 gốc sẽ bị
#   Odoo từ chối và nêu tên thư viện thiếu: dùng ảnh dựng từ Dockerfile của dự án.
{
    "name": "HR & Time Off Assistant",
    "version": "19.0.1.0.0",
    "category": "Human Resources/Time Off",
    "summary": "Trợ lý hội thoại hỗ trợ tra cứu chính sách và lập đơn nghỉ phép",
    "author": "Nhóm Hi5 — Kiến Vua x ITC",
    "website": "https://github.com/phantahuuduc/hr-timeoff-assistant",
    "license": "LGPL-3",
    "depends": ["base", "hr", "hr_holidays", "mail", "web"],
    "external_dependencies": {
        # Odoo 19 tra theo tên gói PyPI, không phải tên import (python-docx, không phải docx).
        "python": ["chromadb-client", "python-docx", "openai", "anthropic"],
    },
    "data": [
        # Thứ tự quan trọng: quyền nạp trước view (SDS 3.1)
        "security/ir.model.access.csv",
        "security/security_rules.xml",
        "data/vietnam_holidays.xml",
        "views/hr_leave_views.xml",
        "views/res_config_settings_views.xml",
        "views/assistant_document_views.xml",
        "views/assistant_withdrawal_views.xml",
        "views/assistant_log_views.xml",
        "views/resource_calendar_leaves_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "hr_timeoff_assistant/static/src/scss/assistant.scss",
            "hr_timeoff_assistant/static/src/js/**/*.js",
            "hr_timeoff_assistant/static/src/xml/**/*.xml",
        ],
        "web.assets_tests": [
            "hr_timeoff_assistant/static/tests/tours/**/*.js",
        ],
    },
    "installable": True,
    "application": True,
    "auto_install": False,
}
