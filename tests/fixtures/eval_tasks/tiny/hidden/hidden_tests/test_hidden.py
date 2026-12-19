import unittest

from calc import add


class HiddenAddTests(unittest.TestCase):
    def test_negative(self):
        self.assertEqual(add(-1, 1), 0)

    def test_same_numbers(self):
        self.assertEqual(add(4, 4), 8)
