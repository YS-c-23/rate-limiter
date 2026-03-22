import unittest

from rate_limiter_demo.sliding_window import SlidingWindowRateLimiter
from rate_limiter_demo.token_bucket import TokenBucketRateLimiter


class RateLimiterTests(unittest.TestCase):
    def test_token_bucket_basic_flow(self) -> None:
        limiter = TokenBucketRateLimiter(capacity=3, refill_rate_per_second=1.0)
        now = 100.0

        self.assertTrue(limiter.allow("u1", now=now).allowed)
        self.assertTrue(limiter.allow("u1", now=now).allowed)
        third = limiter.allow("u1", now=now)
        self.assertTrue(third.allowed)
        denied = limiter.allow("u1", now=now)
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.remaining, 0)
        self.assertEqual(denied.retry_after_seconds, 1.0)

        later = limiter.allow("u1", now=101.0)
        self.assertTrue(later.allowed)

    def test_sliding_window_basic_flow(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=2, window_seconds=10.0)

        self.assertTrue(limiter.allow("api", now=100.0).allowed)
        self.assertTrue(limiter.allow("api", now=101.0).allowed)
        denied = limiter.allow("api", now=105.0)
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.retry_after_seconds, 5.0)

        reopened = limiter.allow("api", now=110.0)
        self.assertTrue(reopened.allowed)


if __name__ == "__main__":
    unittest.main()
