from typing import Any, Literal

from cg_common.ids import user_ref
from cg_common.web import enforce_rate_limit, internal_only
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen
from cg_portal.citizen_ai import (
    cancel_booking,
    citizen_turn,
    confirm_booking,
    handle_a2a_async_update,
    transcribe_citizen_audio,
)
from cg_portal.citizen_ai.notifications import list_mock_emails
from cg_portal.citizen_ai.persistence import delete_session, get_session_view, list_sessions

router = APIRouter()
internal_router = APIRouter(
    prefix="/internal/citizen", tags=["citizen-internal"], dependencies=[internal_only("gateway")]
)


class TurnIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Literal["si", "ta", "en"] = "en"
    session_id: str | None = None


class PendingOut(BaseModel):
    id: str
    tool: str
    summary: str


class TurnOut(BaseModel):
    reply: str
    session_id: str
    tool_trace: list[dict[str, str]]
    pending: list[PendingOut]


@router.post("/turn", response_model=TurnOut)
async def turn(body: TurnIn, nic: CurrentCitizen) -> TurnOut:
    await enforce_rate_limit(f"citizen_ai:{user_ref(nic)}", 30, 60)
    reply, session_id, trace, pending = await citizen_turn(
        nic, body.message, body.language, body.session_id
    )
    return TurnOut(
        reply=reply,
        session_id=session_id,
        tool_trace=trace,
        pending=[PendingOut(id=item.id, tool=item.tool, summary=item.summary) for item in pending],
    )


class VoiceTranscribeIn(BaseModel):
    audio_base64: str = Field(min_length=1)
    mime_type: str = Field(default="audio/webm", max_length=100)
    language: Literal["si", "ta", "en"] = "en"


class VoiceTranscribeOut(BaseModel):
    transcript: str
    detected_language: Literal["si", "ta", "en"]


@router.post("/voice/transcribe", response_model=VoiceTranscribeOut)
async def voice_transcribe(body: VoiceTranscribeIn, nic: CurrentCitizen) -> VoiceTranscribeOut:
    await enforce_rate_limit(f"citizen_ai:{user_ref(nic)}", 30, 60)
    result = await transcribe_citizen_audio(body.audio_base64, body.mime_type, body.language)
    return VoiceTranscribeOut(
        transcript=result.transcript,
        detected_language=result.detected_language,
    )


@router.post("/sessions/{session_id}/pending/{booking_id}/confirm")
async def confirm_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await confirm_booking(nic, session_id, booking_id)


@router.post("/sessions/{session_id}/pending/{booking_id}/cancel", status_code=204)
async def cancel_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> None:
    await cancel_booking(nic, session_id, booking_id)


@router.get("/sessions")
async def sessions(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await list_sessions(nic)


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await get_session_view(nic, session_id)


@router.delete("/sessions/{session_id}", status_code=204)
async def remove_session(session_id: str, nic: CurrentCitizen) -> None:
    await delete_session(nic, session_id)


@router.get("/notifications")
async def notifications(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await list_mock_emails(user_ref(nic))


class CitizenA2AUpdateIn(BaseModel):
    user_ref: str
    task_id: str
    skill: str
    case_id: str
    state: str
    status_message: str | None = None


@internal_router.post("/a2a-update")
async def a2a_update(body: CitizenA2AUpdateIn) -> dict[str, Any]:
    return await handle_a2a_async_update(
        body.user_ref,
        body.task_id,
        body.skill,
        body.case_id,
        body.state,
        body.status_message,
    )
