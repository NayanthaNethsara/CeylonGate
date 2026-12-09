"""Sovereign agent background jobs in a process of their own: `python -m cg_sovereign.worker`."""

import asyncio

from cg_common.cache import get_cache
from cg_common.jobs import run_worker
from cg_common.migrations import require_current

from cg_sovereign.db import get_database
from cg_sovereign.jobs import JOBS, consumers


async def main() -> None:
    database = get_database()
    cache = get_cache()

    async def start() -> None:
        await database.verify_connection()
        await cache.ping()
        await require_current(database, "cg_sovereign")

    async def stop() -> None:
        await cache.aclose()
        await database.dispose()

    await run_worker("sovereign-agent", database, JOBS, consumers(), start=start, stop=stop)


if __name__ == "__main__":
    asyncio.run(main())
