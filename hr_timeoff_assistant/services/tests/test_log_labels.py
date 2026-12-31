"""Kiểm thử câu chữ của màn hình nhật ký (REQ-OBS-01, SDS 6.5 → T-OBS-01). Python thuần."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from ..application.tools import registry
from ..domain.log_labels import ACTIVITIES, NOT_DONE, OTHER, OUTCOMES, REASONS, activity, details, outcome, reason

SERVICES = Path(__file__).parents[1]
CODE = re.compile(r'"([A-Z]+(?:_[A-Z]+)+)"')
# Chữ in hoa trong mã nguồn mà không phải mã kết quả ghi vào nhật ký.
NOT_LOGGED = {
    # tên biến môi trường, tên hằng xuất ra, dấu hiệu trong lời nhắc
    "AI_PROVIDER", "ANTHROPIC_API_KEY", "CHROMA_HOST", "CHROMA_PORT", "CHUA_CO_CAN_CU", "DEEPSEEK_API_KEY",
    "DEEPSEEK_MODEL", "EMBED_PROVIDER", "EMBED_URL", "GIA_TRI_BI_MAT", "HEDGE_AFTER", "OPENAI_API_KEY",
    "OPENAI_MODEL_CLASSIFY", "OPENAI_MODEL_EMBED", "OPENAI_MODEL_GENERATE", "RETRY_PAUSE", "SUMMARY_MARKER",
    "WORK_EMAIL",
    # trả về trình duyệt, dừng trước khi có dòng nhật ký nào
    "ASSISTANT_DISABLED", "EMPTY_MESSAGE", "MESSAGE_TOO_LONG",
    # cảnh báo trong kết quả của check_leave_conflict, công cụ vẫn chạy xong
    "LATE_NOTICE", "PUBLIC_HOLIDAY", "TEAM_CONFLICT", "TEAM_OVERLAP", "DATE_ORDER",
}


class TestLogLabels(unittest.TestCase):
    def test_every_tool_has_a_name(self):
        self.assertLessEqual(set(registry._tools), set(ACTIVITIES))

    def test_every_recorded_operation_has_a_name(self):
        found = set()
        for path in SERVICES.rglob("*.py"):
            if "tests" not in path.parts:
                text = path.read_text(encoding="utf-8")
                found |= set(re.findall(r'\.record\(\s*"[a-z_]+",\s*(?:branch or )?"([a-z_]+)"', text))
                found |= set(re.findall(r'operation = "([a-z_]+)"', text))
        self.assertGreaterEqual(found, {"identity_check", "submit_leave_request", "chat_send"})
        self.assertLessEqual(found, set(ACTIVITIES))

    def test_every_code_has_a_sentence(self):
        found = set()
        for path in SERVICES.rglob("*.py"):
            if "tests" not in path.parts and path.name != "log_labels.py":
                found |= set(CODE.findall(path.read_text(encoding="utf-8")))
        self.assertEqual(found - NOT_LOGGED - set(REASONS), set())

    def test_no_technical_words_on_the_screen(self):
        shown = [*ACTIVITIES.values(), *OUTCOMES.values(), *(text for _outcome, text in REASONS.values())]
        for text in shown:
            with self.subTest(text):
                self.assertIsNone(re.search(r"_|[A-Z]{3,}|token|tool|error|embedding|công cụ|tham số|mô hình", text))
                self.assertTrue(text[0].isupper())
        self.assertEqual(len(set(ACTIVITIES.values())), len(ACTIVITIES))  # hai việc khác nhau thì tên khác nhau
        self.assertLessEqual({group for group, _text in REASONS.values()}, set(OUTCOMES))

    def test_unknown_values_are_still_readable(self):
        self.assertEqual((activity("cong_cu_moi"), activity(None)), (OTHER, OTHER))
        self.assertEqual((outcome(True, None), reason(True, None)), ("done", ""))
        self.assertEqual(outcome(False, "MA_CHUA_CO"), "trouble")
        self.assertIn("quản trị", reason(False, None))
        self.assertEqual(outcome(False, "OVER_BALANCE"), NOT_DONE)

    def test_details(self):
        for arguments, expected in (
            ({"date_from": "2027-01-04", "date_to": "2027-01-04"}, "Ngày 04/01/2027"),
            ({"date_from": "2027-01-04", "date_to": "2027-01-07", "leave_type_name": "***"},
             "Từ 04/01/2027 đến 07/01/2027"),
            ({"state": "refused", "date_from": "2027-01-04"}, "Đơn bị từ chối, ngày 04/01/2027"),
            ({"leave_id": 12}, "Đơn số 12"), ({"date_from": "***", "reason": "***"}, ""), ({}, ""), (None, ""),
            ("hỏng", ""), ({"date_from": 5, "leave_id": "***"}, ""),
        ):
            with self.subTest(arguments):
                self.assertEqual(details(arguments), expected)


if __name__ == "__main__":
    unittest.main()
