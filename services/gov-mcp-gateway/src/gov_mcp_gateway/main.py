from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Annotated

from ceylongate_core import ActorContext, TokenVerifier, get_settings
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from gov_mcp_gateway.auth import MCPAuthMiddleware, get_token_verifier, require_auth
from gov_mcp_gateway.db import close_db, init_db, open_session, seed_database
from gov_mcp_gateway.mcp_internal import internal_mcp
from gov_mcp_gateway.mcp_public import public_mcp
from gov_mcp_gateway.routes import audit_router, public_data_router

public_mcp_app = public_mcp.http_app(path="/")
internal_mcp_app = internal_mcp.http_app(path="/")


@asynccontextmanager
async def app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await init_db()
    try:
        async with open_session() as session:
            await seed_database(session)
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(public_mcp_app.lifespan(public_mcp_app))
            await stack.enter_async_context(internal_mcp_app.lifespan(internal_mcp_app))
            yield
    finally:
        await close_db()


app = FastAPI(title="CeylonGate Gov MCP Gateway", lifespan=app_lifespan)


def _resolve_verifier() -> TokenVerifier:
    override = app.dependency_overrides.get(get_token_verifier)
    if override is not None:
        return override()
    return get_token_verifier()


settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.resolved_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount(
    "/mcp/public",
    MCPAuthMiddleware(
        public_mcp_app,
        expected_audience=settings.wso2_public_audience,
        verifier_getter=_resolve_verifier,
    ),
)
app.mount(
    "/mcp/internal",
    MCPAuthMiddleware(
        internal_mcp_app,
        expected_audience=settings.wso2_internal_audience,
        verifier_getter=_resolve_verifier,
    ),
)
app.include_router(audit_router)
app.include_router(public_data_router)


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "gov-mcp-gateway"}


@app.get("/api/auth/whoami", response_model=ActorContext)
async def read_whoami(actor: Annotated[ActorContext, Depends(require_auth())]) -> ActorContext:
    return actor
