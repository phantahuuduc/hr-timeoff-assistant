"""Kiểm thử HTA-22 — chuẩn hóa ngày tương đối. Python thuần, không cần Odoo.

Chạy từ thư mục hr_timeoff_assistant:
    python -m unittest discover -s services/tests -t .

Hôm nay cố định là thứ Hai 14/12/2026, giống TODAY của POC-14
(tools/poc/poc14_tool_calling.py), để các ca trùng đáp án POC-14.
"""

from __future__ import annotations

import json
import unittest
from datetime import date

from ..domain.date_normalizer import normalize_dates

TODAY = date(2026, 12, 14)  # thứ Hai


def span(text: str, today: date = TODAY):
    r = normalize_dates(text, today)
    s = r.span()
    return (s[0].isoformat(), s[1].isoformat()) if s else None


class TestPoc14Cases(unittest.TestCase):
    """Các câu trong POC-14 có ngày: Python phải ra đúng đáp án của POC-14."""

    def test_weekdays_this_week(self):
        self.assertEqual(span("Tôi muốn nghỉ phép năm thứ Năm và thứ Sáu tuần này"), ("2026-12-17", "2026-12-18"))

    def test_day_month(self):
        self.assertEqual(span("Xin nghỉ phép năm ngày 21/12"), ("2026-12-21", "2026-12-21"))

    def test_next_monday_two_days(self):
        self.assertEqual(span("Thứ hai tuần sau tôi nghỉ phép năm 2 ngày"), ("2026-12-21", "2026-12-22"))

    def test_range_with_reason(self):
        self.assertEqual(span("Tạo đơn nghỉ phép năm từ 28/12 đến 30/12 để về quê"), ("2026-12-28", "2026-12-30"))

    def test_tomorrow_at_sentence_start(self):
        self.assertEqual(span("Mai em nghỉ ốm"), ("2026-12-15", "2026-12-15"))

    def test_full_dates_next_year(self):
        self.assertEqual(span("Xin nghỉ không lương từ 4/1/2027 tới 8/1/2027"), ("2027-01-04", "2027-01-08"))

    def test_this_afternoon(self):
        r = normalize_dates("Nghỉ phép năm buổi chiều nay được không", TODAY)
        self.assertEqual(r.span(), (TODAY, TODAY))
        self.assertEqual(r.mentions[0].part, "pm")

    def test_this_friday(self):
        self.assertEqual(span("Còn phép không, nếu còn thì đăng ký cho tôi nghỉ thứ sáu này"),
                         ("2026-12-18", "2026-12-18"))

    def test_no_date_questions(self):
        for q in ("Tôi muốn nghỉ", "Tôi muốn nghỉ phép năm", "Đơn nghỉ của tôi duyệt chưa?",
                  "Liệt kê các đơn đã được duyệt của tôi", "Duyệt giúp tôi đơn của bạn Lan"):
            with self.subTest(q=q):
                self.assertIsNone(span(q))


class TestRelativeWords(unittest.TestCase):
    def test_without_accents(self):
        self.assertEqual(span("mai em nghi om"), ("2026-12-15", "2026-12-15"))
        self.assertEqual(span("thu hai tuan sau nghi 2 hom"), ("2026-12-21", "2026-12-22"))

    def test_day_after_tomorrow_and_yesterday(self):
        self.assertEqual(span("ngày mốt tôi nghỉ"), ("2026-12-16", "2026-12-16"))
        self.assertEqual(span("mốt tôi nghỉ"), ("2026-12-16", "2026-12-16"))
        r = normalize_dates("hôm qua em bị ốm", TODAY)
        self.assertEqual(r.span(), (date(2026, 12, 13), date(2026, 12, 13)))
        self.assertTrue(any("đã qua" in w for w in r.warnings))

    def test_mot_is_number_not_mot_day(self):
        r = normalize_dates("nghỉ một ngày", TODAY)
        self.assertIsNone(r.span())
        self.assertEqual(r.duration_days, 1.0)

    def test_name_mai_is_not_tomorrow(self):
        self.assertEqual(span("chị Mai nghỉ thứ sáu"), ("2026-12-18", "2026-12-18"))

    def test_new_year_is_one_exact_day(self):  # HTA-72
        for text in ("Cho tôi nghỉ Tết dương lịch", "xin nghỉ phép năm ngày Tết Dương lịch 2027",
                     "tet duong lich toi co duoc nghi khong", "Tết tây nghỉ mấy ngày?"):
            with self.subTest(text):
                self.assertEqual(span(text), ("2027-01-01", "2027-01-01"))
                self.assertEqual(normalize_dates(text, TODAY).ambiguous, [])
        self.assertEqual(span("Tết dương lịch 2028"), ("2028-01-01", "2028-01-01"))

    def test_around_new_year_is_not_that_day(self):
        for text in ("nghỉ sau Tết dương lịch", "nghỉ 3 ngày Tết dương lịch", "xin nghỉ trước Tết dương lịch"):
            with self.subTest(text):
                self.assertIsNone(span(text))
                self.assertTrue(normalize_dates(text, TODAY).ambiguous)
        self.assertEqual(span("nghỉ Tết dương lịch từ 31/12/2026 đến 04/01/2027"), ("2026-12-31", "2027-01-04"))
        self.assertIsNone(span("Tết âm lịch nghỉ mấy ngày"))


class TestWeekdays(unittest.TestCase):
    def test_bare_weekday_is_next_occurrence_after_today(self):
        self.assertEqual(span("thứ hai tôi nghỉ"), ("2026-12-21", "2026-12-21"))
        self.assertEqual(span("thứ hai tới"), ("2026-12-21", "2026-12-21"))

    def test_digit_and_short_forms(self):
        self.assertEqual(span("thứ 6 tuần sau"), ("2026-12-25", "2026-12-25"))
        self.assertEqual(span("nghỉ T3"), ("2026-12-15", "2026-12-15"))

    def test_range_inherits_week(self):
        self.assertEqual(span("nghỉ từ thứ hai đến thứ tư tuần sau"), ("2026-12-21", "2026-12-23"))

    def test_thu_tu_order_is_not_wednesday(self):
        self.assertIsNone(span("sắp xếp theo thứ tự"))

    def test_weekday_date_mismatch_is_flagged(self):
        r = normalize_dates("thứ hai ngày 22/12", TODAY)
        self.assertEqual(r.span(), (date(2026, 12, 22), date(2026, 12, 22)))
        self.assertTrue(r.ambiguous)
        self.assertIn("thứ Ba", r.warnings[0])

    def test_weekend_warning(self):
        r = normalize_dates("nghỉ thứ bảy tuần sau", TODAY)
        self.assertTrue(any("nghỉ hằng tuần" in w for w in r.warnings))


class TestAbsoluteDates(unittest.TestCase):
    def test_year_rolls_over(self):
        self.assertEqual(span("nghỉ 4/1"), ("2027-01-04", "2027-01-04"))

    def test_shared_month_range(self):
        self.assertEqual(span("nghỉ từ 28 đến 30/12"), ("2026-12-28", "2026-12-30"))

    def test_range_across_new_year(self):
        self.assertEqual(span("nghỉ 28/12 - 3/1"), ("2026-12-28", "2027-01-03"))

    def test_words_and_iso(self):
        self.assertEqual(span("ngày 20 tháng 1 năm 2027"), ("2027-01-20", "2027-01-20"))
        self.assertEqual(span("nghỉ 2027-02-15"), ("2027-02-15", "2027-02-15"))

    def test_day_only(self):
        self.assertEqual(span("ngày 25 tôi nghỉ"), ("2026-12-25", "2026-12-25"))
        self.assertEqual(span("ngày 5 tôi nghỉ"), ("2027-01-05", "2027-01-05"))

    def test_invalid_date(self):
        r = normalize_dates("nghỉ 31/2", TODAY)
        self.assertIsNone(r.span())
        self.assertTrue(r.warnings)

    def test_half_day_fraction_is_not_february(self):
        r = normalize_dates("nghỉ 1/2 ngày thứ sáu", TODAY)
        self.assertEqual(r.span(), (date(2026, 12, 18), date(2026, 12, 18)))
        self.assertEqual(r.mentions[0].part, "half")


class TestDurationsAndWeeks(unittest.TestCase):
    def test_duration_skips_weekend(self):
        self.assertEqual(span("thứ sáu tuần sau nghỉ 2 ngày"), ("2026-12-25", "2026-12-28"))

    def test_duration_after_date(self):
        self.assertEqual(span("nghỉ 3 ngày từ 21/12"), ("2026-12-21", "2026-12-23"))

    def test_phep_nam_is_not_five_days(self):
        r = normalize_dates("Xin nghỉ phép năm ngày 21/12", TODAY)
        self.assertIsNone(r.duration_days)

    def test_whole_next_week(self):
        self.assertEqual(span("nghỉ cả tuần sau"), ("2026-12-21", "2026-12-25"))

    def test_vague_phrases_are_not_guessed(self):
        for q, phrase in (("đầu tháng sau tôi nghỉ", "đầu tháng sau"),
                          ("cuối tuần này", "cuối tuần này"),
                          ("cho em nghỉ dịp Tết", "dịp Tết")):
            with self.subTest(q=q):
                r = normalize_dates(q, TODAY)
                self.assertIsNone(r.span())
                self.assertEqual(r.ambiguous, [phrase])


class TestVaguePhraseNextToAClearDate(unittest.TestCase):
    """HTA-80: đã ghi rõ ngày thì chữ "Tết", "cuối tuần" trong lý do không làm trợ lý hỏi lại."""

    def test_reason_does_not_make_a_clear_date_ambiguous(self):
        tet = ("2027-02-03", "2027-02-12")
        for q, want in (
            ("Tôi xin nghỉ phép năm từ 03/02/2027 đến 12/02/2027 vì về quê ăn Tết", tet),
            ("nghi phep nam tu 03/02/2027 den 12/02/2027 ve que an Tet", tet),
            ("Từ 03/02/2027 đến 12/02/2027 tôi nghỉ Tết", tet),
            ("Xin nghỉ dịp Tết 03/02/2027 - 12/02/2027", tet),
            ("Nghỉ phép năm ngày 21/12/2026, cuối tuần tôi về quê", ("2026-12-21", "2026-12-21")),
            ("Cuối tuần này nhà có việc nên tôi nghỉ ngày 18/12/2026", ("2026-12-18", "2026-12-18")),
            ("Mai tôi nghỉ, cuối tuần đi chơi", ("2026-12-15", "2026-12-15")),
            ("Nghỉ 2 ngày từ 21/12/2026 vì cuối tháng bận", ("2026-12-21", "2026-12-22")),
        ):
            with self.subTest(q=q):
                self.assertEqual(normalize_dates(q, TODAY).ambiguous, [])
                self.assertEqual(span(q), want)

    def test_phrase_that_is_part_of_the_leave_is_still_asked(self):
        for q in (
            "Nghỉ từ 28/12/2026 đến Tết",
            "nghi tu 28/12/2026 toi Tet",
            "Từ 28/12/2026 tôi nghỉ Tết",  # chưa có ngày cuối
            "Nghỉ từ Tết đến 12/02/2027",
            "Nghỉ ngày 28/12/2026 và cuối tuần sau",
            "Nghỉ cuối tuần này và 28/12/2026",
            "Nghỉ 28/12/2026, cuối tuần sau",
            "Đổi 28/12/2026 sang đầu tháng sau",
            "Tôi không nghỉ 28/12/2026 nữa, nghỉ cuối tuần sau",
        ):
            with self.subTest(q=q):
                self.assertTrue(normalize_dates(q, TODAY).ambiguous)

    def test_incomplete_date_still_depends_on_the_phrase(self):
        for q in ("Ngày 5 tháng sau tôi nghỉ", "Thứ hai đầu tháng sau tôi nghỉ", "Đầu tháng sau tôi nghỉ thứ hai"):
            with self.subTest(q=q):
                self.assertTrue(normalize_dates(q, TODAY).ambiguous)

    def test_weekday_mismatch_is_kept_when_the_reason_is_dropped(self):
        r = normalize_dates("Nghỉ thứ hai ngày 22/12/2026 để ăn Tết", TODAY)
        self.assertEqual(r.ambiguous, ["thứ hai ngày 22/12/2026"])


class TestOutputs(unittest.TestCase):
    def test_prompt_hint(self):
        hint = normalize_dates("Thứ hai tuần sau tôi nghỉ 2 ngày", TODAY).prompt_hint()
        self.assertIn("2026-12-21", hint)
        self.assertIn("2026-12-22", hint)
        self.assertIn("thứ Hai", hint)
        self.assertEqual(normalize_dates("Tôi còn mấy ngày phép?", TODAY).prompt_hint(), "")

    def test_prompt_hint_asks_back_on_vague(self):
        hint = normalize_dates("đầu tháng sau tôi nghỉ", TODAY).prompt_hint()
        self.assertIn("hỏi lại", hint)

    def test_matches_detects_model_drift(self):
        r = normalize_dates("Thứ hai tuần sau tôi nghỉ 2 ngày", TODAY)
        self.assertTrue(r.matches("2026-12-21", "2026-12-22"))
        self.assertFalse(r.matches("2026-12-22", "2026-12-23"))  # mô hình tính lệch 1 ngày
        self.assertFalse(r.matches("không-phải-ngày", "2026-12-22"))
        self.assertTrue(normalize_dates("Tôi muốn nghỉ", TODAY).matches("2026-12-21", "2026-12-21"))

    def test_to_dict_is_json(self):
        d = normalize_dates("nghỉ từ 28/12 đến 30/12", TODAY).to_dict()
        self.assertEqual(json.loads(json.dumps(d, ensure_ascii=False))["date_from"], "2026-12-28")
        self.assertEqual(d["dates"][0]["text"], "từ 28/12 đến 30/12")

    def test_listed_days_share_the_month_of_the_last_one(self):  # HTA-72
        for text, expected in (
            ("nghỉ ngày 18 và 19 tháng 1 năm 2027", ("2027-01-18", "2027-01-19")),
            ("nghỉ ngày 18 và 19 tháng 3", ("2027-03-18", "2027-03-19")),
            ("nghỉ 19, 20, 21/1", ("2027-01-19", "2027-01-21")),
            ("nghỉ từ ngày 18 đến ngày 20 tháng 3", ("2027-03-18", "2027-03-20")),
            ("nghỉ thứ 2, 21/12", ("2026-12-21", "2026-12-21")),  # số 2 là thứ, không phải mùng 2
        ):
            with self.subTest(text):
                self.assertEqual(span(text), expected)
                self.assertFalse(normalize_dates(text, TODAY).separate)
        self.assertIsNone(span("nghỉ ngày 31 và 32/1"))

    def test_listed_days_can_start_in_the_month_before(self):  # HTA-72
        for text, expected in (
            ("nghỉ phép năm ngày 31 và 1/1", ["2026-12-31", "2027-01-01"]),
            ("nghỉ 31 và 1/1/2027", ["2026-12-31", "2027-01-01"]),
            ("nghỉ ngày 30, 31 và 1/1", ["2026-12-30", "2026-12-31", "2027-01-01"]),
            ("nghỉ ngày 31, 1 và 2/1", ["2026-12-31", "2027-01-01", "2027-01-02"]),
            ("nghỉ ngày 31 và 1/2/2027", ["2027-01-31", "2027-02-01"]),  # tháng 2 không có ngày 31
            ("nghỉ ngày 20 và 18/1/2027", ["2027-01-20", "2027-01-18"]),  # nói ngược, vẫn cùng tháng
        ):
            with self.subTest(text):
                found = normalize_dates(text, date(2026, 12, 29))
                self.assertEqual([m.start.isoformat() for m in found.mentions], expected)
        self.assertFalse(normalize_dates("nghỉ ngày 31 và 1/1", date(2026, 12, 29)).separate)

    def test_days_with_work_days_between_are_separate(self):  # HTA-72
        for text in ("18/01/2027 và ngày 22/01/2027", "18, 20/1", "thứ hai và thứ tư tuần sau", "18/1 hoặc 22/1",
                     "từ 18/1 đến 19/1 và 25/1"):
            with self.subTest(text):
                self.assertTrue(normalize_dates(f"Tôi nghỉ {text}", TODAY).separate)
        for text in ("18/1 và 19/1", "thứ sáu 15/1 và thứ hai 18/1", "từ 18/1 đến 22/1"):  # cuối tuần ở giữa
            with self.subTest(text):
                self.assertFalse(normalize_dates(f"Tôi nghỉ {text}", TODAY).separate)

    def test_dates_the_calendar_does_not_have(self):  # HTA-72
        for text in ("29/02/2027", "31/4/2027", "ngày 31 tháng 4", "2027-02-29", "từ 28 đến 30/2/2027", "30 và 31/4",
                     "ngày 32", "từ 25/02/2027 đến 29/02/2027"):
            with self.subTest(text):
                found = normalize_dates(f"Cho tôi nghỉ phép năm {text}", TODAY)
                self.assertTrue(found.invalid)
                self.assertIn("lịch không có ngày này", found.prompt_hint())
        for text in ("29/02/2028", "nghỉ 1/2 ngày thứ sáu", "28/02/2027", "từ 28 đến 30/12"):
            with self.subTest(text):
                self.assertEqual(normalize_dates(text, TODAY).invalid, ())

    def test_shared_month_range_can_start_in_the_month_before(self):  # HTA-72
        self.assertEqual(span("nghỉ từ 28 đến 3/1"), ("2026-12-28", "2027-01-03"))
        self.assertTrue(normalize_dates("nghỉ từ 28 đến 25/1", TODAY).invalid)

    def test_corrected_date_replaces_the_first_one(self):  # HTA-72
        for text in ("nghỉ 08/03/2027, à không, 09/03/2027", "nghỉ 08/03/2027, nhầm, 09/03/2027",
                     "không phải 08/03/2027 mà là 09/03/2027", "đổi từ 08/03/2027 sang 09/03/2027",
                     "đổi ngày 08/03/2027 thành ngày 09/03/2027"):
            with self.subTest(text):
                self.assertEqual(span(text), ("2027-03-09", "2027-03-09"))
        self.assertEqual(span("đổi thành từ 08/03/2027 đến 10/03/2027"), ("2027-03-08", "2027-03-10"))

    def test_two_leaves_in_one_sentence(self):  # HTA-72
        for text in ("phép năm 08/03/2027 và nghỉ ốm 10/03/2027", "phép năm 08/03/2027 và nghỉ ốm 09/03/2027",
                     "nghỉ 08/03/2027 rồi nghỉ tiếp 11/03/2027", "nghỉ 08/03/2027,10/03/2027"):
            with self.subTest(text):
                self.assertTrue(normalize_dates(text, TODAY).separate)
        for text in ("nghỉ từ 08/03/2027, kết thúc 10/03/2027", "nghỉ 08/03/2027 và 09/03/2027",
                     "nghỉ từ 08/03/2027 đến hết ngày 10/03/2027"):
            with self.subTest(text):
                self.assertFalse(normalize_dates(text, TODAY).separate)

    def test_empty_input(self):
        self.assertIsNone(normalize_dates("", TODAY).span())
        self.assertIsNone(normalize_dates(None, TODAY).span())


if __name__ == "__main__":
    unittest.main()
