"""StreamShort API.

POST /shorten           create a short code (rate-limited)
GET  /{code}            302 redirect + async-ish click count
GET  /api/{code}/stats  click analytics
"""
from __future__ import annotations
import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

from .base62 import encode
from .storage import InMemoryStore, RedisStore
from .rate_limit import TokenBucketLimiter

app = FastAPI(title="StreamShort", version="1.0.0")

redis_url = os.getenv("REDIS_URL")
store = RedisStore(redis_url) if redis_url else InMemoryStore()
limiter = TokenBucketLimiter(rate_per_sec=5, capacity=10)
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


class ShortenRequest(BaseModel):
    url: HttpUrl


class ShortenResponse(BaseModel):
    code: str
    short_url: str
    long_url: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "backend": type(store).__name__}


@app.post("/shorten", response_model=ShortenResponse)
def shorten(req: ShortenRequest, request: Request) -> ShortenResponse:
    client = request.client.host if request.client else "anon"
    if not limiter.allow(client):
        raise HTTPException(429, "Rate limit exceeded")
    code = encode(store.next_id())
    store.put(code, str(req.url))
    return ShortenResponse(
        code=code, short_url=f"{BASE_URL}/{code}", long_url=str(req.url)
    )


@app.get("/{code}")
def redirect(code: str) -> RedirectResponse:
    url = store.get(code)
    if not url:
        raise HTTPException(404, "Unknown code")
    store.incr_clicks(code)  # in prod: fire-and-forget to an async queue
    return RedirectResponse(url, status_code=302)


@app.get("/api/{code}/stats")
def stats(code: str) -> dict:
    if store.get(code) is None:
        raise HTTPException(404, "Unknown code")
    return {"code": code, "clicks": store.get_clicks(code)}
