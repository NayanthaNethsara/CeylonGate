import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Annotated

from ceylongate_core import (
    AgentTurnResult,
    AuthError,
    ProtocolTraceStep,
    TokenVerifier,
    format_exception_detail,
    get_settings,
)
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from agent_b2b.concierge_agent import (
    build_concierge_agent,
    close_session_service,
    run_concierge_turn,
)

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)
ConciergeTurnRunner = Callable[..., Awaitable[AgentTurnResult | str]]


class ConciergeChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    user_id: str | None = None


class ConciergeChatResponse(BaseModel):
    reply: str
    session_id: str
    user_id: str
    tool_trace: list[ProtocolTraceStep] = Field(default_factory=list)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    return TokenVerifier.from_settings(get_settings())


@asynccontextmanager
async def app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await close_session_service()


app = FastAPI(title="CeylonGate B2B Concierge Agent", lifespan=app_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().resolved_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_concierge_runner() -> ConciergeTurnRunner:
    return run_concierge_turn


@app.get("/health")
async def read_health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "agent-b2b",
        "llm_provider": settings.b2b_llm_provider,
        "llm_model": settings.b2b_llm_model,
    }


def _unpack_turn_result(result: AgentTurnResult | str) -> AgentTurnResult:
    if isinstance(result, str):
        return AgentTurnResult(reply=result)
    return result


@app.post("/api/concierge/chat", response_model=ConciergeChatResponse)
async def chat_with_concierge(
    payload: ConciergeChatRequest,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
    runner: Annotated[ConciergeTurnRunner, Depends(get_concierge_runner)],
) -> ConciergeChatResponse:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail="Missing bearer token. Grant scoped consent first.",
        )

    try:
        actor = await verifier.verify(
            credentials.credentials,
            expected_audience=get_settings().wso2_public_audience,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    session_id = payload.session_id or f"b2b-{uuid.uuid4().hex[:12]}"
    try:
        agent = build_concierge_agent(bearer_token=credentials.credentials)
        turn = _unpack_turn_result(
            await runner(
                agent,
                user_id=actor.subject,
                session_id=session_id,
                message=payload.message,
            )
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Concierge turn failed")
        raise HTTPException(status_code=502, detail=format_exception_detail(exc)) from exc

    return ConciergeChatResponse(
        reply=turn.reply,
        session_id=session_id,
        user_id=actor.subject,
        tool_trace=turn.tool_trace,
    )
