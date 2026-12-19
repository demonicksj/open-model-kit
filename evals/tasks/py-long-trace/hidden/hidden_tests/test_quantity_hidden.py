import datetime
import unittest

from shop import settings, storage
from shop.api import place_order

DAY = datetime.date(2026, 3, 5)


def accepted(quantity, customer="kim"):
    return place_order(customer, "pen", quantity, "서울시 중구", DAY)["ok"]


class HiddenQuantityTests(unittest.TestCase):
    def setUp(self):
        storage.clear()
        settings.reset()
        self.addCleanup(settings.reset)

    def test_the_configured_limit_is_enforced(self):
        self.assertTrue(accepted(20))
        self.assertFalse(accepted(21))
        self.assertFalse(accepted(30))

    def test_the_limit_follows_the_setting_when_it_is_lowered(self):
        settings.override(max_quantity=5)
        self.assertTrue(accepted(5))
        self.assertFalse(accepted(6))

    def test_the_limit_follows_the_setting_when_it_is_raised(self):
        settings.override(max_quantity=40)
        self.assertTrue(accepted(30))
        self.assertFalse(accepted(41))

    def test_the_limit_goes_back_after_reset(self):
        settings.override(max_quantity=40)
        settings.reset()
        self.assertFalse(accepted(30))

    def test_other_rules_still_apply(self):
        self.assertFalse(accepted(0))
        settings.override(min_amount=5000)
        self.assertFalse(accepted(1))
        self.assertFalse(place_order("kim", "pen", 3, " ", DAY)["ok"])
