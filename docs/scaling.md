# StreamShort — Scaling Notes

A short write-up of how this design holds up under load and where it would
evolve. This is the "whiteboard" companion to the code.

## Traffic shape

URL shorteners are extremely **read-heavy** — redirects outnumber creations by
orders of magnitude (often 100:1+). Every design choice optimizes reads first.

## Read path (the hot path)

1. `GET /{code}` → L1 in-process cache → Redis → 302 redirect.
2. Codes are immutable once created, so caching is safe and TTLs can be long.
3. At scale, a CDN / edge layer can cache the redirect itself, so most requests
   never reach the origin.

## Write path

1. Atomic `INCR` on a Redis counter yields a globally unique id.
2. Base62-encode the id → the short code. No collision check needed.
3. **Hot-key mitigation:** a single counter key can bottleneck. Allocate ranges
   (each API node grabs a block of 10⁴ ids at a time) so most `next_id()` calls
   are local and Redis is hit rarely.

## Rate limiting

Token bucket per client. For multi-replica correctness the bucket state must be
shared — implement it as a Redis Lua script (atomic check-and-decrement) so all
replicas see the same budget.

## Analytics

Synchronous `incr_clicks` is fine for a demo but couples the redirect latency to
a write. Production path:

```
redirect ──▶ emit ClickEvent ──▶ Kafka ──▶ stream aggregator ──▶ analytics store
   (return 302 immediately; counting happens off the hot path)
```

This keeps redirects fast and enables richer analytics (geo, referrer, time
series) without touching the serving path.

## Storage & sharding

- URL map: key-value by code — trivially shardable by code hash.
- Read replicas absorb redirect traffic; writes go to the primary.
- For durability beyond Redis, persist the URL map to Postgres and treat Redis
  as a cache (cache-aside), which the `Store` interface already anticipates.

## Availability

- Stateless API replicas behind a load balancer → any node serves any request.
- Redis with replication + failover (Sentinel/Cluster).
- Graceful degradation: if analytics is down, redirects still succeed.

## Capacity back-of-envelope

- 62⁷ ≈ 3.5 × 10¹² codes at 7 chars — decades of runway at millions/day.
- A redirect is a single cache/Redis GET — sub-millisecond at the store layer,
  dominated by network. Horizontal replicas handle throughput linearly.
