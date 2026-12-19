import unittest

from paging import paginate


class PagingTests(unittest.TestCase):
    def test_even_split(self):
        self.assertEqual(paginate([1, 2, 3, 4], 2), [[1, 2], [3, 4]])

    def test_size_must_be_positive(self):
        with self.assertRaises(ValueError):
            paginate([1, 2], 0)
