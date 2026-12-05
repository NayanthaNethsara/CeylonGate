"""Alembic runner shared by every service.

Each service keeps its history in `<package>/migrations` and its version table in its own
schema. Run with `python -m cg_common.migrations <package> [<package> ...]`.
"""

import asyncio
import sys
from typing import Any

from alembic import command, context
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import MetaData, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from cg_common.config import get_settings
from cg_common.db import Database


def alembic_config(package: str) -> Config:
    config = Config()
    config.set_main_option("script_location", f"{package}:migrations")
    return config


def upgrade(package: str) -> None:
    command.upgrade(alembic_config(package), "head")


def new_revision(package: str, message: str) -> None:
    """Autogenerate the next numbered revision by comparing the models with a migrated database."""
    config = alembic_config(package)
    head = ScriptDirectory.from_config(config).get_current_head()
    rev_id = f"{int(head) + 1:04d}" if head and head.isdigit() else "0001"
    command.revision(config, message=message, autogenerate=True, rev_id=rev_id)


def context_options(metadata: MetaData, schema: str) -> dict[str, Any]:
    def own_schema_only(name: str | None, type_: str, _parents: dict[str, str | None]) -> bool:
        return type_ != "schema" or name == schema

    return {
        "target_metadata": metadata,
        "version_table_schema": schema,
        "include_schemas": True,
        "include_name": own_schema_only,
        "compare_type": True,
    }


def run_migrations(metadata: MetaData, schema: str) -> None:
    """Entry point for a service's `migrations/env.py`."""
    url = get_settings().database_url
    if context.is_offline_mode():
        context.configure(url=url, literal_binds=True, **context_options(metadata, schema))
        with context.begin_transaction():
            context.run_migrations()
        return
    asyncio.run(_run_online(url, metadata, schema))


async def _run_online(url: str, metadata: MetaData, schema: str) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
            await connection.run_sync(_run_sync, metadata, schema)
    finally:
        await engine.dispose()


def _run_sync(connection: Connection, metadata: MetaData, schema: str) -> None:
    context.configure(connection=connection, **context_options(metadata, schema))
    with context.begin_transaction():
        context.run_migrations()


async def require_current(database: Database, package: str) -> None:
    """Refuse to start when the database is not at the latest migration."""
    schema = database.schemas[0]
    head = ScriptDirectory.from_config(alembic_config(package)).get_current_head()

    def current_revision(connection: Connection) -> str | None:
        options = {"version_table_schema": schema}
        return MigrationContext.configure(connection, opts=options).get_current_revision()

    async with database.engine.connect() as connection:
        current = await connection.run_sync(current_revision)
    if current != head:
        raise RuntimeError(
            f"Schema {schema} is at revision {current}, this build expects {head}. "
            "Run `make migrate` (or the service's migrate job) first."
        )


def main(packages: list[str]) -> None:
    if not packages:
        raise SystemExit("Usage: python -m cg_common.migrations <package> [<package> ...]")
    for package in packages:
        upgrade(package)
        print(f"{package}: at head")


if __name__ == "__main__":
    main(sys.argv[1:])
