from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


def _sqlite_pragmas(connection: Any, _record: Any) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()


class Database:
    def __init__(self, url: str, schemas: Sequence[str]) -> None:
        self.url = url
        self.schemas = tuple(schemas)
        self.is_sqlite = url.startswith("sqlite")
        execution_options = (
            {"schema_translate_map": dict.fromkeys(self.schemas)} if self.is_sqlite else {}
        )
        self.engine: AsyncEngine = create_async_engine(
            url,
            pool_pre_ping=not self.is_sqlite,
            execution_options=execution_options,
            connect_args={"timeout": 30} if self.is_sqlite else {},
        )
        if self.is_sqlite:
            event.listen(self.engine.sync_engine, "connect", _sqlite_pragmas)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_all(self, base: type[DeclarativeBase]) -> None:
        async with self.engine.begin() as connection:
            if not self.is_sqlite:
                for schema in self.schemas:
                    await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
            await connection.run_sync(base.metadata.create_all)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.sessions() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()


def service_database(schema: str) -> "Database":
    from cg_common.config import get_settings

    url = get_settings().database_url
    if url.startswith("sqlite") and url.endswith(".db"):
        url = f"{url[: -len('.db')]}.{schema}.db"
    return Database(url, [schema])


def session_type(database: Callable[[], Database]) -> Any:
    async def session_dependency() -> AsyncIterator[AsyncSession]:
        async with database().session() as session:
            yield session

    return Annotated[AsyncSession, Depends(session_dependency)]
