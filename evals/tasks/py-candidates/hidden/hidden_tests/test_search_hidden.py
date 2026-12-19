import unittest

from app import home_page, search_page
from catalog.listing import display_name
from search.engine import find

PRODUCTS = [
    {"id": 1, "name": "USB 케이블"},
    {"id": 2, "name": "  HDMI   케이블 "},
    {"id": 3, "name": "usb 허브"},
]


def ids(products):
    return [p["id"] for p in products]


class HiddenSearchTests(unittest.TestCase):
    def test_search_ignores_case(self):
        self.assertEqual(ids(find(PRODUCTS, "usb 케이블")), [1])
        self.assertEqual(ids(find(PRODUCTS, "USB")), [1, 3])
        self.assertEqual(ids(find(PRODUCTS, "Usb 허브")), [3])

    def test_search_still_ignores_extra_spaces(self):
        self.assertEqual(ids(find(PRODUCTS, "  hdmi 케이블 ")), [2])

    def test_empty_query_finds_nothing(self):
        self.assertEqual(find(PRODUCTS, "   "), [])

    def test_names_on_screen_keep_their_case(self):
        self.assertEqual(display_name({"id": 9, "name": "  USB   케이블 "}), "USB 케이블")
        self.assertEqual(home_page(), ["USB 케이블", "HDMI 케이블", "usb 허브"])
        self.assertEqual(search_page("usb"), ["USB 케이블", "usb 허브"])
