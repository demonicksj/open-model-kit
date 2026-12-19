import datetime
import unittest

from invoice import build_invoice
from report import build_report


class DocumentTests(unittest.TestCase):
    def test_report_has_title_rows_and_total(self):
        lines = build_report("월간 매출", [("사과", 12000), ("배", 3500)]).split("\n")
        self.assertEqual(lines[0], "# 월간 매출")
        self.assertIn("- 사과: 12,000원", lines)
        self.assertEqual(lines[-1], "합계: 15,500원")

    def test_invoice(self):
        text = build_invoice("김하나", 12000, datetime.date(2026, 3, 5))
        self.assertEqual(text.split("\n")[0], "청구서: 김하나")
        self.assertIn("금액: 12,000원", text)
