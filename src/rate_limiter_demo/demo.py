from __future__ import annotations

import argparse
import json
import time

from .sliding_window import SlidingWindowRateLimiter
from .token_bucket import TokenBucketRateLimiter


def main() -> None:
    parser = argparse.ArgumentParser(description="Rate limiter demo")
    parser.add_argument("--algorithm", choices=["token_bucket", "sliding_window"], default="token_bucket")
    parser.add_argument("--key", default="user_123")
    parser.add_argument("--requests", type=int, default=8)
    parser.add_argument("--interval", type=float, default=0.2, help="seconds between requests")
    args = parser.parse_args()

    if args.algorithm == "token_bucket":
        limiter = TokenBucketRateLimiter(capacity=5, refill_rate_per_second=2.0)
        fn = lambda: limiter.allow(args.key)
    else:
        limiter = SlidingWindowRateLimiter(limit=5, window_seconds=2.0)
        fn = lambda: limiter.allow(args.key)

    for i in range(1, args.requests + 1):
        decision = fn()
        print(json.dumps({"request": i, **decision.to_dict()}, ensure_ascii=False))
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
