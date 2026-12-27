"""Công tắc và hạn mức lượt hỏi, không cần Odoo (HTA-07, REQ-CORE-05, T-CORE-03, T-CORE-04)."""

import unittest
from datetime import datetime, timedelta, timezone

from ..application.chat_service import ChatError, ChatService
from ..application.rate_limiter import ChatLimits, limited_reply, retry_time
from ..ports.call_log import CallLog
from ..ports.usage import UsageMeter
from .fakes import MemoryConversations

NOW = datetime(2026, 12, 24, 14, 0, tzinfo=timezone(timedelta(hours=7)))


class FakeMeter(UsageMeter):
    def __init__(self, *minutes_ago):
        self.times = sorted(((NOW - timedelta(minutes=m)).astimezone(timezone.utc) for m in minutes_ago), reverse=True)

    def now(self):
        return NOW

    def question_times(self, since, limit):
        return [t for t in self.times if t > since][:limit]


class TestRateLimiter(unittest.TestCase):
    def test_sixty_first_question_is_blocked(self):
        minutes = [m / 2 for m in range(60)]
        self.assertIsNone(retry_time(FakeMeter(*minutes[:59]), NOW, 60))
        self.assertIsNotNone(retry_time(FakeMeter(*minutes), NOW, 60))

    def test_retry_when_the_oldest_counted_question_leaves_the_window(self):
        self.assertEqual(retry_time(FakeMeter(10, 42), NOW, 2), NOW + timedelta(minutes=18))
        # Quản trị vừa hạ hạn mức: phải chờ tới khi còn dưới hạn mức mới, không phải câu cũ nhất.
        self.assertEqual(retry_time(FakeMeter(10, 42, 50), NOW, 1), NOW + timedelta(minutes=50))

    def test_reply_is_local_time_rounded_up(self):
        reply, seconds = limited_reply(NOW, NOW + timedelta(minutes=17, seconds=5))
        self.assertIn("14:18", reply)
        self.assertIn("18 phút", reply)
        self.assertEqual(seconds, 1025)


class TestChatServiceLimits(unittest.TestCase):
    def blocked(self, meter, limits):
        self.rows = rows = []

        class ListLog(CallLog):
            def record(self, kind, operation, **kwargs):
                rows.append((kind, operation, kwargs.get("error_code")))

        def no_model(conversation_id):
            raise AssertionError("không được gọi mô hình")

        self.store = MemoryConversations()
        chat = ChatService(self.store, no_model, lambda cid: ListLog(), meter, limits)
        with self.assertRaises(ChatError) as ctx:
            chat.send("Còn phép?")
        self.assertEqual(self.store.data, {})
        return ctx.exception

    def test_disabled(self):
        self.assertEqual(self.blocked(FakeMeter(), ChatLimits(enabled=False)).code, "ASSISTANT_DISABLED")
        self.assertEqual(self.rows, [])

    def test_over_limit_is_logged_and_saves_nothing(self):
        error = self.blocked(FakeMeter(42), ChatLimits(per_hour=1))
        self.assertEqual((error.code, error.retry_after), ("RATE_LIMITED", 18 * 60))
        self.assertIn("14:18", error.message)
        self.assertEqual(self.rows, [("rate_limited", "chat_send", "RATE_LIMITED")])
