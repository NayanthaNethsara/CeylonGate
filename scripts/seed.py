import argparse
import asyncio

from sqlalchemy import text


async def reset() -> None:
    from cg_gateway.db import get_database as gateway_db
    from cg_gateway.models import Base as GatewayBase
    from cg_gateway.seed import reset_and_seed as seed_gateway
    from cg_portal.db import get_database as portal_db
    from cg_portal.models import Base as PortalBase
    from cg_portal.seed import reset_and_seed as seed_portal
    from cg_sandboxes.db import get_database as sandbox_db
    from cg_sandboxes.models import Base as SandboxBase
    from cg_sandboxes.seed import reset_and_seed as seed_sandbox
    from cg_sovereign.a2a_app import task_store
    from cg_sovereign.db import get_database as sovereign_db
    from cg_sovereign.models import Base as SovereignBase

    for database, base, seed in (
        (sandbox_db(), SandboxBase, seed_sandbox),
        (gateway_db(), GatewayBase, seed_gateway),
        (portal_db(), PortalBase, seed_portal),
    ):
        await database.create_all(base)
        async with database.session() as session:
            await seed(session)
        await database.dispose()
    database = sovereign_db()
    await database.create_all(SovereignBase)
    await task_store().initialize()
    async with database.engine.begin() as connection:
        for table in reversed(SovereignBase.metadata.sorted_tables):
            await connection.execute(table.delete())
        await connection.execute(text("DELETE FROM tasks"))
    await database.dispose()
    print("Sandboxes, gateway, portal and sovereign agent reset to the demo seed.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset CeylonGate demo data")
    parser.add_argument("--reset", action="store_true", required=True)
    parser.parse_args()
    asyncio.run(reset())


if __name__ == "__main__":
    main()
