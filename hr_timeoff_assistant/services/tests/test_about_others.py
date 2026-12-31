"""HTA-72: công cụ nào được trả lời câu hỏi có tên người khác. Python thuần."""

import unittest

from ..application.tools import registry


class TestAboutOthers(unittest.TestCase):
    def test_only_tools_about_the_team_or_company(self):
        """Công cụ mới mặc định chỉ nói về người đang hỏi. Thêm tên vào đây là một quyết định về quyền xem dữ liệu, cần
        người phụ trách bảo mật đồng ý."""
        self.assertEqual({name for name, spec in registry._tools.items() if spec.about_others},
                         {"get_pending_approvals", "get_public_holidays", "get_team_absences",
                          "get_team_leave_requests"})


if __name__ == "__main__":
    unittest.main()
