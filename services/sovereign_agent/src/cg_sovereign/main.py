from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.internal import caller_for
from cg_common.jobs import start_jobs, stop_jobs
from cg_common.migrations import require_current
from cg_common.web import create_service_app
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from cg_sovereign.a2a_app import RPC_PATH, a2a_routes
from cg_sovereign.db import get_database
from cg_sovereign.jobs import JOBS, consumers
from cg_sovereign.routers import internal


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    cache = get_cache()
    await database.verify_connection()
    await require_current(database, "cg_sovereign")
    jobs = start_jobs(database, JOBS, consumers()) if get_settings().run_workers else []
    yield
    await stop_jobs(jobs)
    await cache.aclose()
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
