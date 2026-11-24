import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from ceylongate_core import (
    AgentTurnResult,
    ProtocolTraceStep,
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
    user_id: str = "guest-demo"


class ConciergeChatResponse(BaseModel):
    reply: str
    session_id: str
    user_id: str
    tool_trace: list[ProtocolTraceStep] = Field(default_factory=list)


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
    runner: Annotated[ConciergeTurnRunner, Depends(get_concierge_runner)],
) -> ConciergeChatResponse:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail="Missing bearer token. Grant scoped consent first.",
        )

    session_id = payload.session_id or f"b2b-{uuid.uuid4().hex[:12]}"
    try:
        agent = build_concierge_agent(bearer_token=credentials.credentials)
        turn = _unpack_turn_result(
            await runner(
                agent,
                user_id=payload.user_id,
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
        user_id=payload.user_id,
        tool_trace=turn.tool_trace,
    )
