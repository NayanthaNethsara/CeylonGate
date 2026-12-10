import argparse
import asyncio
from functools import partial

from cg_common.migrations import upgrade

PACKAGES = ("cg_sandboxes", "cg_gateway", "cg_sovereign", "cg_portal")


async def reset() -> None:
    from cg_common.cache import get_cache
    from cg_gateway.db import get_database as gateway_db
    from cg_gateway.seed import reset_and_seed as seed_gateway
    from cg_portal.db import get_database as portal_db
    from cg_portal.seed import reset_and_seed as seed_portal
    from cg_sandboxes.db import get_database as sandbox_db
    from cg_sandboxes.seed import reset_and_seed as seed_sandbox
    from cg_sovereign.db import get_database as sovereign_db
    from cg_sovereign.models import Base as SovereignBase

    # Rate limits, the public event feed and stream groups still point at the old rows.
    await get_cache().client().flushdb()
    for database, seed in (
        (sandbox_db(), seed_sandbox),
        (gateway_db(), seed_gateway),
        (portal_db(), partial(seed_portal, demo_history=True)),
    ):
        async with database.session() as session:
            await seed(session)
        await database.dispose()
    database = sovereign_db()
    async with database.engine.begin() as connection:
        for table in reversed(SovereignBase.metadata.sorted_tables):
            await connection.execute(table.delete())
    await database.dispose()
    await get_cache().aclose()
    print("Sandboxes, gateway, portal and sovereign agent reset to the demo seed.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate and reset CeylonGate demo data")
    parser.add_argument("--reset", action="store_true", required=True)
    parser.parse_args()
    for package in PACKAGES:
        upgrade(package)
    asyncio.run(reset())


if __name__ == "__main__":
    main()
