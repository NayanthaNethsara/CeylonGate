import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any, Protocol

from redis.asyncio import Redis

from cg_common.config import get_settings

_TOKEN_BUCKET = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local state = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(state[1]) or capacity
local ts = tonumber(state[2]) or now
tokens = math.min(capacity, tokens + (now - ts) * refill)
local allowed = 0
if tokens >= 1 then
  tokens = tokens - 1
  allowed = 1
end
redis.call('HSET', key, 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', key, math.ceil(capacity / refill) + 60)
return allowed
"""

RECENT_EVENTS = 100


class Cache(Protocol):
    def client(self) -> Redis: ...
    async def ping(self) -> None: ...
    async def aclose(self) -> None: ...
    async def rate_limit_take(self, key: str, capacity: int, refill_per_sec: float) -> bool: ...
    async def revocation_get(self, partner_id: str) -> bool | None: ...
    async def revocation_set(self, partner_id: str, revoked: bool) -> None: ...
    async def publish(self, channel: str, event: dict[str, Any]) -> dict[str, Any]: ...
    async def recent(self, channel: str, after: int = 0) -> list[dict[str, Any]]: ...
    def subscribe(
        self, channel: str, ready: asyncio.Event | None = None
    ) -> AsyncIterator[dict[str, Any]]: ...


class RedisCache:
    """Redis-backed rate limiter, partner revocation cache, and SSE event bus."""

    def __init__(self, url: str) -> None:
        if not url.startswith(("redis://", "rediss://")):
            raise ValueError("CACHE_URL must use redis:// or rediss://")
        self._redis = Redis.from_url(url, decode_responses=True)
        self._bucket = self._redis.register_script(_TOKEN_BUCKET)

    def client(self) -> Redis:
        """The Redis connection pool, for Redis Streams (`cg_common.streams`)."""
        return self._redis

    async def ping(self) -> None:
        """Fail fast on startup if Redis is unreachable."""
        await self._redis.ping()

    async def aclose(self) -> None:
        await self._redis.aclose()

    async def rate_limit_take(self, key: str, capacity: int, refill_per_sec: float) -> bool:
        allowed = await self._bucket(
            keys=[f"rl:{key}"], args=[capacity, refill_per_sec, time.time()]
        )
        return bool(allowed)

    async def revocation_get(self, partner_id: str) -> bool | None:
        value = await self._redis.get(f"revoked:{partner_id}")
        return None if value is None else value == "1"

    async def revocation_set(self, partner_id: str, revoked: bool) -> None:
        await self._redis.set(f"revoked:{partner_id}", "1" if revoked else "0")

    async def publish(self, channel: str, event: dict[str, Any]) -> dict[str, Any]:
        stored = {**event, "id": await self._redis.incr(f"{channel}:seq")}
        payload = json.dumps(stored, default=str)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.lpush(f"{channel}:recent", payload)
            pipe.ltrim(f"{channel}:recent", 0, RECENT_EVENTS - 1)
            pipe.publish(channel, payload)
            await pipe.execute()
        return stored

    async def recent(self, channel: str, after: int = 0) -> list[dict[str, Any]]:
        rows = await self._redis.lrange(f"{channel}:recent", 0, RECENT_EVENTS - 1)
        events = [json.loads(row) for row in reversed(rows)]
        return [event for event in events if event["id"] > after]

    async def subscribe(
        self, channel: str, ready: asyncio.Event | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield events published on the channel. `ready` is set once the subscription is
        sent, so a caller can read the replay buffer afterwards without missing events."""
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        if ready is not None:
            ready.set()
        try:
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    yield json.loads(message["data"])
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        url = get_settings().cache_url
        _cache = RedisCache(url)
    return _cache


def set_cache(cache: Cache | None) -> None:
    global _cache
    _cache = cache
