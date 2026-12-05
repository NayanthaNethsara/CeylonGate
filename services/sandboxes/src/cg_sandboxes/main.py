from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from cg_common.migrations import require_current
from cg_common.web import create_service_app, internal_only
from fastapi import FastAPI

from cg_sandboxes.db import get_database
from cg_sandboxes.routers import admin, citizens, immigration, railways, wildlife
from cg_sandboxes.seed import is_seeded, reset_and_seed


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.verify_connection()
    await require_current(database, "cg_sandboxes")
    async with database.session() as session:
        if not await is_seeded(session):
            await reset_and_seed(session)
    yield
    await database.dispose()


# Only the gateway talks to ministry systems.
CALLERS = ("gateway",)

app = create_service_app(
    "sandboxes", lifespan=lifespan, ready={"database": lambda: get_database().verify_connection()}
)
for module in (railways, wildlife, immigration, citizens, admin):
    app.include_router(module.router, dependencies=[internal_only(*CALLERS)])
