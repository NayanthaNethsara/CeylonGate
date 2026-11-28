import asyncio
import json
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any

from fastapi import Request

from cg_common.cache import get_cache
from cg_common.telemetry import current_trace_id

EVENTS_CHANNEL = "cg.events"


async def publish_event(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    event = {
        "type": event_type,
        "ts": datetime.now(UTC).isoformat(),
        "trace_id": current_trace_id(),
        "data": data,
    }
    return await get_cache().publish(EVENTS_CHANNEL, event)


async def event_stream(
    request: Request, last_event_id: str | None, visible: Callable[[dict[str, Any]], bool]
) -> AsyncIterator[dict[str, str]]:
    cache = get_cache()
    live = cache.subscribe(EVENTS_CHANNEL)
    pending = asyncio.ensure_future(anext(live))
    await asyncio.sleep(0)
    after = int(last_event_id) if last_event_id and last_event_id.isdigit() else None
    try:
        if after is not None:
            for event in await cache.recent(EVENTS_CHANNEL, after):
                after = event["id"]
                if visible(event):
                    yield _sse(event)
        while not await request.is_disconnected():
            event = await pending
            pending = asyncio.ensure_future(anext(live))
            if after is not None and event["id"] <= after:
                continue
            if visible(event):
                yield _sse(event)
    finally:
        pending.cancel()
        await live.aclose()


def _sse(event: dict[str, Any]) -> dict[str, str]:
    return {"id": str(event["id"]), "event": event["type"], "data": json.dumps(event, default=str)}
