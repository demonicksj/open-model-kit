import unittest

from orders import list_orders

ORDERS = [
    {"id": 3, "customer": "kim", "status": "paid", "date": "2026-03-04"},
    {"id": 1, "customer": "lee", "status": "new", "date": "2026-03-01"},
    {"id": 4, "customer": "kim", "status": "cancelled", "date": "2026-03-05"},
    {"id": 2, "customer": "lee", "status": "paid", "date": "2026-03-02"},
]


def ids(orders):
    return [o["id"] for o in orders]


class HiddenOrdersTests(unittest.TestCase):
    def test_filter_by_status(self):
        self.assertEqual(ids(list_orders(ORDERS, status="paid")), [2, 3])
        self.assertEqual(ids(list_orders(ORDERS, status="new")), [1])

    def test_status_and_customer_together(self):
        self.assertEqual(ids(list_orders(ORDERS, customer="kim", status="paid")), [3])
        self.assertEqual(ids(list_orders(ORDERS, customer="lee", status="cancelled")), [])

    def test_unknown_status_gives_nothing(self):
        self.assertEqual(list_orders(ORDERS, status="refunded"), [])

    def test_without_status_nothing_changes(self):
        self.assertEqual(ids(list_orders(ORDERS)), [1, 2, 3, 4])
        self.assertEqual(ids(list_orders(ORDERS, "kim")), [3, 4])
        self.assertEqual(ids(list_orders(ORDERS, customer="lee")), [1, 2])

    def test_input_list_is_not_changed(self):
        before = [dict(o) for o in ORDERS]
        list_orders(ORDERS, status="paid")
        self.assertEqual(ORDERS, before)
