from typing import Any, Literal

from cg_common.ids import user_ref
from cg_common.web import enforce_rate_limit
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen
from cg_portal.citizen_ai import (
    TTSResult,
    cancel_booking,
    citizen_turn,
    confirm_booking,
    synthesize_speech,
    transcribe_citizen_audio,
)
from cg_portal.citizen_ai.notifications import list_notifications
from cg_portal.citizen_ai.persistence import (
    delete_session,
    forget_citizen,
    get_session_view,
    list_sessions,
)
from cg_portal.citizen_ai.requests import list_requests, mark_read, request_view

router = APIRouter()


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


class VoiceSpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Literal["si", "ta", "en"] = "en"


@router.post("/voice/speak", response_model=TTSResult)
async def voice_speak(body: VoiceSpeakIn, nic: CurrentCitizen) -> TTSResult:
    await enforce_rate_limit(f"citizen_ai:{user_ref(nic)}", 30, 60)
    return await synthesize_speech(body.text, body.language)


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
    return await list_notifications(user_ref(nic))


@router.get("/requests")
async def requests(nic: CurrentCitizen) -> list[dict[str, Any]]:
    """Requests waiting on an officer or on the citizen, and those closed recently."""
    return [request_view(task) for task in await list_requests(user_ref(nic))]


@router.post("/requests/read", status_code=204)
async def read_requests(nic: CurrentCitizen) -> None:
    await mark_read(user_ref(nic))


@router.delete("/memory", status_code=204)
async def forget(nic: CurrentCitizen) -> None:
    """Delete every chat and what the assistant remembers about the citizen."""
    await forget_citizen(user_ref(nic))
