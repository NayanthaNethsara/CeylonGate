import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Any

from fastapi import Request

from cg_common.cache import Cache, get_cache
from cg_common.telemetry import current_trace_id

logger = logging.getLogger(__name__)

EVENTS_CHANNEL = "cg.events"
# Events a listener may fall behind by before its stream is closed. The browser reconnects
# with Last-Event-ID and catches up from the replay buffer.
INBOX_LIMIT = 500
# How often a quiet stream checks whether its client has gone.
IDLE_CHECK_SECONDS = 15.0


async def publish_event(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    event = {
        "type": event_type,
        "ts": datetime.now(UTC).isoformat(),
        "trace_id": current_trace_id(),
        "data": data,
    }
    return await get_cache().publish(EVENTS_CHANNEL, event)


class _Inbox:
    """One open stream's queue. `None` in the queue means the stream must end."""

    def __init__(self) -> None:
        self.queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.closed = False

    def deliver(self, event: dict[str, Any]) -> None:
        if self.closed:
            return
        if self.queue.qsize() >= INBOX_LIMIT:
            self.close()
            return
        self.queue.put_nowait(event)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self.queue.put_nowait(None)


class _EventHub:
    """One Redis subscription per process, shared by every open event stream.

    The subscription starts with the first listener and stops with the last. If it fails,
    every open stream ends, and the clients reconnect and replay what they missed.
    """

    def __init__(self, cache: Cache) -> None:
        self.cache = cache
        self.loop = asyncio.get_running_loop()
        self.inboxes: set[_Inbox] = set()
        self.ready = asyncio.Event()
        self.task: asyncio.Task[None] | None = None

    async def _pump(self, ready: asyncio.Event) -> None:
        current = asyncio.current_task()
        try:
            async for event in self.cache.subscribe(EVENTS_CHANNEL, ready=ready):
                for inbox in list(self.inboxes):
                    inbox.deliver(event)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("event subscription ended", exc_info=True)
        finally:
            if self.task is current:
                for inbox in list(self.inboxes):
                    inbox.close()
            ready.set()

    @asynccontextmanager
    async def listen(self) -> AsyncIterator[_Inbox]:
        inbox = _Inbox()
        self.inboxes.add(inbox)
        try:
            if self.task is None or self.task.done():
                self.ready = asyncio.Event()
                self.task = asyncio.create_task(self._pump(self.ready), name="event-hub")
            await self.ready.wait()
            yield inbox
        finally:
            self.inboxes.discard(inbox)
            if not self.inboxes and self.task is not None:
                task, self.task = self.task, None
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    def listeners(self) -> int:
        return len(self.inboxes)


_hub: _EventHub | None = None


def event_hub() -> _EventHub:
    """The process's hub, rebuilt when the cache or event loop changes (as in tests)."""
    global _hub
    cache = get_cache()
    if _hub is None or _hub.cache is not cache or _hub.loop is not asyncio.get_running_loop():
        _hub = _EventHub(cache)
    return _hub


async def event_stream(
    request: Request, last_event_id: str | None, visible: Callable[[dict[str, Any]], bool]
) -> AsyncIterator[dict[str, str]]:
    cache = get_cache()
    after = int(last_event_id) if last_event_id and last_event_id.isdigit() else None
    async with event_hub().listen() as inbox:
        if after is not None:
            for event in await cache.recent(EVENTS_CHANNEL, after):
                after = event["id"]
                if visible(event):
                    yield _sse(event)
        while not await request.is_disconnected():
            try:
                event = await asyncio.wait_for(inbox.queue.get(), IDLE_CHECK_SECONDS)
            except TimeoutError:
                continue
            if event is None:
                return
            if after is not None and event["id"] <= after:
                continue
            if visible(event):
                yield _sse(event)


def _sse(event: dict[str, Any]) -> dict[str, str]:
    return {"id": str(event["id"]), "event": event["type"], "data": json.dumps(event, default=str)}
