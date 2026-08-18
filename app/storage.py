"""Storage abstraction with two implementations.

The API depends only on the `Store` protocol, so the same code runs on an
in-memory store (tests, local demo) or a Redis/Postgres-backed store in
production. `next_id` returns a monotonic counter — the source of short codes.
"""
from __future__ import annotations
from typing import Protocol
import threading


class Store(Protocol):
    def next_id(self) -> int: ...
    def put(self, code: str, url: str) -> None: ...
    def get(self, code: str) -> str | None: ...
    def incr_clicks(self, code: str) -> int: ...
    def get_clicks(self, code: str) -> int: ...


class InMemoryStore:
    """Thread-safe, dependency-free. Mirrors the Redis semantics used below."""

    def __init__(self) -> None:
        self._counter = 0
        self._urls: dict[str, str] = {}
        self._clicks: dict[str, int] = {}
        self._lock = threading.Lock()

    def next_id(self) -> int:
        with self._lock:
            self._counter += 1
            return self._counter

    def put(self, code: str, url: str) -> None:
        self._urls[code] = url

    def get(self, code: str) -> str | None:
        return self._urls.get(code)

    def incr_clicks(self, code: str) -> int:
        with self._lock:
            self._clicks[code] = self._clicks.get(code, 0) + 1
            return self._clicks[code]

    def get_clicks(self, code: str) -> int:
        return self._clicks.get(code, 0)


class RedisStore:
    """Production store. INCR gives an atomic distributed counter; a local
    dict acts as an L1 cache in front of Redis to cut read latency on hot codes.
    Enable by installing redis and pointing REDIS_URL at a server.
    """

    def __init__(self, url: str) -> None:
        import redis  # lazy import keeps redis optional
        self._r = redis.from_url(url, decode_responses=True)
        self._l1: dict[str, str] = {}

    def next_id(self) -> int:
        return int(self._r.incr("ss:counter"))

    def put(self, code: str, url: str) -> None:
        self._r.set(f"ss:url:{code}", url)
        self._l1[code] = url

    def get(self, code: str) -> str | None:
        if code in self._l1:            # L1 cache hit
            return self._l1[code]
        url = self._r.get(f"ss:url:{code}")
        if url:
            self._l1[code] = url        # populate cache
        return url

    def incr_clicks(self, code: str) -> int:
        return int(self._r.incr(f"ss:clicks:{code}"))

    def get_clicks(self, code: str) -> int:
        return int(self._r.get(f"ss:clicks:{code}") or 0)
