from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from cg_common.web import create_service_app
from fastapi import FastAPI

from cg_gateway.db import get_database
from cg_gateway.mcp_auth import RequireAgentToken
from cg_gateway.mcp_server import mcp
from cg_gateway.models import Base
from cg_gateway.routers import (
    a2a_proxy,
    consents,
    events,
    internal,
    local_oauth,
    partner_portal,
    wellknown,
)
from cg_gateway.seed import is_seeded, reset_and_seed

mcp_app = mcp.http_app(path="/")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.create_all(Base)
    async with database.session() as session:
        if not await is_seeded(session):
            await reset_and_seed(session)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(mcp_app.lifespan(mcp_app))
        yield
    await database.dispose()


app = create_service_app("gateway", lifespan=lifespan)
for module in (consents, partner_portal, internal, events, wellknown, local_oauth, a2a_proxy):
    app.include_router(module.router)
app.mount("/mcp", RequireAgentToken(mcp_app))
