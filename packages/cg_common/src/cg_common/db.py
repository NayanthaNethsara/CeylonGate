from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Database:
    """Async PostgreSQL engine and session factory scoped to service schemas."""

    def __init__(self, url: str, schemas: Sequence[str]) -> None:
        if not url.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "DATABASE_URL must use postgresql+asyncpg:// (SQLite is not supported)"
            )
        self.url = url
        self.schemas = tuple(schemas)
        self.engine: AsyncEngine = create_async_engine(
            url,
            pool_pre_ping=True,
            connect_args={"server_settings": {"search_path": ",".join((*self.schemas, "public"))}},
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def verify_connection(self) -> None:
        """Fail fast on startup if PostgreSQL is unreachable."""
        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def create_all(self, base: type[DeclarativeBase]) -> None:
        """Create service schemas and tables if they do not exist."""
        async with self.engine.begin() as connection:
            for schema in self.schemas:
                await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
            await connection.run_sync(base.metadata.create_all)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.sessions() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()


def service_database(schema: str) -> Database:
    """Create the Database instance for a microservice schema."""
    from cg_common.config import get_settings

    return Database(get_settings().database_url, [schema])


def session_type(database: Callable[[], Database]) -> Any:
    async def session_dependency() -> AsyncIterator[AsyncSession]:
        async with database().session() as session:
            yield session

    return Annotated[AsyncSession, Depends(session_dependency)]
