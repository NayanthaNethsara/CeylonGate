from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from cg_common.migrations import require_current
from cg_common.web import create_service_app, internal_only
from fastapi import FastAPI

from cg_sandboxes.db import get_database
from cg_sandboxes.mcp_servers.auth import RequireInternalToken
from cg_sandboxes.mcp_servers.railways import mcp as railways_mcp
from cg_sandboxes.mcp_servers.wildlife import mcp as wildlife_mcp
from cg_sandboxes.routers import admin, citizens, immigration, railways, wildlife
from cg_sandboxes.seed import is_seeded, reset_and_seed

railways_mcp_app = railways_mcp.http_app(path="/")
wildlife_mcp_app = wildlife_mcp.http_app(path="/")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.verify_connection()
    await require_current(database, "cg_sandboxes")
    async with database.session() as session:
        if not await is_seeded(session):
            await reset_and_seed(session)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(railways_mcp_app.lifespan(railways_mcp_app))
        await stack.enter_async_context(wildlife_mcp_app.lifespan(wildlife_mcp_app))
        yield
    await database.dispose()


# Ministry systems answer only the gateway and the sovereign agent.
CALLERS = ("gateway", "sovereign")

app = create_service_app("sandboxes", lifespan=lifespan)
for module in (railways, wildlife, immigration, citizens, admin):
    app.include_router(module.router, dependencies=[internal_only(*CALLERS)])
app.mount("/mcp/railways", RequireInternalToken(railways_mcp_app, CALLERS))
app.mount("/mcp/wildlife", RequireInternalToken(wildlife_mcp_app, CALLERS))
