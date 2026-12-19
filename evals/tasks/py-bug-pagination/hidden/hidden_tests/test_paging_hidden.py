import unittest

from paging import paginate


class HiddenPagingTests(unittest.TestCase):
    def test_last_partial_page_is_kept(self):
        self.assertEqual(paginate([0, 1, 2, 3, 4], 2), [[0, 1], [2, 3], [4]])

    def test_twenty_five_orders_in_tens(self):
        pages = paginate(list(range(25)), 10)
        self.assertEqual([len(p) for p in pages], [10, 10, 5])
        self.assertEqual(pages[-1], [20, 21, 22, 23, 24])

    def test_exact_split_has_no_empty_page(self):
        self.assertEqual(paginate(list(range(20)), 10), [list(range(10)), list(range(10, 20))])

    def test_fewer_items_than_one_page(self):
        self.assertEqual(paginate(["a"], 10), [["a"]])

    def test_empty_list(self):
        self.assertEqual(paginate([], 10), [])

    def test_size_must_be_positive(self):
        with self.assertRaises(ValueError):
            paginate([1], 0)
