import unittest

from app import home_page, search_page


class AppTests(unittest.TestCase):
    def test_search_by_a_word(self):
        self.assertEqual(search_page("케이블"), ["USB 케이블", "HDMI 케이블"])

    def test_home_page_lists_every_product(self):
        self.assertEqual(len(home_page()), 3)
