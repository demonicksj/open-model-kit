import unittest

from fetcher import PermanentError, fetch


class FetcherTests(unittest.TestCase):
    def test_returns_what_the_source_returns(self):
        self.assertEqual(fetch(lambda: "data"), "data")

    def test_permanent_error_is_raised(self):
        def source():
            raise PermanentError("없는 주소")
        with self.assertRaises(PermanentError):
            fetch(source)
