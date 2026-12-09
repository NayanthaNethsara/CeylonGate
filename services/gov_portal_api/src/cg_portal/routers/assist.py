"""Assisted counter mode: an officer helps a citizen in person under a time-limited session."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref
from cg_common.internal import Actor
from cg_common.sealing import seal, unseal
from cg_common.web import enforce_rate_limit
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.access import NIC_PATTERN, Grant, citizen, requires
from cg_portal.citizen_ai import (
    TTSResult,
    cancel_booking,
    citizen_turn,
    confirm_booking,
    synthesize_speech,
    transcribe_citizen_audio,
)
from cg_portal.citizen_ai.notifications import add_notification
from cg_portal.citizen_ai.persistence import get_session_view
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.language import detect_language
from cg_portal.models import AssistedSession, utcnow
from cg_portal.routers.citizen.assistant import (
    PendingOut,
    TurnIn,
    TurnOut,
    VoiceSpeakIn,
    VoiceTranscribeIn,
    VoiceTranscribeOut,
)

ASSISTED_SESSION_MINUTES = 30
OTP_EXPIRY_MINUTES = 10
MAX_OTP_ATTEMPTS = 5

AssistGrant = Annotated[Grant, Depends(requires("assist_citizen"))]
router = APIRouter(prefix="/staff/assist", tags=["assist"])


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _demo_otp() -> str | None:
    """The fixed counter code for demos without an SMS gateway; never in production."""
    settings = get_settings()
    if settings.app_env != "development":
        return None
    return settings.assisted_demo_otp.strip() or None


def _hash_otp(session_id: str, code: str) -> str:
    return hashlib.sha256(f"{session_id}:{code.strip()}".encode()).hexdigest()


async def _record_gateway_audit(
    *,
    actor: Actor,
    owner_ref: str,
    action: str,
    resource: str,
    details: dict[str, Any],
) -> None:
    await gateway(
        "POST",
        "/internal/audit",
        actor=actor,
        json={
            "action": action,
            "resource": resource,
            "on_behalf_of": owner_ref,
            "details": details,
        },
    )


async def _load_owned_session(db: AsyncSession, session_id: str, staff_id: str) -> AssistedSession:
    row = await db.get(AssistedSession, session_id)
    if row is None or row.staff_id != staff_id:
        raise CGError("NOT_FOUND", "Assisted session not found")
    return row


async def _require_active(db: AsyncSession, session_id: str, staff_id: str) -> AssistedSession:
    row = await _load_owned_session(db, session_id, staff_id)
    if row.status == "ended":
        raise CGError("FORBIDDEN", "Assisted session has ended")
    if row.status == "pending_otp":
        raise CGError("FORBIDDEN", "Verify the citizen's SMS code before continuing")
    now = utcnow()
    if row.status == "expired" or now >= _aware(row.expires_at):
        if row.status != "expired":
            row.status = "expired"
            await db.commit()
        raise CGError("FORBIDDEN", "Assisted session has expired")
    return row


async def _open_session(db: AsyncSession, staff_id: str) -> AssistedSession | None:
    """The officer's session still waiting for a code or still running, if any. Sessions past
    their time are marked expired on the way."""
    rows = await db.scalars(
        select(AssistedSession)
        .where(
            AssistedSession.staff_id == staff_id,
            AssistedSession.status.in_(("pending_otp", "active")),
        )
        .order_by(AssistedSession.created_at.desc())
    )
    found = None
    now = utcnow()
    for row in rows:
        if now >= _aware(row.expires_at):
            row.status = "expired"
        elif found is None:
            found = row
    return found


async def _session_view(row: AssistedSession) -> dict[str, Any]:
    now = utcnow()
    remaining = max(0, int((_aware(row.expires_at) - now).total_seconds()))
    status = "expired" if row.status == "active" and remaining == 0 else row.status
    chat = None
    # The conversation is only shown while the session is open. After it ends the
    # officer keeps the receipts, never the citizen's transcript.
    if row.chat_session_id and status == "active":
        try:
            chat = await get_session_view(str(unseal(row.citizen_nic_sealed)), row.chat_session_id)
        except CGError:
            chat = None
    return {
        "id": row.id,
        "staff_id": row.staff_id,
        "citizen_name": None if status == "pending_otp" else row.citizen_name,
        "verification_method": row.verification_method,
        "flagged_for_review": row.flagged_for_review,
        "in_person_reason": row.in_person_reason,
        "status": status,
        "chat_session_id": row.chat_session_id,
        "chat": chat,
        "receipts": list(row.receipts or []),
        "remaining_seconds": remaining if status == "active" else 0,
        # Shown on the code screen while there is no SMS gateway (development only).
        "demo_code": _demo_otp() if status == "pending_otp" else None,
        "created_at": row.created_at,
        "verified_at": row.verified_at,
        "expires_at": row.expires_at,
        "ended_at": row.ended_at,
    }


class StartAssistedIn(BaseModel):
    nic: str = Field(min_length=5, max_length=20)
    verification_method: Literal["sms_otp", "nic_in_person"]
    in_person_reason: str | None = Field(default=None, max_length=300)


class VerifyOtpIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


@router.post("/sessions")
async def start_assisted_session(
    body: StartAssistedIn, grant: AssistGrant, session: Session
) -> dict[str, Any]:
    nic = body.nic.strip().upper()
    if not NIC_PATTERN.match(nic):
        raise CGError("VALIDATION_ERROR", "Enter a valid Sri Lankan NIC number")
    reason = (body.in_person_reason or "").strip()
    if body.verification_method == "nic_in_person" and len(reason) < 5:
        raise CGError(
            "VALIDATION_ERROR",
            "Give a short reason (at least 5 characters) when checking the NIC card in person",
        )

    owner_ref = user_ref(nic)
    await enforce_rate_limit(f"assisted_start_staff:{grant.staff.id}", 10, 600)
    await enforce_rate_limit(f"assisted_start_nic:{owner_ref}", 3, 600)

    # One citizen at a time: a verified session must be ended first, so an officer never acts
    # for two people at once. A session still waiting for its code is replaced.
    current = await _open_session(session, grant.staff.id)
    if current is not None and current.status == "active":
        raise CGError(
            "CONFLICT",
            f"End your counter session with {current.citizen_name} before starting another",
        )
    if current is not None:
        current.status = "expired"
        current.otp_hash = None

    profile = await gateway("GET", "/internal/citizen/profile", actor=citizen(nic))
    citizen_name = str(profile.get("name") or "Citizen")
    now = utcnow()
    assist_id = new_id("ast")

    if body.verification_method == "sms_otp":
        code = _demo_otp() or f"{secrets.randbelow(1_000_000):06d}"
        row = AssistedSession(
            id=assist_id,
            staff_id=grant.staff.id,
            citizen_nic_sealed=seal(nic),
            citizen_user_ref=owner_ref,
            citizen_name=citizen_name,
            verification_method="sms_otp",
            otp_hash=_hash_otp(assist_id, code),
            otp_expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
            otp_attempts=0,
            flagged_for_review=False,
            status="pending_otp",
            created_at=now,
            expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        )
        session.add(row)
        sms_text = f"CeylonGate counter code: {code}. Read this only to officer {grant.staff.name}."
        add_notification(
            session,
            owner_ref,
            "assisted.otp",
            "Counter verification code",
            f"Your CeylonGate counter verification code is {code}. "
            f"Read this code to officer {grant.staff.name} at the counter.",
            ref_id=assist_id,
            sms=sms_text,
        )
        await session.flush()
        # Audit before commit so an audit failure prevents leaving an unaudited session or SMS.
        await _record_gateway_audit(
            actor=grant.actor,
            owner_ref=owner_ref,
            action="assisted.session_requested",
            resource=assist_id,
            details={
                "verification_method": "sms_otp",
                "office_id": grant.staff.office_id,
            },
        )
        await session.commit()
        return await _session_view(row)

    row = AssistedSession(
        id=assist_id,
        staff_id=grant.staff.id,
        citizen_nic_sealed=seal(nic),
        citizen_user_ref=owner_ref,
        citizen_name=citizen_name,
        verification_method="nic_in_person",
        in_person_reason=reason,
        flagged_for_review=True,
        status="active",
        created_at=now,
        verified_at=now,
        expires_at=now + timedelta(minutes=ASSISTED_SESSION_MINUTES),
    )
    session.add(row)
    # No code reached the citizen's phone, so tell them a session was opened in their name.
    add_notification(
        session,
        owner_ref,
        "assisted.started",
        "Counter session opened for you",
        f"Officer {grant.staff.name} opened a CeylonGate counter session for you at "
        f"{grant.staff.office_id}, after checking your NIC card in person. If this was not you, "
        "contact that office straight away; every action in the session is recorded.",
        ref_id=assist_id,
        sms=(
            f"CeylonGate: officer {grant.staff.name} opened a counter session for you. "
            "Not you? Contact the office straight away."
        ),
    )
    await session.flush()
    await _record_gateway_audit(
        actor=grant.actor,
        owner_ref=owner_ref,
        action="assisted.session_started",
        resource=assist_id,
        details={
            "verification_method": "nic_in_person",
            "flagged_for_review": True,
            "reason": reason,
            "office_id": grant.staff.office_id,
        },
    )
    await session.commit()
    return await _session_view(row)


@router.post("/sessions/{session_id}/verify")
async def verify_assisted_otp(
    session_id: str, body: VerifyOtpIn, grant: AssistGrant, session: Session
) -> dict[str, Any]:
    await enforce_rate_limit(f"assisted_verify:{grant.staff.id}:{session_id}", 10, 600)
    row = await _load_owned_session(session, session_id, grant.staff.id)
    if row.status != "pending_otp":
        raise CGError("CONFLICT", "This assisted session is not waiting for a code")
    now = utcnow()
    if row.otp_expires_at is None or now >= _aware(row.otp_expires_at) or not row.otp_hash:
        row.status = "expired"
        await session.commit()
        raise CGError("FORBIDDEN", "The verification code has expired")
    if not hmac.compare_digest(_hash_otp(row.id, body.code), row.otp_hash):
        row.otp_attempts += 1
        if row.otp_attempts >= MAX_OTP_ATTEMPTS:
            row.status = "expired"
            row.otp_hash = None
            await session.commit()
            raise CGError("FORBIDDEN", "Too many wrong verification codes; session expired")
        await session.commit()
        raise CGError("VALIDATION_ERROR", "Verification code does not match")

    row.status = "active"
    row.otp_hash = None
    row.verified_at = now
    row.expires_at = now + timedelta(minutes=ASSISTED_SESSION_MINUTES)
    await session.flush()
    await _record_gateway_audit(
        actor=grant.actor,
        owner_ref=row.citizen_user_ref,
        action="assisted.session_started",
        resource=row.id,
        details={
            "verification_method": "sms_otp",
            "flagged_for_review": False,
            "office_id": grant.staff.office_id,
        },
    )
    await session.commit()
    return await _session_view(row)


@router.get("/sessions/current")
async def current_assisted_session(grant: AssistGrant, session: Session) -> dict[str, Any] | None:
    """The officer's open session, so a page reload picks the counter up where it was."""
    row = await _open_session(session, grant.staff.id)
    await session.commit()
    return await _session_view(row) if row else None


@router.get("/sessions/{session_id}")
async def get_assisted_session(
    session_id: str, grant: AssistGrant, session: Session
) -> dict[str, Any]:
    row = await _load_owned_session(session, session_id, grant.staff.id)
    if row.status == "active" and utcnow() >= _aware(row.expires_at):
        row.status = "expired"
        await session.commit()
    return await _session_view(row)


@router.post("/sessions/{session_id}/turn", response_model=TurnOut)
async def assisted_turn(
    session_id: str, body: TurnIn, grant: AssistGrant, session: Session
) -> TurnOut:
    row = await _require_active(session, session_id, grant.staff.id)
    nic = str(unseal(row.citizen_nic_sealed))
    await enforce_rate_limit(f"assisted_ai:{grant.staff.id}", 30, 60)
    # Answer in the language the citizen used, read from what was said, never from the
    # officer's screen language. English text gets an English reply.
    reply, chat_session_id, trace, pending = await citizen_turn(
        nic,
        body.message,
        detect_language(body.message),
        row.chat_session_id,
        assisted_by=grant.staff.id,
    )
    if chat_session_id and chat_session_id != "offline" and row.chat_session_id != chat_session_id:
        row.chat_session_id = chat_session_id
        await session.commit()
    return TurnOut(
        reply=reply,
        session_id=chat_session_id,
        tool_trace=trace,
        pending=[PendingOut(id=item.id, tool=item.tool, summary=item.summary) for item in pending],
    )


@router.post("/sessions/{session_id}/pending/{booking_id}/confirm")
async def assisted_confirm_pending(
    session_id: str, booking_id: str, grant: AssistGrant, session: Session
) -> dict[str, Any]:
    row = await _require_active(session, session_id, grant.staff.id)
    if not row.chat_session_id:
        raise CGError("NOT_FOUND", "No active counter conversation found")
    nic = str(unseal(row.citizen_nic_sealed))
    result = await confirm_booking(nic, row.chat_session_id, booking_id, assisted_by=grant.staff.id)
    reference = str(
        result.get("pnr")
        or result.get("permit_no")
        or result.get("task_id")
        or result.get("refund_id")
        or result.get("booking_id")
        or result.get("status")
        or "confirmed"
    )
    now = utcnow()
    receipt = {
        "receipt_id": new_id("rcp"),
        "reference": reference,
        "status": str(result.get("status") or result.get("state") or "confirmed"),
        "officer_name": grant.staff.name,
        "office_id": grant.staff.office_id,
        "citizen_name": row.citizen_name,
        "issued_at": now.isoformat(),
    }
    row.receipts = [*list(row.receipts or []), receipt]
    sms_receipt = (
        f"CeylonGate counter receipt {receipt['receipt_id']}: ref {reference} "
        f"completed with officer {grant.staff.name}."
    )
    add_notification(
        session,
        row.citizen_user_ref,
        "assisted.receipt",
        f"Counter receipt: {reference}",
        f"Completed at CeylonGate counter ({grant.staff.office_id}) by {grant.staff.name}.\n"
        f"Receipt ID: {receipt['receipt_id']}\nReference: {reference}\nStatus: {receipt['status']}",
        ref_id=reference,
        sms=sms_receipt,
    )
    await session.commit()
    return {"result": result, "receipt": receipt}


@router.post("/sessions/{session_id}/pending/{booking_id}/cancel", status_code=204)
async def assisted_cancel_pending(
    session_id: str, booking_id: str, grant: AssistGrant, session: Session
) -> None:
    row = await _require_active(session, session_id, grant.staff.id)
    if not row.chat_session_id:
        raise CGError("NOT_FOUND", "No active counter conversation found")
    nic = str(unseal(row.citizen_nic_sealed))
    await cancel_booking(nic, row.chat_session_id, booking_id)
    await _record_gateway_audit(
        actor=grant.actor,
        owner_ref=row.citizen_user_ref,
        action="assisted.plan_cancelled",
        resource=row.id,
        details={"booking_id": booking_id},
    )


@router.post("/sessions/{session_id}/end")
async def end_assisted_session(
    session_id: str, grant: AssistGrant, session: Session
) -> dict[str, Any]:
    row = await _load_owned_session(session, session_id, grant.staff.id)
    if row.status != "ended":
        was_verified = row.verified_at is not None
        row.status = "ended"
        row.ended_at = utcnow()
        receipts = list(row.receipts or [])
        if was_verified:
            done = ", ".join(str(item["reference"]) for item in receipts) or "nothing was booked"
            add_notification(
                session,
                row.citizen_user_ref,
                "assisted.ended",
                "Counter session ended",
                f"Your CeylonGate counter session with officer {grant.staff.name} has ended. "
                f"Completed: {done}. The officer can no longer act for you.",
                ref_id=row.id,
            )
        await session.flush()
        await _record_gateway_audit(
            actor=grant.actor,
            owner_ref=row.citizen_user_ref,
            action="assisted.session_ended",
            resource=row.id,
            details={"receipt_count": len(row.receipts or [])},
        )
        await session.commit()
    return await _session_view(row)


def _blocked_self_service() -> None:
    raise CGError(
        "FORBIDDEN",
        "Privacy, consent, and data deletion actions must be done by the citizen directly.",
    )


@router.post("/sessions/{session_id}/consents")
async def assisted_blocked_consents(session_id: str, grant: AssistGrant, session: Session) -> None:
    await _load_owned_session(session, session_id, grant.staff.id)
    _blocked_self_service()


@router.delete("/sessions/{session_id}/memory")
async def assisted_blocked_memory(session_id: str, grant: AssistGrant, session: Session) -> None:
    await _load_owned_session(session, session_id, grant.staff.id)
    _blocked_self_service()


@router.get("/sessions/{session_id}/export")
async def assisted_blocked_export(session_id: str, grant: AssistGrant, session: Session) -> None:
    await _load_owned_session(session, session_id, grant.staff.id)
    _blocked_self_service()


@router.post("/voice/transcribe", response_model=VoiceTranscribeOut)
async def assisted_voice_transcribe(
    body: VoiceTranscribeIn, grant: AssistGrant
) -> VoiceTranscribeOut:
    await enforce_rate_limit(f"assisted_ai:{grant.staff.id}", 30, 60)
    result = await transcribe_citizen_audio(body.audio_base64, body.mime_type, body.language)
    return VoiceTranscribeOut(
        transcript=result.transcript, detected_language=result.detected_language
    )


@router.post("/voice/speak", response_model=TTSResult)
async def assisted_voice_speak(body: VoiceSpeakIn, grant: AssistGrant) -> TTSResult:
    await enforce_rate_limit(f"assisted_ai:{grant.staff.id}", 30, 60)
    # Read the reply aloud in the language it is written in.
    return await synthesize_speech(body.text, detect_language(body.text))
