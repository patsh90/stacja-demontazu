"""Tests for the Panorama Firm helpers in enrich_contacts.py (T-0006 / T-0009)."""
import random
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import enrich_contacts as e  # noqa: E402

CHALLENGE = ('<html><head><title></title></head><body>'
             'Potwierdź swoją tożsamość captcha</body></html>')
RESULTS = '<html><head><title>Kolekcja</title></head><body>' + 'x' * 40000 + '</body></html>'


class IsChallengeTest(unittest.TestCase):
    def test_detects_the_challenge_page(self):
        self.assertTrue(e.is_challenge(CHALLENGE))

    def test_real_results_are_not_a_challenge(self):
        self.assertFalse(e.is_challenge(RESULTS))

    def test_empty_title_and_small_page_is_a_challenge(self):
        self.assertTrue(e.is_challenge('<html><title></title>' + 'x' * 100))

    def test_empty_body_is_not_a_challenge(self):
        self.assertFalse(e.is_challenge(''))


class BackoffTest(unittest.TestCase):
    def test_stays_within_bounds(self):
        for attempt in range(1, 8):
            delay = e.backoff_seconds(attempt)
            self.assertGreaterEqual(delay, 0.8)   # base 1.0 * 0.8 jitter
            self.assertLessEqual(delay, 3.6)      # cap 3.0 * 1.2 jitter

    def test_grows_before_the_cap(self):
        random.seed(1)
        first = e.backoff_seconds(1, base=1.0, factor=2.0)
        random.seed(1)
        fourth = e.backoff_seconds(4, base=1.0, factor=2.0)
        self.assertLess(first, fourth)


class FetchWithRetriesTest(unittest.TestCase):
    def setUp(self):
        self._sleep = e.time.sleep
        self._get = e._pf_get
        e.time.sleep = lambda *_: None  # do not actually wait in tests

    def tearDown(self):
        e.time.sleep = self._sleep
        e._pf_get = self._get

    def test_retries_past_the_challenge(self):
        pages = iter([CHALLENGE, CHALLENGE, RESULTS])
        calls = {"n": 0}

        def fake(_url):
            calls["n"] += 1
            return next(pages)

        e._pf_get = fake
        self.assertEqual(e.fetch_with_retries("u"), RESULTS)
        self.assertEqual(calls["n"], 3)

    def test_all_challenges_raises_blocked(self):
        e._pf_get = lambda _url: CHALLENGE
        with self.assertRaises(e.FetchFailed) as caught:
            e.fetch_with_retries("u", attempts=3)
        self.assertEqual(caught.exception.reason, "blocked")

    def test_http_error_then_results(self):
        pages = iter([HTTPError("u", 500, "boom", {}, None), RESULTS])

        def fake(_url):
            item = next(pages)
            if isinstance(item, Exception):
                raise item
            return item

        e._pf_get = fake
        self.assertEqual(e.fetch_with_retries("u"), RESULTS)

    def test_all_http_errors_raises_fetch_error(self):
        def fake(url):
            raise HTTPError(url, 500, "boom", {}, None)

        e._pf_get = fake
        with self.assertRaises(e.FetchFailed) as caught:
            e.fetch_with_retries("u", attempts=2)
        self.assertEqual(caught.exception.reason, "fetch error")


if __name__ == "__main__":
    unittest.main()
