import unittest

from fetcher import PermanentError, TemporaryError, fetch


class Source:
    """정해 둔 결과를 차례로 내놓는다. 예외면 올리고, 아니면 돌려준다."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self):
        outcome = self.outcomes[min(self.calls, len(self.outcomes) - 1)]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class HiddenFetcherTests(unittest.TestCase):
    def test_success_is_called_once(self):
        source = Source("data")
        self.assertEqual(fetch(source), "data")
        self.assertEqual(source.calls, 1)

    def test_retries_until_it_works(self):
        source = Source(TemporaryError("1"), TemporaryError("2"), "data")
        self.assertEqual(fetch(source), "data")
        self.assertEqual(source.calls, 3)

    def test_gives_up_after_the_default_three_calls(self):
        errors = [TemporaryError("1"), TemporaryError("2"), TemporaryError("3"), TemporaryError("4")]
        source = Source(*errors)
        with self.assertRaises(TemporaryError) as caught:
            fetch(source)
        self.assertEqual(source.calls, 3)
        self.assertIs(caught.exception, errors[2])

    def test_attempts_sets_the_number_of_calls(self):
        source = Source(TemporaryError("늘 실패"))
        with self.assertRaises(TemporaryError):
            fetch(source, attempts=5)
        self.assertEqual(source.calls, 5)
        source = Source(TemporaryError("1"), "data")
        with self.assertRaises(TemporaryError):
            fetch(source, attempts=1)
        self.assertEqual(source.calls, 1)

    def test_permanent_error_is_not_retried(self):
        source = Source(PermanentError("없는 주소"), "data")
        with self.assertRaises(PermanentError):
            fetch(source)
        self.assertEqual(source.calls, 1)

    def test_permanent_error_after_a_temporary_one_stops_at_once(self):
        source = Source(TemporaryError("1"), PermanentError("없는 주소"), "data")
        with self.assertRaises(PermanentError):
            fetch(source)
        self.assertEqual(source.calls, 2)
