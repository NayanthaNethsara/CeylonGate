"""Sovereign agent background jobs in a process of their own: `python -m cg_sovereign.worker`."""

import asyncio

from cg_common.jobs import run_worker
from cg_common.migrations import require_current

from cg_sovereign.db import get_database
from cg_sovereign.jobs import JOBS


async def main() -> None:
    database = get_database()

    async def start() -> None:
        await database.verify_connection()
        await require_current(database, "cg_sovereign")

    await run_worker("sovereign-agent", database, JOBS, start=start, stop=database.dispose)


if __name__ == "__main__":
    asyncio.run(main())
