"""Redis Streams consumers: each service reads the streams it needs through a consumer group.

Every copy of a service joins the same group, so each event goes to one of them. An event is
acknowledged only after its handler commits, so an event a crashed copy was holding is claimed
again by another after `RECLAIM_IDLE_MS`. An event whose handler keeps failing is moved to
`cg.dead` after `MAX_DELIVERIES` attempts.

Delivery is at least once. The handler runs in a database session, and the consumer records the
event in the service's `processed_events` table in that session, so an event delivered twice is
handled once as long as the handler's writes and that record commit together. Handlers that call
other services or commit on their own must tolerate a repeat.
"""

import asyncio
import json
import logging
import os
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ResponseError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_common.cache import get_cache
from cg_common.db import Database
from cg_common.outbox import ProcessedEventMixin

logger = logging.getLogger(__name__)

DEAD_LETTER_STREAM = "cg.dead"
MAX_DELIVERIES = 5
RECLAIM_IDLE_MS = 60_000
READ_BATCH = 20
# Must stay under the Redis client's socket timeout (5 s by default in redis-py 8).
BLOCK_MS = 2_000

Handler = Callable[[AsyncSession, dict[str, Any]], Awaitable[Callable[[], Awaitable[None]] | None]]


def consumer_name() -> str:
    return f"{socket.gethostname()}-{os.getpid()}"


@dataclass
class Consumer:
    """Handle events of `stream` as consumer group `group`."""

    group: str
    stream: str
    handler: Handler
    database: Callable[[], Database]
    processed: type[ProcessedEventMixin]
    name: str = field(default_factory=consumer_name)
    reclaim_idle_ms: int = RECLAIM_IDLE_MS

    def _redis(self) -> Redis:
        return get_cache().client()

    async def ensure_group(self) -> None:
        try:
            await self._redis().xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    async def process_once(self, block_ms: int | None = None) -> int:
        """Retry stuck events, then handle new ones. Returns how many events were handled."""
        await self.ensure_group()
        handled = await self._reclaim()
        response = await self._redis().xreadgroup(
            self.group, self.name, {self.stream: ">"}, count=READ_BATCH, block=block_ms
        )
        for _stream, messages in response or []:
            for message_id, fields in messages:
                handled += await self._handle(message_id, fields)
        return handled

    async def run_forever(self) -> None:
        try:
            while True:
                try:
                    await self.process_once(block_ms=BLOCK_MS)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("%s consumer failed; retrying", self.group)
                    await asyncio.sleep(1)
        finally:
            await self.leave()

    async def leave(self) -> None:
        """Remove this process from the group on shutdown, unless it still holds events (those
        stay pending so another copy reclaims them)."""
        try:
            held = await self._redis().xpending_range(
                self.stream, self.group, min="-", max="+", count=1, consumername=self.name
            )
            if not held:
                await self._redis().xgroup_delconsumer(self.stream, self.group, self.name)
        except Exception:
            logger.warning("%s could not leave its consumer group", self.group, exc_info=True)

    async def _reclaim(self) -> int:
        redis = self._redis()
        stuck = await redis.xpending_range(
            self.stream, self.group, min="-", max="+", count=READ_BATCH, idle=self.reclaim_idle_ms
        )
        handled = 0
        for entry in stuck:
            message_id = entry["message_id"]
            if entry["times_delivered"] >= MAX_DELIVERIES:
                await self._dead_letter(message_id)
                continue
            claimed = await redis.xclaim(
                self.stream, self.group, self.name, self.reclaim_idle_ms, [message_id]
            )
            for claimed_id, fields in claimed:
                if fields:
                    handled += await self._handle(claimed_id, fields)
        return handled

    async def _dead_letter(self, message_id: str) -> None:
        redis = self._redis()
        entries = await redis.xrange(self.stream, min=message_id, max=message_id)
        event = entries[0][1].get("event", "") if entries else ""
        await redis.xadd(
            DEAD_LETTER_STREAM,
            {"stream": self.stream, "group": self.group, "message_id": message_id, "event": event},
        )
        await redis.xack(self.stream, self.group, message_id)
        logger.error("%s moved %s to %s", self.group, message_id, DEAD_LETTER_STREAM)

    async def _handle(self, message_id: str, fields: dict[str, str]) -> int:
        try:
            event = json.loads(fields["event"])
        except (KeyError, ValueError):
            await self._dead_letter(message_id)
            return 0
        after_commit: Callable[[], Awaitable[None]] | None = None
        try:
            async with self.database().session() as session:
                done = await session.scalar(
                    select(self.processed).where(
                        self.processed.consumer == self.group,
                        self.processed.event_id == event["event_id"],
                    )
                )
                if done is None:
                    after_commit = await self.handler(session, event)
                    session.add(self.processed(consumer=self.group, event_id=event["event_id"]))
                    await session.commit()
        except Exception:
            # Left pending: retried after RECLAIM_IDLE_MS, dead-lettered after MAX_DELIVERIES.
            logger.exception("%s failed on %s (%s)", self.group, event.get("type"), message_id)
            return 0
        if after_commit is not None:
            try:
                await after_commit()
            except Exception:
                logger.warning(
                    "%s post-commit side effect failed for %s",
                    self.group,
                    message_id,
                    exc_info=True,
                )
        await self._redis().xack(self.stream, self.group, message_id)
        return 1
