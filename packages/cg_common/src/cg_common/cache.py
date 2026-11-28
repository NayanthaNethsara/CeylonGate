import asyncio
import json
import logging
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from typing import Any, Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError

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


logger = logging.getLogger(__name__)
RECENT_EVENTS = 100


class Cache(Protocol):
    async def rate_limit_take(self, key: str, capacity: int, refill_per_sec: float) -> bool: ...
    async def revocation_get(self, partner_id: str) -> bool | None: ...
    async def revocation_set(self, partner_id: str, revoked: bool) -> None: ...
    async def publish(self, channel: str, event: dict[str, Any]) -> dict[str, Any]: ...
    async def recent(self, channel: str, after: int = 0) -> list[dict[str, Any]]: ...
    def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]: ...


class RedisCache:
    def __init__(self, url: str) -> None:
        self._redis = Redis.from_url(url, decode_responses=True)
        self._bucket = self._redis.register_script(_TOKEN_BUCKET)
        self._fallback = MemoryCache()

    async def rate_limit_take(self, key: str, capacity: int, refill_per_sec: float) -> bool:
        try:
            allowed = await self._bucket(
                keys=[f"rl:{key}"], args=[capacity, refill_per_sec, time.time()]
            )
        except RedisError as error:
            logger.warning("cache down, local rate limit used: %s", error)
            return await self._fallback.rate_limit_take(key, capacity, refill_per_sec)
        return bool(allowed)

    async def revocation_get(self, partner_id: str) -> bool | None:
        try:
            value = await self._redis.get(f"revoked:{partner_id}")
        except RedisError as error:
            logger.warning("cache down, revocation read from the database: %s", error)
            return None
        return None if value is None else value == "1"

    async def revocation_set(self, partner_id: str, revoked: bool) -> None:
        try:
            await self._redis.set(f"revoked:{partner_id}", "1" if revoked else "0")
        except RedisError as error:
            logger.warning("cache down, revocation kept in the database only: %s", error)

    async def publish(self, channel: str, event: dict[str, Any]) -> dict[str, Any]:
        try:
            stored = {**event, "id": await self._redis.incr(f"{channel}:seq")}
            payload = json.dumps(stored, default=str)
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.lpush(f"{channel}:recent", payload)
                pipe.ltrim(f"{channel}:recent", 0, RECENT_EVENTS - 1)
                pipe.publish(channel, payload)
                await pipe.execute()
        except RedisError as error:
            logger.warning("cache down, event %s kept locally: %s", event.get("type"), error)
            return await self._fallback.publish(channel, event)
        return stored

    async def recent(self, channel: str, after: int = 0) -> list[dict[str, Any]]:
        try:
            rows = await self._redis.lrange(f"{channel}:recent", 0, RECENT_EVENTS - 1)
        except RedisError as error:
            logger.warning("cache down, no event replay: %s", error)
            return await self._fallback.recent(channel, after)
        events = [json.loads(row) for row in reversed(rows)]
        return [event for event in events if event["id"] > after]

    async def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]:
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    yield json.loads(message["data"])
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()


class MemoryCache:
    def __init__(self) -> None:
        self._buckets: dict[str, tuple[float, float]] = {}
        self._revoked: dict[str, bool] = {}
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._recent: dict[str, deque[dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=RECENT_EVENTS)
        )
        self._seq: dict[str, int] = defaultdict(int)

    async def rate_limit_take(self, key: str, capacity: int, refill_per_sec: float) -> bool:
        now = time.monotonic()
        tokens, ts = self._buckets.get(key, (float(capacity), now))
        tokens = min(float(capacity), tokens + (now - ts) * refill_per_sec)
        allowed = tokens >= 1
        self._buckets[key] = (tokens - 1 if allowed else tokens, now)
        return allowed

    async def revocation_get(self, partner_id: str) -> bool | None:
        return self._revoked.get(partner_id)

    async def revocation_set(self, partner_id: str, revoked: bool) -> None:
        self._revoked[partner_id] = revoked

    async def publish(self, channel: str, event: dict[str, Any]) -> dict[str, Any]:
        self._seq[channel] += 1
        stored = {**event, "id": self._seq[channel]}
        self._recent[channel].append(stored)
        for queue in list(self._subscribers[channel]):
            queue.put_nowait(stored)
        return stored

    async def recent(self, channel: str, after: int = 0) -> list[dict[str, Any]]:
        return [event for event in self._recent[channel] if event["id"] > after]

    async def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers[channel].add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers[channel].discard(queue)


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        url = get_settings().cache_url
        _cache = RedisCache(url) if url else MemoryCache()
    return _cache


def set_cache(cache: Cache) -> None:
    global _cache
    _cache = cache
