import unittest

from core import ratelimit


class FakeErr(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


class RateLimitTests(unittest.TestCase):
    def test_detects_429_code(self):
        self.assertTrue(ratelimit.looks_rate_limited(FakeErr("boom", code=429)))

    def test_detects_resource_exhausted(self):
        self.assertTrue(ratelimit.looks_rate_limited(FakeErr("RESOURCE_EXHAUSTED: quota")))

    def test_normal_error_not_rate_limit(self):
        self.assertFalse(ratelimit.looks_rate_limited(FakeErr("invalid api key", code=400)))

    def test_retry_seconds_parsed(self):
        self.assertEqual(ratelimit.retry_seconds(FakeErr("Please retry in 34.5s")), 35)

    def test_retry_default(self):
        self.assertEqual(ratelimit.retry_seconds(FakeErr("no hint")), 60)


if __name__ == "__main__":
    unittest.main()
