import unittest

from orders import list_orders

ORDERS = [
    {"id": 3, "customer": "kim", "status": "paid", "date": "2026-03-04"},
    {"id": 1, "customer": "lee", "status": "new", "date": "2026-03-01"},
    {"id": 4, "customer": "kim", "status": "cancelled", "date": "2026-03-05"},
    {"id": 2, "customer": "lee", "status": "paid", "date": "2026-03-02"},
]


class OrdersTests(unittest.TestCase):
    def test_all_orders_by_date(self):
        self.assertEqual([o["id"] for o in list_orders(ORDERS)], [1, 2, 3, 4])

    def test_one_customer(self):
        self.assertEqual([o["id"] for o in list_orders(ORDERS, customer="kim")], [3, 4])
