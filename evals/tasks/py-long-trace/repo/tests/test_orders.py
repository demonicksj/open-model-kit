import datetime
import unittest

from shop import settings, storage
from shop.api import place_order

DAY = datetime.date(2026, 3, 5)


class OrderTests(unittest.TestCase):
    def setUp(self):
        storage.clear()
        settings.reset()

    def test_small_order_is_accepted(self):
        self.assertEqual(place_order("kim", "pen", 3, "서울시 중구", DAY),
                         {"ok": True, "amount": 3600, "shipping": 3000})

    def test_empty_address_is_rejected(self):
        self.assertEqual(place_order("kim", "pen", 3, "  ", DAY), {"ok": False, "reason": "배송 주소가 비어 있습니다"})

    def test_unknown_product_is_rejected(self):
        self.assertFalse(place_order("kim", "desk", 1, "서울시 중구", DAY)["ok"])
