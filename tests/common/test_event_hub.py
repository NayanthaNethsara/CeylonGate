import asyncio
from collections.abc import AsyncIterator

import pytest
from cg_common import events
from cg_common.cache import RedisCache, set_cache
from cg_common.events import EVENTS_CHANNEL, event_hub, event_stream, publish_event

from tests.pg_test_db import flush_test_redis


@pytest.fixture
async def cache() -> AsyncIterator[RedisCache]:
    redis_cache = await flush_test_redis()
    set_cache(redis_cache)
    yield redis_cache
    set_cache(None)
    await redis_cache.aclose()


async def subscribers(cache: RedisCache) -> int:
    counts = await cache._redis.pubsub_numsub(EVENTS_CHANNEL)
    return int(counts[0][1])


class OpenRequest:
    async def is_disconnected(self) -> bool:
        return False


async def test_open_streams_share_one_redis_subscription(cache: RedisCache) -> None:
    hub = event_hub()
    # PUBSUB NUMSUB counts the whole Redis server, so a gateway running on it is already there.
    before = await subscribers(cache)
    async with hub.listen() as first, hub.listen() as second:
        assert await subscribers(cache) == before + 1
        await publish_event("state.changed", {"block": "yala-b5"})
        got = await asyncio.wait_for(asyncio.gather(first.queue.get(), second.queue.get()), 2)
        assert [event["data"] for event in got] == [{"block": "yala-b5"}] * 2
    await asyncio.sleep(0.05)
    assert await subscribers(cache) == before
    assert hub.listeners() == 0


async def test_a_stream_replays_what_it_missed_then_goes_live(cache: RedisCache) -> None:
    missed = await publish_event("state.changed", {"n": 1})
    await publish_event("state.changed", {"n": 2})
    stream = event_stream(OpenRequest(), str(missed["id"] - 1), lambda _event: True)
    first = await asyncio.wait_for(anext(stream), 2)
    second = await asyncio.wait_for(anext(stream), 2)
    live = asyncio.ensure_future(anext(stream))
    await asyncio.sleep(0.05)
    await publish_event("state.changed", {"n": 3})
    third = await asyncio.wait_for(live, 2)
    assert [item["id"] for item in (first, second, third)] == [
        str(missed["id"]),
        str(missed["id"] + 1),
        str(missed["id"] + 2),
    ]
    await stream.aclose()


async def test_a_listener_that_falls_too_far_behind_is_closed(monkeypatch) -> None:
    monkeypatch.setattr(events, "INBOX_LIMIT", 2)
    inbox = events._Inbox()
    for n in range(3):
        inbox.deliver({"id": n})
    assert inbox.closed
    queued = [inbox.queue.get_nowait() for _ in range(inbox.queue.qsize())]
    assert queued == [{"id": 0}, {"id": 1}, None]
