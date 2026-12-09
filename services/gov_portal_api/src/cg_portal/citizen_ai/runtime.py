import logging
import re
import uuid
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import user_ref
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.access import citizen
from cg_portal.citizen_ai.background import prepare_counter_offer, settle_booking
from cg_portal.citizen_ai.guardrails import (
    build_adk_callbacks,
    build_safety_client,
    check_user_input,
    localized_refusal,
)
from cg_portal.citizen_ai.memory import compact_session_context, format_shared_memory
from cg_portal.citizen_ai.model import get_model
from cg_portal.citizen_ai.nodes import build_citizen_workflow
from cg_portal.citizen_ai.notifications import add_notification, queue_notification
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.persistence.store import PendingBooking
from cg_portal.citizen_ai.requests import (
    GROUP_PERMIT,
    REFUND,
    apply_update,
    counter_officer,
    format_requests,
    list_requests,
    note_text,
    open_request,
)
from cg_portal.citizen_ai.tools import (
    ToolContext,
    call_citizen_a2a,
    call_gateway_mcp_tool,
    parse_a2a_task,
)
from cg_portal.clients import gateway, sovereign
from cg_portal.models import CitizenMessage, CitizenTask

logger = logging.getLogger(__name__)

APP_NAME = "ceylongate-citizen"
COLOMBO_TZ = ZoneInfo("Asia/Colombo")

FALLBACK_MESSAGES: dict[str, dict[str, str]] = {
    "offline": {
        "en": "The assistant is not available right now. Please try again later.",
        "si": "සහායකයා මේ මොහොතේ ලබා ගත නොහැක. කරුණාකර පසුව නැවත උත්සාහ කරන්න.",
        "ta": "உதவியாளர் தற்போது கிடைக்கவில்லை. பின்னர் மீண்டும் முயற்சிக்கவும்.",
    },
    "error": {
        "en": "I could not complete that request right now. Please try again in a moment.",
        "si": "මට දැන් එම ඉල්ලීම සම්පූර්ණ කිරීමට නොහැකි විය. කරුණාකර මොහොතකින් නැවත උත්සාහ කරන්න.",
        "ta": "இப்போது அந்த கோரிக்கையை முடிக்க முடியவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.",
    },
    "empty": {
        "en": "I checked the live services, but could not form a reply. Please ask again.",
        "si": "සජීවී සේවා පරීක්ෂා කළ නමුත් පිළිතුරක් සෑදීමට නොහැකි විය. කරුණාකර නැවත අසන්න.",
        "ta": "நேரடி சேவைகளைச் சரிபார்த்தேன், ஆனால் பதில் உருவாக்க முடியவில்லை. மீண்டும் கேளுங்கள்.",
    },
    "pending_only": {
        "en": (
            "I have prepared your booking plan below. "
            "Please review it and press Confirm if it looks right."
        ),
        "si": "ඔබගේ වෙන්කිරීමේ සැලැස්ම පහතින් සූදානම් කර ඇත. එය නිවැරදි නම් Confirm ඔබන්න.",
        "ta": "உங்கள் முன்பதிவு திட்டம் கீழே தயார் செய்யப்பட்டுள்ளது. சரியாக இருந்தால் Confirm அழுத்தவும்.",
    },
}


def _fallback_text(language: str, kind: str) -> str:
    messages = FALLBACK_MESSAGES.get(kind, FALLBACK_MESSAGES["error"])
    return messages.get(language, messages["en"])


async def _adk_session_for_turn(
    user_id: str, session_id: str, prior_messages: list[CitizenMessage]
) -> InMemorySessionService:
    """Build this turn's ADK session from the stored messages.

    The database is the only record of a conversation: nothing is kept in process memory
    between turns, so any copy of the portal can take the next turn, a restart loses nothing,
    and updates written to the stored messages (such as government replies) are seen next turn.
    """
    sessions = InMemorySessionService()
    created = await sessions.create_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    for msg in prior_messages:
        role = "user" if msg.role == "user" else "model"
        author = "user" if msg.role == "user" else "citizen_coordinator"
        await sessions.append_event(
            created,
            Event(
                author=author,
                content=types.Content(role=role, parts=[types.Part(text=msg.content)]),
            ),
        )
    return sessions


async def citizen_turn(
    nic: str,
    message: str,
    language: str,
    session_id: str | None,
    *,
    assisted_by: str | None = None,
) -> tuple[str, str, list[dict[str, str]], list[PendingBooking]]:
    """Run one citizen turn with guardrails, PII vaulting, ADK agents, and DB persistence."""
    settings = get_settings()
    provider = settings.model_provider("CITIZEN")
    if (provider == "gemini" and not settings.google_api_key) or (
        provider == "vllm" and not settings.model_url("CITIZEN")
    ):
        return (
            _fallback_text(language, "offline"),
            session_id or "offline",
            [],
            [],
        )

    session_row, vault = await store.get_or_create_session(nic, language, session_id)
    owner_ref = user_ref(nic)
    memory = await store.get_or_create_memory(owner_ref, language)

    armor = build_safety_client()
    verdict = check_user_input(message)
    if verdict.allowed:
        verdict = await armor.check_prompt(message)
    if not verdict.allowed:
        trace = [{"name": "guardrail.input", "kind": "mcp_resource", "status": "error"}]
        refusal = localized_refusal(language, verdict.category or "prompt_injection")
        await store.append_message(session_row.id, "user", vault.redact_text(message))
        await store.append_message(session_row.id, "assistant", refusal, trace)
        pending = await store.list_pending_actions(session_row.id, nic)
        return refusal, session_row.id, trace, pending

    tokenized_input = vault.tokenize_text(message)
    await store.append_message(session_row.id, "user", tokenized_input)
    await store.save_session_state(session_row.id, vault, language)

    summary_block, recent_messages = await compact_session_context(
        session_row, vault, settings.citizen_recent_message_window
    )
    # Read fresh every turn, so the assistant answers from the current record, never from
    # what an earlier turn said.
    requests_block = format_requests(await list_requests(owner_ref))
    memory_block = "\n".join(
        part for part in (format_shared_memory(memory), requests_block) if part
    )
    prior_messages = recent_messages[:-1] if recent_messages else []
    adk_sessions = await _adk_session_for_turn(owner_ref, session_row.id, prior_messages)

    ctx = ToolContext(
        nic=nic,
        session_id=session_row.id,
        language=language,
        vault=vault,
        assisted_by=assisted_by,
    )
    callbacks = build_adk_callbacks(ctx, armor_client=armor)
    today_colombo = datetime.now(COLOMBO_TZ).strftime("%Y-%m-%d (%A)")
    workflow = build_citizen_workflow(
        ctx,
        get_model("CITIZEN"),
        language=language,
        today=today_colombo,
        memory_block=memory_block,
        summary_block=summary_block,
        callbacks=callbacks,
        max_iterations=settings.citizen_max_loop_iterations,
    )
    runner = Runner(agent=workflow, app_name=APP_NAME, session_service=adk_sessions)
    reply = ""
    try:
        async for event in runner.run_async(
            user_id=owner_ref,
            session_id=session_row.id,
            new_message=types.Content(role="user", parts=[types.Part(text=tokenized_input)]),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                visible = [
                    part.text
                    for part in event.content.parts
                    if getattr(part, "text", None) and not getattr(part, "thought", False)
                ]
                if not visible:
                    continue
                if getattr(event, "author", None) == "response_verifier":
                    already_approved = any(
                        item.get("name") == "verifier.approved" for item in ctx.trace
                    )
                    if not already_approved:
                        ctx.trace.append(
                            {"name": "verifier.refine", "kind": "mcp_resource", "status": "ok"}
                        )
                    continue
                reply = "".join(visible)
    except Exception:
        logger.exception("Citizen assistant turn failed for session %s", session_row.id)
        reply = _fallback_text(language, "error")

    reply = re.sub(r"<thought>.*?</thought>", "", reply, flags=re.S).strip()
    reply = vault.redact_text(reply)
    if not reply.strip():
        active_pending = await store.list_pending_actions(session_row.id, nic)
        reply = _fallback_text(language, "pending_only" if active_pending else "empty")

    await store.save_session_state(session_row.id, vault, language)
    await store.append_message(session_row.id, "assistant", reply, ctx.trace)
    pending = await store.list_pending_actions(session_row.id, nic)
    return reply, session_row.id, ctx.trace, pending


async def submit_group_safari_request(
    nic: str,
    *,
    block_id: str,
    on_date: str,
    jeeps: int,
    preferred_start: str = "06:00",
    summary: str | None = None,
    session_id: str | None = None,
    assisted_by: str | None = None,
) -> dict[str, Any]:
    """Submit an async multi-jeep group safari request via A2A and update scoped memory."""
    owner_ref = user_ref(nic)
    clean_block = block_id.strip()
    clean_start = preferred_start.strip() or "06:00"
    resolved_summary = (
        summary.strip()
        if summary
        else f"Group safari request: {jeeps} jeep(s) at {clean_block} on {on_date} ({clean_start})"
    )
    rpc = await call_citizen_a2a(
        nic,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "SendMessage",
            "params": {
                "message": {
                    "messageId": str(uuid.uuid4()),
                    "role": "ROLE_USER",
                    "parts": [
                        {
                            "data": {
                                "skill": "group_permit_request",
                                "block": clean_block,
                                "date": on_date,
                                "jeeps": jeeps,
                                "preferred_start": clean_start,
                            }
                        }
                    ],
                }
            },
        },
        assisted_by=assisted_by,
    )
    parsed = parse_a2a_task(rpc)
    if parsed.get("error"):
        raise CGError("UPSTREAM_ERROR", str(parsed.get("message") or "A2A request failed"))
    if parsed.get("task_id"):
        await open_request(
            owner_ref=owner_ref,
            kind=GROUP_PERMIT,
            external_ref=str(parsed["task_id"]),
            title=f"Group safari: {jeeps} jeep(s) at {clean_block} on {on_date}",
            detail={
                "block": clean_block,
                "date": on_date,
                "jeeps": jeeps,
                "start_time": clean_start,
                **counter_officer(assisted_by),
            },
            state=str(parsed.get("state") or "working"),
            status_message=parsed.get("message") or resolved_summary,
            session_id=session_id,
            language=await _language(owner_ref),
        )
    await queue_notification(
        owner_ref,
        "a2a.submitted",
        "Group safari request sent to Wildlife Warden",
        f"{resolved_summary}\nCurrent status: {parsed.get('state')}",
        ref_id=parsed.get("task_id"),
    )
    return {**parsed, "fee_lkr": 0}


async def reply_group_safari_request(
    nic: str,
    *,
    task_id: str,
    accept: bool,
    summary: str | None = None,
    session_id: str | None = None,
    assisted_by: str | None = None,
) -> dict[str, Any]:
    """Accept or decline a wildlife warden's counter-offer start time via A2A."""
    owner_ref = user_ref(nic)
    clean_task = task_id.strip()
    resolved_summary = (
        summary.strip()
        if summary
        else (f"{'Accepted' if accept else 'Declined'} group safari offer for {clean_task}")
    )
    current = parse_a2a_task(
        await call_citizen_a2a(
            nic,
            {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": clean_task}},
            assisted_by=assisted_by,
        )
    )
    message: dict[str, Any] = {
        "messageId": str(uuid.uuid4()),
        "role": "ROLE_USER",
        "taskId": clean_task,
        "parts": [{"data": {"accept": bool(accept)}}],
    }
    if current.get("context_id"):
        message["contextId"] = current["context_id"]
    rpc = await call_citizen_a2a(
        nic,
        {"jsonrpc": "2.0", "id": 2, "method": "SendMessage", "params": {"message": message}},
        assisted_by=assisted_by,
    )
    parsed = parse_a2a_task(rpc)
    if parsed.get("error"):
        raise CGError("UPSTREAM_ERROR", str(parsed.get("message") or "A2A reply failed"))
    outcome = parsed.get("outcome") or {}
    detail: dict[str, Any] = {"accepted": bool(accept)}
    if outcome.get("start_time"):
        detail["start_time"] = outcome["start_time"]
    if outcome.get("permit_nos"):
        detail["permit_nos"] = list(outcome["permit_nos"])
    await apply_update(
        kind=GROUP_PERMIT,
        external_ref=clean_task,
        state=str(parsed.get("state") or "working"),
        status_message=parsed.get("message") or resolved_summary,
        detail=detail,
        from_citizen=True,
    )
    await queue_notification(
        owner_ref,
        "a2a.updated",
        f"Group safari request {parsed.get('state')}",
        f"{resolved_summary}\nStatus: {parsed.get('message') or parsed.get('state')}",
        ref_id=clean_task,
    )
    return {**parsed, "fee_lkr": 0}


async def _dispatch_confirmed(
    nic: str,
    owner_ref: str,
    session_id: str,
    tool: str,
    args: dict[str, Any],
    summary: str,
    *,
    assisted_by: str | None = None,
) -> dict[str, Any]:
    if tool == "a2a.group_permit_request":
        return await submit_group_safari_request(
            nic,
            block_id=str(args.get("block", "")),
            on_date=str(args.get("date", "")),
            jeeps=int(args.get("jeeps", 1)),
            preferred_start=str(args.get("preferred_start", "06:00")),
            summary=summary,
            session_id=session_id,
            assisted_by=assisted_by,
        )

    if tool == "a2a.group_permit_reply":
        return await reply_group_safari_request(
            nic,
            task_id=str(args["task_id"]),
            accept=bool(args["accept"]),
            summary=summary,
            session_id=session_id,
            assisted_by=assisted_by,
        )

    if tool == "wildlife.refund":
        result = await gateway(
            "POST",
            "/internal/wildlife/refunds",
            actor=citizen(nic, assisted_by=assisted_by),
            json=args,
        )
        await store.record_trip_fact(owner_ref, {"type": "refund", "summary": summary})
        await open_refund_request(owner_ref, result, session_id=session_id, assisted_by=assisted_by)
        await queue_notification(
            owner_ref,
            "refund.requested",
            "Wildlife closure refund recorded",
            summary,
            ref_id=args.get("permit_no"),
        )
        return result

    if tool == "consent.withdraw":
        if assisted_by:
            raise CGError("FORBIDDEN", "Consent changes must be made by the citizen directly.")
        consent_id = str(args["consent_id"])
        result = await gateway(
            "POST",
            f"/internal/consents/{consent_id}/withdraw",
            actor=citizen(nic),
        )
        await store.record_trip_fact(owner_ref, {"type": "consent_withdrawn", "summary": summary})
        await queue_notification(
            owner_ref,
            "consent.withdrawn",
            "Business permission withdrawn",
            summary,
            ref_id=consent_id,
        )
        return result

    result = await call_gateway_mcp_tool(nic, tool, args, assisted_by=assisted_by)
    await store.record_trip_fact(owner_ref, {"type": tool, "summary": summary})
    ref_id = result.get("pnr") or result.get("permit_no") or result.get("booking_id")
    await queue_notification(
        owner_ref,
        "booking.confirmed",
        f"CeylonGate update: {tool}",
        f"{summary}\nReference: {ref_id or 'confirmed'}",
        ref_id=str(ref_id) if ref_id else None,
    )
    return result


async def confirm_booking(
    nic: str, session_id: str, booking_id: str, *, assisted_by: str | None = None
) -> dict[str, Any]:
    """Claim a prepared proposal and execute it on the citizen's behalf."""
    row, args = await store.pop_pending_action(nic, session_id, booking_id, "confirmed")
    result = await _dispatch_confirmed(
        nic,
        row.user_ref,
        session_id,
        row.tool,
        args,
        row.summary,
        assisted_by=assisted_by,
    )
    await settle_booking(row.user_ref, args.get("booking_id") or args.get("permit_no"))
    return result


async def cancel_booking(nic: str, session_id: str, booking_id: str) -> None:
    """Cancel a waiting confirmation proposal."""
    await store.pop_pending_action(nic, session_id, booking_id, "cancelled")


async def _language(owner_ref: str) -> str:
    memory = await store.get_or_create_memory(owner_ref)
    return memory.preferred_language or "en"


async def open_refund_request(
    owner_ref: str,
    refund: dict[str, Any],
    *,
    session_id: str | None = None,
    assisted_by: str | None = None,
) -> None:
    """Record a closure refund the gateway accepted, so the citizen and the assistant can follow
    it until the warden decides."""
    if not refund.get("refund_id"):
        return
    permit_no = str(refund.get("permit_no", ""))
    await open_request(
        owner_ref=owner_ref,
        kind=REFUND,
        external_ref=str(refund["refund_id"]),
        title=f"Closure refund for permit {permit_no}",
        detail={
            "permit_no": permit_no,
            "reason": refund.get("reason", ""),
            **counter_officer(assisted_by),
        },
        state=str(refund.get("status") or "pending"),
        session_id=session_id,
        language=await _language(owner_ref),
    )


async def _notify_update(
    session: AsyncSession | None,
    owner_ref: str,
    event_type: str,
    subject: str,
    text: str,
    ref_id: str,
    task: CitizenTask | None,
) -> None:
    """Email every update; text as well when the citizen must act or the request is decided."""
    sms = text if task is not None and task.waiting_on in ("citizen", "none") else None
    if session is None:
        await queue_notification(owner_ref, event_type, subject, text, ref_id=ref_id, sms=sms)
    else:
        add_notification(session, owner_ref, event_type, subject, text, ref_id=ref_id, sms=sms)


async def handle_a2a_async_update(
    owner_ref: str,
    task_id: str,
    skill: str,
    case_id: str,
    state: str,
    status_message: str | None,
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """A government agent moved a citizen's task: update the request, note it in the citizen's
    chat, and message them. Given the stream consumer's `session`, the message is queued in the
    transaction that marks the event handled, so a redelivered event sends nothing twice."""
    detail: dict[str, Any] = {}
    try:
        case = await sovereign("GET", f"/internal/cases/{case_id}")
        if isinstance(case, dict):
            req = case.get("request") or {}
            if req.get("offered_start") or req.get("preferred_start"):
                detail["start_time"] = req.get("offered_start") or req.get("preferred_start")
            if req.get("permit_nos"):
                detail["permit_nos"] = req.get("permit_nos")
    except Exception:
        logger.warning("case %s detail unavailable; updating without it", case_id)

    task = await apply_update(
        kind=GROUP_PERMIT,
        external_ref=task_id,
        state=state,
        status_message=status_message or "",
        detail=detail,
        db=session,
    )
    if task is not None and task.state == "expired" and state == "rejected":
        return {"updated": False, "task_id": task_id, "state": task.state}
    if task is not None:
        await prepare_counter_offer(owner_ref, task, session=session)
    text = (note_text(task) if task else None) or " · ".join(
        part for part in (f"Government update for {skill} ({state})", status_message) if part
    )
    await _notify_update(
        session,
        owner_ref,
        "a2a.updated",
        f"Government update: {skill} ({state})",
        text,
        task_id,
        task,
    )
    return {"updated": task is not None, "task_id": task_id, "state": state}


async def handle_refund_decided(
    owner_ref: str,
    refund_id: str,
    permit_no: str,
    status: str,
    *,
    note: str | None = None,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """The warden decided a closure refund: update the request, note it in chat, and message."""
    task = await apply_update(kind=REFUND, external_ref=refund_id, state=status, db=session)
    text = (note_text(task) if task else None) or f"Refund for permit {permit_no}: {status}"
    if note:
        text = f"{text}\nWarden's note: {note}"
    await _notify_update(
        session,
        owner_ref,
        "refund.decided",
        f"Wildlife closure refund {status}",
        text,
        refund_id,
        task,
    )
    return {"updated": task is not None, "refund_id": refund_id}
