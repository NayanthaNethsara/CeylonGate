import base64
import binascii
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from ceylongate_core import (
    ActorContext,
    AgentTurnResult,
    ProtocolTraceStep,
    format_exception_detail,
    get_settings,
)
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from agents_gov.agents import build_citizen_agent, build_officer_agent
from agents_gov.auth import bearer_scheme, require_auth
from agents_gov.runner import run_agent_turn

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["agents"])
AgentTurnRunner = Callable[..., Awaitable[AgentTurnResult | str]]
MAX_UPLOAD_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})

_officer_auth = require_auth(
    required_scopes=("mcp:update_park_status",),
    expected_audience=get_settings().wso2_internal_audience,
)
_citizen_auth = require_auth()


class OfficerPublishRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None


class CitizenAssistRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    image_base64: str | None = None
    image_mime_type: str = "image/jpeg"


class AgentReplyResponse(BaseModel):
    reply: str
    session_id: str
    actor: ActorContext
    tool_trace: list[ProtocolTraceStep] = Field(default_factory=list)


def get_agent_runner() -> AgentTurnRunner:
    return run_agent_turn


def _unpack_turn_result(result: AgentTurnResult | str) -> AgentTurnResult:
    if isinstance(result, str):
        return AgentTurnResult(reply=result)
    return result


@router.post("/officer/publish", response_model=AgentReplyResponse)
async def publish_officer_update(
    payload: OfficerPublishRequest,
    actor: Annotated[ActorContext, Depends(_officer_auth)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    runner: Annotated[AgentTurnRunner, Depends(get_agent_runner)],
) -> AgentReplyResponse:
    session_id = payload.session_id or f"officer-{uuid.uuid4().hex[:12]}"
    bearer_token = credentials.credentials if credentials else None
    try:
        agent = build_officer_agent(bearer_token=bearer_token)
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
        logger.exception("Officer agent turn failed")
        raise HTTPException(status_code=502, detail=format_exception_detail(exc)) from exc
    return AgentReplyResponse(
        reply=turn.reply,
        session_id=session_id,
        actor=actor,
        tool_trace=turn.tool_trace,
    )


@router.post("/citizen/assist", response_model=AgentReplyResponse)
async def assist_citizen(
    payload: CitizenAssistRequest,
    actor: Annotated[ActorContext, Depends(_citizen_auth)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    runner: Annotated[AgentTurnRunner, Depends(get_agent_runner)],
) -> AgentReplyResponse:
    image_bytes: bytes | None = None
    normalized_mime_type = payload.image_mime_type.lower()
    if payload.image_base64:
        if normalized_mime_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise HTTPException(status_code=400, detail="Unsupported image MIME type")
        try:
            image_bytes = base64.b64decode(payload.image_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 image payload") from exc
        if len(image_bytes) > MAX_UPLOAD_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded image exceeds 5 MB limit")

    session_id = payload.session_id or f"citizen-{uuid.uuid4().hex[:12]}"
    bearer_token = credentials.credentials if credentials else None
    try:
        agent = build_citizen_agent(bearer_token=bearer_token)
        turn = _unpack_turn_result(
            await runner(
                agent,
                user_id=actor.subject,
                session_id=session_id,
                message=payload.message,
                image_bytes=image_bytes,
                image_mime_type=normalized_mime_type if image_bytes is not None else None,
            )
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Citizen assistant turn failed")
        raise HTTPException(status_code=502, detail=format_exception_detail(exc)) from exc
    return AgentReplyResponse(
        reply=turn.reply,
        session_id=session_id,
        actor=actor,
        tool_trace=turn.tool_trace,
    )
