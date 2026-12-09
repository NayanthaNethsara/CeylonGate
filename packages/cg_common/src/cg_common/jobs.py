"""Background jobs that run once per tick across every copy of a service.

Each job runs on an interval. Before a tick, the runner takes a PostgreSQL advisory lock named
after the job on a connection of its own, so when several API or worker processes run the same
job only one of them works per tick and the others skip it. The lock is a session lock, so jobs
may commit as often as they need while it is held, and it is released when the tick ends or the
process dies.
"""

import asyncio
import hashlib
import logging
import signal
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cg_common.db import Database

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
    name: str
    interval_seconds: float
    run: Callable[[AsyncSession], Awaitable[Any]]


def lock_key(name: str) -> int:
    """Stable signed 64-bit advisory lock key for a job name."""
    digest = hashlib.sha256(f"cg.job:{name}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


async def run_once(database: Database, job: Job) -> bool:
    """Run one tick of the job if no other process holds its lock. Returns whether it ran."""
    key = lock_key(job.name)
    async with database.engine.connect() as raw_conn:
        lock_connection = await raw_conn.execution_options(isolation_level="AUTOCOMMIT")
        locked = await lock_connection.scalar(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
        )
        if not locked:
            return False
        try:
            async with database.session() as session:
                await job.run(session)
            return True
        finally:
            try:
                await lock_connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
            except Exception:
                # A lock that cannot be released must not go back to the pool still held.
                await lock_connection.invalidate()
                raise


async def run_forever(database: Database, job: Job) -> None:
    """Run the job every interval until cancelled. A failing tick is logged, not fatal."""
    while True:
        await asyncio.sleep(job.interval_seconds)
        try:
            await run_once(database, job)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("%s job failed", job.name)


class LongRunning(Protocol):
    """A background loop with no interval of its own, such as a stream consumer."""

    group: str

    async def run_forever(self) -> None: ...


def start_jobs(
    database: Database, jobs: Sequence[Job], consumers: Sequence[LongRunning] = ()
) -> list[asyncio.Task[None]]:
    tasks = [
        asyncio.create_task(run_forever(database, job), name=f"job:{job.name}") for job in jobs
    ]
    tasks += [
        asyncio.create_task(consumer.run_forever(), name=f"consumer:{consumer.group}")
        for consumer in consumers
    ]
    return tasks


async def stop_jobs(tasks: Sequence[asyncio.Task[None]]) -> None:
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


async def run_worker(
    service: str,
    database: Database,
    jobs: Sequence[Job],
    consumers: Sequence[LongRunning] = (),
    *,
    start: Callable[[], Awaitable[None]] | None = None,
    stop: Callable[[], Awaitable[None]] | None = None,
) -> None:
    """Run a service's jobs in a process of its own until SIGTERM or SIGINT."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if start is not None:
        await start()
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stopping.set)
    tasks = start_jobs(database, jobs, consumers)
    names = [job.name for job in jobs] + [consumer.group for consumer in consumers]
    logger.info("%s worker running: %s", service, ", ".join(names))
    try:
        await stopping.wait()
    finally:
        await stop_jobs(tasks)
        if stop is not None:
            await stop()
        logger.info("%s worker stopped", service)
