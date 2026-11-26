from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from cg_common.web import create_service_app
from fastapi import FastAPI

from cg_sandboxes.db import get_database
from cg_sandboxes.models import Base
from cg_sandboxes.routers import admin, citizens, immigration, railways, wildlife
from cg_sandboxes.seed import is_seeded, reset_and_seed


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.create_all(Base)
    async with database.session() as session:
        if not await is_seeded(session):
            await reset_and_seed(session)
    yield
    await database.dispose()


app = create_service_app("sandboxes", lifespan=lifespan)
for module in (railways, wildlife, immigration, citizens, admin):
    app.include_router(module.router)
