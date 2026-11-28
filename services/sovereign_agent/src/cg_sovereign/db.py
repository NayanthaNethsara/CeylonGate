from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated

from cg_common.db import Database, service_database
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import SCHEMA


@lru_cache
def get_database() -> Database:
    return service_database(SCHEMA)


async def session_dependency() -> AsyncIterator[AsyncSession]:
    async with get_database().session() as session:
        yield session


Session = Annotated[AsyncSession, Depends(session_dependency)]
