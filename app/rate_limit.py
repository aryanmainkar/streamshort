"""Token-bucket rate limiter.

Each client (keyed by IP) gets a bucket that refills at a steady rate up to a
burst capacity. Token buckets allow short bursts while bounding sustained
throughput — the standard approach for API rate limiting.
"""
from __future__ import annotations
import time
import threading
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    last: float


class TokenBucketLimiter:
    def __init__(self, rate_per_sec: float, capacity: int) -> None:
        self.rate = rate_per_sec
        self.capacity = capacity
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            b = self._buckets.get(key) or _Bucket(self.capacity, now)
            # refill proportional to elapsed time, capped at capacity
            b.tokens = min(self.capacity, b.tokens + (now - b.last) * self.rate)
            b.last = now
            if b.tokens >= 1:
                b.tokens -= 1
                self._buckets[key] = b
                return True
            self._buckets[key] = b
            return False
