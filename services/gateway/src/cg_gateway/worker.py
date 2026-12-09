"""Gateway background jobs in a process of their own: `python -m cg_gateway.worker`."""

import asyncio

from cg_common.cache import get_cache
from cg_common.jobs import run_worker
from cg_common.migrations import require_current

from cg_gateway.db import get_database
from cg_gateway.jobs import JOBS, consumers


async def main() -> None:
    database = get_database()
    cache = get_cache()

    async def start() -> None:
        await database.verify_connection()
        await cache.ping()
        await require_current(database, "cg_gateway")

    async def stop() -> None:
        await cache.aclose()
        await database.dispose()

    await run_worker("gateway", database, JOBS, consumers(), start=start, stop=stop)


if __name__ == "__main__":
    asyncio.run(main())
