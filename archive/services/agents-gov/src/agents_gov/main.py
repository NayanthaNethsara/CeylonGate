from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from ceylongate_core import ActorContext, TokenVerifier, get_settings
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agents_gov.agents import create_immigration_a2a_app
from agents_gov.auth import A2AAuthMiddleware, get_token_verifier, require_auth
from agents_gov.routes import agents_router
from agents_gov.runner import close_session_service

immigration_a2a_app = create_immigration_a2a_app()


@asynccontextmanager
async def app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    try:
        async with immigration_a2a_app.router.lifespan_context(immigration_a2a_app):
            yield
    finally:
        await close_session_service()


app = FastAPI(title="CeylonGate Sovereign Gov Agents", lifespan=app_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().resolved_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve_verifier() -> TokenVerifier:
    override = app.dependency_overrides.get(get_token_verifier)
    if override is not None:
        return override()
    return get_token_verifier()


app.include_router(agents_router)


@app.get("/health")
async def read_health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "agents-gov",
        "llm_provider": settings.gov_llm_provider,
        "llm_model": settings.gov_llm_model,
    }


@app.get("/api/auth/whoami", response_model=ActorContext)
async def read_whoami(actor: Annotated[ActorContext, Depends(require_auth())]) -> ActorContext:
    return actor


app.mount(
    "/",
    A2AAuthMiddleware(
        immigration_a2a_app,
        expected_audience=get_settings().wso2_public_audience,
        verifier_getter=_resolve_verifier,
    ),
)
