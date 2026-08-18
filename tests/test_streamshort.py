"""Offline tests for encoding, storage, and rate limiting."""
import time
from app.base62 import encode, decode
from app.storage import InMemoryStore
from app.rate_limit import TokenBucketLimiter


def test_base62_roundtrip():
    for n in [0, 1, 61, 62, 1000, 999999, 3_521_614_606_207]:
        assert decode(encode(n)) == n


def test_codes_are_unique_and_grow():
    store = InMemoryStore()
    codes = {encode(store.next_id()) for _ in range(1000)}
    assert len(codes) == 1000  # no collisions


def test_click_counting():
    store = InMemoryStore()
    code = encode(store.next_id())
    store.put(code, "https://example.com")
    for _ in range(3):
        store.incr_clicks(code)
    assert store.get_clicks(code) == 3


def test_rate_limiter_blocks_burst_then_refills():
    limiter = TokenBucketLimiter(rate_per_sec=100, capacity=3)
    assert [limiter.allow("ip") for _ in range(3)] == [True, True, True]
    assert limiter.allow("ip") is False          # bucket empty
    time.sleep(0.05)                             # refill ~5 tokens
    assert limiter.allow("ip") is True


def test_limiter_is_per_key():
    limiter = TokenBucketLimiter(rate_per_sec=1, capacity=1)
    assert limiter.allow("a") is True
    assert limiter.allow("b") is True            # different client unaffected
    assert limiter.allow("a") is False
