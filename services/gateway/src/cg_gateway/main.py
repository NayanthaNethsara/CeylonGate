import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager, suppress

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
from cg_gateway.services.webhooks import process_due_webhook_retries

mcp_app = mcp.http_app(path="/")
logger = logging.getLogger(__name__)
WEBHOOK_RETRY_INTERVAL_SECONDS = 15


async def _webhook_retry_loop() -> None:
    database = get_database()
    while True:
        await asyncio.sleep(WEBHOOK_RETRY_INTERVAL_SECONDS)
        try:
            async with database.session() as session:
                await process_due_webhook_retries(session)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Webhook retry loop error: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.create_all(Base)
    async with database.session() as session:
        if not await is_seeded(session):
            await reset_and_seed(session)
    retry_task = asyncio.create_task(_webhook_retry_loop())
    try:
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(mcp_app.lifespan(mcp_app))
            yield
    finally:
        retry_task.cancel()
        with suppress(asyncio.CancelledError):
            await retry_task
        await database.dispose()


app = create_service_app("gateway", lifespan=lifespan)
for module in (consents, partner_portal, internal, events, wellknown, local_oauth, a2a_proxy):
    app.include_router(module.router)
app.mount("/mcp", RequireAgentToken(mcp_app))
