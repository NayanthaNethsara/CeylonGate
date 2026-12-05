import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from cg_common.config import get_settings
from cg_common.web import create_service_app
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from cg_sovereign.a2a_app import RPC_PATH, a2a_routes, task_store
from cg_sovereign.db import get_database
from cg_sovereign.models import Base
from cg_sovereign.routers import internal


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    await database.verify_connection()
    await database.create_all(Base)
    await task_store().initialize()
    yield
    await database.dispose()


app = create_service_app("sovereign-agent", lifespan=lifespan)
app.include_router(internal.router)
app.router.routes.extend(a2a_routes())


@app.middleware("http")
async def require_gateway(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if request.url.path.startswith(RPC_PATH):
        token = request.headers.get("x-internal-token") or ""
        if not hmac.compare_digest(token, get_settings().internal_service_token):
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "UNAUTHENTICATED", "message": "Gateway only"}},
            )
    return await call_next(request)
