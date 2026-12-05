import asyncio
import importlib
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from cg_common.config import get_settings
from cg_common.db import Database
from cg_common.migrations import context_options, require_current, upgrade
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tests.pg_test_db import TEST_DATABASE_URL, ensure_test_database, reset_schemas

PACKAGES = ["cg_sandboxes", "cg_gateway", "cg_sovereign", "cg_portal"]


async def _fresh_schema(schema: str) -> None:
    await ensure_test_database()
    database = Database(TEST_DATABASE_URL, [schema])
    await reset_schemas(database, (schema,))
    await database.dispose()


async def _differences(metadata: MetaData, schema: str) -> list[Any]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(
                lambda sync: compare_metadata(
                    MigrationContext.configure(sync, opts=context_options(metadata, schema)),
                    metadata,
                )
            )
    finally:
        await engine.dispose()


@pytest.mark.parametrize("package", PACKAGES)
def test_migrations_build_exactly_the_models(package: str, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()
    models = importlib.import_module(f"{package}.models")
    asyncio.run(_fresh_schema(models.SCHEMA))

    upgrade(package)

    differences = asyncio.run(_differences(models.Base.metadata, models.SCHEMA))
    assert differences == [], f"{package} models differ from its migrations: {differences}"


def test_service_refuses_to_start_until_migrated(monkeypatch) -> None:
    from cg_gateway.models import SCHEMA

    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()
    asyncio.run(_fresh_schema(SCHEMA))

    async def check() -> None:
        database = Database(TEST_DATABASE_URL, [SCHEMA])
        try:
            await require_current(database, "cg_gateway")
        finally:
            await database.dispose()

    with pytest.raises(RuntimeError, match="make migrate"):
        asyncio.run(check())
    upgrade("cg_gateway")
    asyncio.run(check())
