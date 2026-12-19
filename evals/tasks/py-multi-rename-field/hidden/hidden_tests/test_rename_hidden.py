import json
import tempfile
import unittest
from pathlib import Path

from export import to_csv
from models import make_customer
from search import find
from store import load, save


class HiddenRenameTests(unittest.TestCase):
    def setUp(self):
        self.customers = [make_customer("김하나", "010-1111-2222"), make_customer("이두리", "010-3333-4444")]

    def test_customer_uses_the_new_name_only(self):
        self.assertEqual(self.customers[0], {"name": "김하나", "phone": "010-1111-2222"})

    def test_saved_file_uses_the_new_name_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "customers.json"
            save(self.customers, path)
            saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved, [{"name": "김하나", "phone": "010-1111-2222"},
                                 {"name": "이두리", "phone": "010-3333-4444"}])

    def test_saved_file_can_be_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "customers.json"
            save(self.customers, path)
            self.assertEqual(load(path), self.customers)

    def test_export(self):
        self.assertEqual(to_csv(self.customers), "name,phone\n김하나,010-1111-2222\n이두리,010-3333-4444\n")

    def test_find_by_number_and_by_name(self):
        self.assertEqual(find(self.customers, "3333"), [self.customers[1]])
        self.assertEqual(find(self.customers, "하나"), [self.customers[0]])
        self.assertEqual(find(self.customers, "010"), self.customers)
