from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated

from cg_common.config import get_settings
from cg_common.db import Database
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import SCHEMA


@lru_cache
def get_database() -> Database:
    return Database(get_settings().database_url, [SCHEMA])


async def session_dependency() -> AsyncIterator[AsyncSession]:
    async with get_database().session() as session:
        yield session


Session = Annotated[AsyncSession, Depends(session_dependency)]
