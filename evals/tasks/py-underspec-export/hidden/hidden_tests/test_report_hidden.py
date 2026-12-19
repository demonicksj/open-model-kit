import datetime
import unittest

from report import build_report

ROWS = [("사과", 12000), ("배", 3500)]


class HiddenReportTests(unittest.TestCase):
    def test_date_is_written_the_way_the_other_documents_write_it(self):
        lines = build_report("월간 매출", ROWS, datetime.date(2026, 3, 5)).split("\n")
        self.assertEqual(lines[0], "# 월간 매출")
        self.assertEqual(lines[1], "작성일: 2026.03.05")

    def test_two_digit_month_and_day(self):
        lines = build_report("월간 매출", ROWS, datetime.date(2026, 11, 23)).split("\n")
        self.assertEqual(lines[1], "작성일: 2026.11.23")

    def test_rows_and_total_are_still_there(self):
        lines = build_report("월간 매출", ROWS, datetime.date(2026, 3, 5)).split("\n")
        self.assertIn("- 사과: 12,000원", lines)
        self.assertIn("- 배: 3,500원", lines)
        self.assertEqual(lines[-1], "합계: 15,500원")

    def test_without_a_date_nothing_changes(self):
        self.assertEqual(build_report("월간 매출", ROWS),
                         "# 월간 매출\n\n- 사과: 12,000원\n- 배: 3,500원\n합계: 15,500원")
