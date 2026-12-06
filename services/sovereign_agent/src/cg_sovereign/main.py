import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from cg_common.errors import CGError
from cg_common.internal import caller_for
from cg_common.migrations import require_current
from cg_common.web import create_service_app
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from cg_sovereign.a2a_app import RPC_PATH, a2a_routes
from cg_sovereign.cases import fill_missing_briefs
from cg_sovereign.db import get_database
from cg_sovereign.routers import internal

logger = logging.getLogger(__name__)
BRIEF_INTERVAL_SECONDS = 60


async def _fill_briefs_forever() -> None:
    while True:
        await asyncio.sleep(BRIEF_INTERVAL_SECONDS)
        try:
            async with get_database().session() as session:
                await fill_missing_briefs(session)
        except CGError as error:
            logger.warning("brief job skipped: %s", error.message)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.verify_connection()
    await require_current(database, "cg_sovereign")
    job = asyncio.create_task(_fill_briefs_forever())
    yield
    job.cancel()
    with suppress(asyncio.CancelledError):
        await job
    await database.dispose()


app = create_service_app(
    "sovereign-agent",
    lifespan=lifespan,
    ready={"database": lambda: get_database().verify_connection()},
)
app.include_router(internal.router)
app.router.routes.extend(a2a_routes())


@app.middleware("http")
async def require_gateway(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if request.url.path.startswith(RPC_PATH):
        if caller_for(request.headers.get("x-internal-token")) != "gateway":
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "UNAUTHENTICATED", "message": "Gateway only"}},
            )
    return await call_next(request)
