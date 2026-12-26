"""T-LEAVE-03, phần luật: khi nào vượt ngưỡng và câu cảnh báo (HTA-74, REQ-LEAVE-05, SDS 3.3.8)."""

import unittest
from datetime import date, timedelta

from ..domain.team_absence_warning import TeamLoad, crowded_days, warning_html, warning_text

DAY = date(2027, 1, 5)


def load(off, headcount, day=DAY):
    return TeamLoad(headcount=headcount, off_by_day={day: off})


class TestCrowdedDays(unittest.TestCase):
    def test_exactly_at_the_threshold_is_not_over(self):
        self.assertEqual(crowded_days(load(3, 10), 30), [])
        self.assertEqual(crowded_days(load(4, 10), 30), [(DAY, 4)])

    def test_just_over_the_threshold_counts(self):
        self.assertEqual(crowded_days(load(4, 13), 30), [(DAY, 4)])  # 30,8%
        self.assertEqual(crowded_days(load(4, 14), 30), [])  # 28,6%

    def test_one_person_is_never_a_crowd(self):
        for headcount in (1, 2, 3):
            self.assertEqual(crowded_days(load(1, headcount), 30), [])
        self.assertEqual(crowded_days(load(2, 3), 30), [(DAY, 2)])

    def test_a_hundred_percent_threshold_never_warns(self):
        self.assertEqual(crowded_days(load(5, 5), 100), [])

    def test_empty_load(self):
        self.assertEqual(crowded_days(TeamLoad(), 30), [])
        self.assertEqual(warning_text(TeamLoad(), 30), "")


class TestWarningText(unittest.TestCase):
    def test_only_crowded_days_in_order_with_numbers(self):
        text = warning_text(TeamLoad(11, {DAY + timedelta(days=1): 5, DAY: 4, DAY + timedelta(days=2): 1}), 30)
        self.assertIn("05/01/2027 có 4/11 người (36,4%); 06/01/2027 có 5/11 người (45,5%).", text)
        self.assertNotIn("07/01/2027", text)
        self.assertIn("Ngưỡng cảnh báo: 30% quân số.", text)

    def test_a_long_leave_does_not_flood_the_chatter(self):
        text = warning_text(TeamLoad(4, {DAY + timedelta(days=n): 2 for n in range(8)}), 30)
        self.assertEqual(text.count("2/4 người"), 5)
        self.assertIn("và 3 ngày khác", text)

    def test_html_is_escaped(self):
        self.assertIn("&lt;b&gt;", warning_html("<b>"))
