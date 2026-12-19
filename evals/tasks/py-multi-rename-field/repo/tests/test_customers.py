import unittest

from export import to_csv
from models import make_customer
from search import find


class CustomerTests(unittest.TestCase):
    def setUp(self):
        self.customers = [make_customer("김하나", "010-1111-2222"), make_customer("이두리", "010-3333-4444")]

    def test_customer_fields(self):
        self.assertEqual(self.customers[0]["tel"], "010-1111-2222")

    def test_export_starts_with_the_column_names(self):
        self.assertEqual(to_csv(self.customers).splitlines()[0], "name,tel")

    def test_find_by_number(self):
        self.assertEqual([c["name"] for c in find(self.customers, "3333")], ["이두리"])
