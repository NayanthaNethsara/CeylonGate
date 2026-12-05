import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager, suppress

from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.migrations import require_current
from cg_common.web import create_service_app
from fastapi import FastAPI

from cg_gateway.db import get_database
from cg_gateway.mcp_auth import RequireAgentToken, RequireOfficer
from cg_gateway.mcp_server import mcp
from cg_gateway.officer_mcp import mcp as officer_mcp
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
from cg_gateway.services.webhooks import run_webhook_retry_loop

mcp_app = mcp.http_app(path="/")
# Stateless JSON so the portal can forward each officer request as one plain HTTP call.
officer_mcp_app = officer_mcp.http_app(path="/", stateless_http=True, json_response=True)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    cache = get_cache()
    await database.verify_connection()
    await cache.ping()
    await require_current(database, "cg_gateway")
    async with database.session() as session:
        if get_settings().app_env == "development" and not await is_seeded(session):
            await reset_and_seed(session)
    retry_task = asyncio.create_task(run_webhook_retry_loop(database))
    try:
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(mcp_app.lifespan(mcp_app))
            await stack.enter_async_context(officer_mcp_app.lifespan(officer_mcp_app))
            yield
    finally:
        retry_task.cancel()
        with suppress(asyncio.CancelledError):
            await retry_task
        await cache.aclose()
        await database.dispose()


app = create_service_app(
    "gateway",
    lifespan=lifespan,
    ready={
        "database": lambda: get_database().verify_connection(),
        "cache": lambda: get_cache().ping(),
    },
)
for module in (consents, partner_portal, internal, events, wellknown, local_oauth, a2a_proxy):
    app.include_router(module.router)
app.mount("/mcp", RequireAgentToken(mcp_app))
app.mount("/internal/mcp", RequireOfficer(officer_mcp_app))
