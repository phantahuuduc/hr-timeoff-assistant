"""Rule nghiệp vụ ngày lễ Việt Nam và phép năm — Python thuần, không phụ thuộc Odoo.

Tầng Odoo (models/, tools/) gọi vào đây; bản thân gói này không import odoo để
kiểm thử được không cần Odoo và không cần internet.
"""

from .chatbot_contract import (  # noqa: F401
    LEAVE_RULES_SYSTEM_PROMPT,
    TOOL_DEFINITIONS,
    build_system_prompt_rules,
    run_tool,
    tools_for_anthropic,
    tools_for_openai,
)
from .leave_policy import (  # noqa: F401
    AccrualPolicy,
    EmployeeLeaveContext,
    accrued_days,
    classify_days,
    evaluate_leave_request,
)
from .vn_holidays import (  # noqa: F401
    HolidayPolicy,
    YearOverride,
    holiday_calendar,
    statutory_holidays,
)
