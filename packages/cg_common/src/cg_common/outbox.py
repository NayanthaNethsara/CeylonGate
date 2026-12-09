"""Transactional outbox: events are written in the same transaction as the change they describe.

A service adds an outbox row with `add_event` before it commits a change, so the event exists if
and only if the change does. The relay job publishes unpublished rows to Redis Streams and marks
them published. Delivery is at least once: if the relay publishes and then fails to commit, the
row is published again, and consumers skip events they have already handled (`ProcessedEventMixin`).
"""

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from cg_common.cache import get_cache
from cg_common.ids import new_id
from cg_common.jobs import Job
from cg_common.telemetry import current_trace_id

ENVELOPE_VERSION = 1
RELAY_INTERVAL_SECONDS = 1.0
RELAY_BATCH = 100
# Streams keep about this many entries; the outbox, not Redis, is the record of every event.
STREAM_MAXLEN = 10_000


def _utcnow() -> datetime:
    return datetime.now(UTC)


class OutboxMixin:
    """Columns of a service's `outbox` table. Each service maps it in its own schema."""

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    stream: Mapped[str] = mapped_column(String(60))
    type: Mapped[str] = mapped_column(String(60))
    subject: Mapped[str] = mapped_column(String(80))
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    trace_id: Mapped[str | None] = mapped_column(String(64), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, index=True
    )


class ProcessedEventMixin:
    """Columns of a service's `processed_events` table: one row per event a consumer handled."""

    consumer: Mapped[str] = mapped_column(String(60), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


def add_event(
    session: AsyncSession,
    model: type[OutboxMixin],
    *,
    stream: str,
    type: str,
    subject: str,
    data: dict[str, Any],
) -> OutboxMixin:
    """Record an event in the caller's transaction. It is published after the commit."""
    row = model(
        id=new_id("evt"),
        stream=stream,
        type=type,
        subject=subject,
        data=data,
        trace_id=current_trace_id(),
        created_at=_utcnow(),
    )
    session.add(row)
    return row


def envelope(row: OutboxMixin, producer: str) -> dict[str, Any]:
    return {
        "event_id": row.id,
        "type": row.type,
        "version": ENVELOPE_VERSION,
        "producer": producer,
        "occurred_at": row.created_at.isoformat(),
        "trace_id": row.trace_id,
        "subject": row.subject,
        "data": row.data,
    }


async def relay(session: AsyncSession, model: type[OutboxMixin], producer: str) -> int:
    """Publish a batch of unpublished events, oldest first. Returns how many were published."""
    rows = list(
        await session.scalars(
            select(model)
            .where(model.published_at.is_(None))
            .order_by(model.created_at, model.id)
            .limit(RELAY_BATCH)
            .with_for_update(skip_locked=True)
        )
    )
    if not rows:
        return 0
    redis = get_cache().client()
    for row in rows:
        await redis.xadd(
            row.stream,
            {"event": json.dumps(envelope(row, producer), default=str)},
            maxlen=STREAM_MAXLEN,
            approximate=True,
        )
        row.published_at = _utcnow()
    await session.commit()
    return len(rows)


def relay_job(name: str, model: type[OutboxMixin], producer: str) -> Job:
    """The job that publishes a service's outbox, once per tick across all its copies."""

    async def run(session: AsyncSession) -> None:
        while await relay(session, model, producer) == RELAY_BATCH:
            pass

    return Job(name, RELAY_INTERVAL_SECONDS, run)
