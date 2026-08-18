# StreamShort — Scalable URL Shortener

A URL shortener built as a **system-design exercise**: base62 code generation,
a caching layer, token-bucket rate limiting, and click analytics — behind a
storage interface that runs in-memory locally and on Redis in production.

**Stack:** Python · FastAPI · Redis · Docker
**Concepts:** system design, base62 encoding, distributed counters, caching
(L1 + Redis), token-bucket rate limiting, horizontal scalability, API design.

---

## Why it's interesting

- **Codes without lookups.** A monotonic counter (`INCR` in Redis — atomic and
  distributed) is base62-encoded, so generation is O(1) with no collision
  checks. 62⁷ ≈ 3.5 trillion codes before growing a character.
- **Caching layer.** Hot short-codes are served from an in-process L1 cache in
  front of Redis, cutting redirect latency on the read-heavy path (redirects
  vastly outnumber creations).
- **Rate limiting that allows bursts.** A per-client token bucket bounds
  sustained throughput while tolerating short spikes — the standard API pattern.
- **Swappable persistence.** Everything depends on a `Store` protocol, so the
  in-memory store (tests/demo) and the Redis store are drop-in interchangeable.
- **Tested.** base62 round-trips, collision-free generation, click counting,
  and burst/refill + per-key isolation of the limiter.

## Architecture

```
                      ┌──────────── API (stateless, N replicas) ───────────┐
  client ── POST ───▶ │ rate limit (token bucket, per IP)                  │
                      │      │                                             │
                      │      ▼                                             │
                      │ next_id ─▶ base62 encode ─▶ store.put ─────────────┼─▶ Redis
                      │                                                    │  (counter,
  client ── GET /code ─▶ store.get  (L1 cache ─▶ Redis) ─▶ 302 redirect ──┼─  url map,
                      │             + incr_clicks (async in prod)          │   clicks)
                      └────────────────────────────────────────────────────┘
```

Because the API holds no per-request state, it scales horizontally: put N
replicas behind a load balancer; Redis is the shared source of truth for the
counter, URL map, and click counts.

### Design decisions & trade-offs

| Decision | Rationale | At larger scale |
|---|---|---|
| Counter + base62 | O(1), collision-free, compact | Range-allocate counter blocks per node to avoid a hot key |
| L1 cache before Redis | Cheap read latency win on hot codes | Add a CDN/edge cache for redirects |
| Sync click increment | Simple, correct for the demo | Fire-and-forget to a queue (Kafka) → batch aggregate |
| Token bucket per IP | Burst-friendly, bounded | Move buckets into Redis for multi-replica correctness |
| Store protocol | Testable, swappable | Split reads/writes; add read replicas |

See `docs/scaling.md` for the deeper write-up (sharding, analytics pipeline,
custom aliases, expiry).

## Run it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload        # in-memory; http://localhost:8000/docs

# with Redis + caching
docker compose up --build            # API on :8000, Redis on :6379

curl -X POST localhost:8000/shorten -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/some/very/long/path"}'
# → { "code": "1", "short_url": "http://localhost:8000/1", ... }

curl -i localhost:8000/1             # 302 redirect
curl localhost:8000/api/1/stats      # { "code": "1", "clicks": 1 }
```

## Test
```bash
pytest -q
```

## Layout
```
app/
  base62.py     compact code encode/decode
  storage.py    Store protocol + InMemory & Redis (with L1 cache)
  rate_limit.py token-bucket limiter
  main.py       FastAPI endpoints
tests/          encoding, storage, rate-limit behaviour
docs/scaling.md system-design deep dive
```
