import asyncio
from collections.abc import AsyncIterator

import pytest
from cg_common.db import Database
from cg_common.jobs import Job, lock_key, run_once
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.pg_test_db import TEST_DATABASE_URL, ensure_test_database


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    await ensure_test_database()
    db = Database(TEST_DATABASE_URL, ["public"])
    yield db
    await db.dispose()


def counting_job(name: str, runs: list[str], delay: float = 0.0) -> Job:
    async def run(_session: AsyncSession) -> None:
        runs.append(name)
        await asyncio.sleep(delay)

    return Job(name, 60, run)


async def test_a_free_job_runs(database: Database) -> None:
    runs: list[str] = []
    assert await run_once(database, counting_job("test.free", runs)) is True
    assert runs == ["test.free"]


async def test_a_job_another_process_holds_is_skipped(database: Database) -> None:
    runs: list[str] = []
    key = lock_key("test.held")
    async with database.engine.connect() as other_process:
        await other_process.execute(text("SELECT pg_advisory_lock(:key)"), {"key": key})
        assert await run_once(database, counting_job("test.held", runs)) is False
        await other_process.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
    assert runs == []
    assert await run_once(database, counting_job("test.held", runs)) is True


async def test_two_copies_ticking_together_run_the_job_once(database: Database) -> None:
    runs: list[str] = []
    job = counting_job("test.race", runs, delay=0.3)
    results = await asyncio.gather(run_once(database, job), run_once(database, job))
    assert sorted(results) == [False, True]
    assert runs == ["test.race"]


async def test_a_failing_tick_releases_the_lock(database: Database) -> None:
    async def fail(_session: AsyncSession) -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await run_once(database, Job("test.fail", 60, fail))
    runs: list[str] = []
    assert await run_once(database, counting_job("test.fail", runs)) is True


def test_every_service_job_has_its_own_lock() -> None:
    from cg_gateway.jobs import JOBS as GATEWAY_JOBS
    from cg_portal.jobs import JOBS as PORTAL_JOBS
    from cg_sovereign.jobs import JOBS as SOVEREIGN_JOBS

    names = [job.name for job in (*GATEWAY_JOBS, *PORTAL_JOBS, *SOVEREIGN_JOBS)]
    assert len(set(names)) == len(names)
    assert len({lock_key(name) for name in names}) == len(names)
