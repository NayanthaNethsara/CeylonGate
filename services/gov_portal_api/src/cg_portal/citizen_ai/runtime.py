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

from cg_portal.access import citizen
from cg_portal.citizen_ai.guardrails import (
    ModelArmorClient,
    build_adk_callbacks,
    check_user_input,
    localized_refusal,
)
from cg_portal.citizen_ai.memory import compact_session_context, format_shared_memory
from cg_portal.citizen_ai.model import get_model
from cg_portal.citizen_ai.nodes import build_citizen_workflow
from cg_portal.citizen_ai.notifications import send_mock_email
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.persistence.store import PendingBooking
from cg_portal.citizen_ai.tools import (
    ToolContext,
    call_citizen_a2a,
    call_gateway_mcp_tool,
    parse_a2a_task,
)
from cg_portal.clients import gateway, sovereign
from cg_portal.models import CitizenMessage

logger = logging.getLogger(__name__)

APP_NAME = "ceylongate-citizen"
COLOMBO_TZ = ZoneInfo("Asia/Colombo")
_adk_sessions = InMemorySessionService()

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


async def _ensure_adk_session(
    user_id: str, session_id: str, prior_messages: list[CitizenMessage]
) -> None:
    existing = await _adk_sessions.get_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    if existing is not None:
        return
    created = await _adk_sessions.create_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id
    )
    for msg in prior_messages:
        role = "user" if msg.role == "user" else "model"
        author = "user" if msg.role == "user" else "citizen_coordinator"
        await _adk_sessions.append_event(
            created,
            Event(
                author=author,
                content=types.Content(role=role, parts=[types.Part(text=msg.content)]),
            ),
        )


async def citizen_turn(
    nic: str, message: str, language: str, session_id: str | None
) -> tuple[str, str, list[dict[str, str]], list[PendingBooking]]:
    """Run one citizen turn with guardrails, PII vaulting, ADK agents, and DB persistence."""
    settings = get_settings()
    if settings.citizen_model_provider == "gemini" and not settings.google_api_key:
        return (
            _fallback_text(language, "offline"),
            session_id or "offline",
            [],
            [],
        )

    session_row, vault = await store.get_or_create_session(nic, language, session_id)
    owner_ref = user_ref(nic)
    memory = await store.get_or_create_memory(owner_ref, language)

    armor = ModelArmorClient()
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
    memory_block = format_shared_memory(memory)
    prior_messages = recent_messages[:-1] if recent_messages else []
    await _ensure_adk_session(owner_ref, session_row.id, prior_messages)

    ctx = ToolContext(nic=nic, session_id=session_row.id, language=language, vault=vault)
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
    runner = Runner(agent=workflow, app_name=APP_NAME, session_service=_adk_sessions)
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
    )
    parsed = parse_a2a_task(rpc)
    if parsed.get("error"):
        raise CGError("UPSTREAM_ERROR", str(parsed.get("message") or "A2A request failed"))
    await store.upsert_active_request(
        owner_ref,
        {
            "task_id": parsed.get("task_id"),
            "skill": "group_permit_request",
            "state": parsed.get("state"),
            "status_message": parsed.get("message") or resolved_summary,
            "start_time": clean_start,
        },
    )
    if session_id:
        await store.append_message(
            session_id,
            "system",
            f"Submitted group safari request ({parsed.get('state')}): {resolved_summary}",
        )
    await send_mock_email(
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
            nic, {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": clean_task}}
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
    )
    parsed = parse_a2a_task(rpc)
    if parsed.get("error"):
        raise CGError("UPSTREAM_ERROR", str(parsed.get("message") or "A2A reply failed"))
    outcome = parsed.get("outcome") or {}
    await store.upsert_active_request(
        owner_ref,
        {
            "task_id": clean_task,
            "skill": "group_permit_request",
            "state": parsed.get("state"),
            "status_message": parsed.get("message") or resolved_summary,
            "start_time": outcome.get("start_time"),
            "permit_nos": outcome.get("permit_nos", []),
        },
    )
    if session_id:
        await store.append_message(
            session_id,
            "system",
            f"Group safari decision confirmed ({parsed.get('state')}): {resolved_summary}",
        )
    await send_mock_email(
        owner_ref,
        "a2a.updated",
        f"Group safari request {parsed.get('state')}",
        f"{resolved_summary}\nStatus: {parsed.get('message') or parsed.get('state')}",
        ref_id=clean_task,
    )
    return {**parsed, "fee_lkr": 0}


async def _dispatch_confirmed(
    nic: str, owner_ref: str, session_id: str, tool: str, args: dict[str, Any], summary: str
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
        )

    if tool == "a2a.group_permit_reply":
        return await reply_group_safari_request(
            nic,
            task_id=str(args["task_id"]),
            accept=bool(args["accept"]),
            summary=summary,
            session_id=session_id,
        )

    if tool == "wildlife.refund":
        result = await gateway(
            "POST",
            "/internal/wildlife/refunds",
            actor=citizen(nic),
            json=args,
        )
        await store.record_trip_fact(owner_ref, {"type": "refund", "summary": summary})
        await send_mock_email(
            owner_ref,
            "refund.requested",
            "Wildlife closure refund recorded",
            summary,
            ref_id=args.get("permit_no"),
        )
        return result

    if tool == "consent.withdraw":
        consent_id = str(args["consent_id"])
        result = await gateway(
            "POST",
            f"/internal/consents/{consent_id}/withdraw",
            actor=citizen(nic),
        )
        await store.record_trip_fact(owner_ref, {"type": "consent_withdrawn", "summary": summary})
        await send_mock_email(
            owner_ref,
            "consent.withdrawn",
            "Business permission withdrawn",
            summary,
            ref_id=consent_id,
        )
        return result

    result = await call_gateway_mcp_tool(nic, tool, args)
    await store.record_trip_fact(owner_ref, {"type": tool, "summary": summary})
    ref_id = result.get("pnr") or result.get("permit_no") or result.get("booking_id")
    await send_mock_email(
        owner_ref,
        "booking.confirmed",
        f"CeylonGate update: {tool}",
        f"{summary}\nReference: {ref_id or 'confirmed'}",
        ref_id=str(ref_id) if ref_id else None,
    )
    return result


async def confirm_booking(nic: str, session_id: str, booking_id: str) -> dict[str, Any]:
    """Claim a prepared proposal and execute it on the citizen's behalf."""
    row, args = await store.pop_pending_action(nic, session_id, booking_id, "confirmed")
    return await _dispatch_confirmed(nic, row.user_ref, session_id, row.tool, args, row.summary)


async def cancel_booking(nic: str, session_id: str, booking_id: str) -> None:
    """Cancel a waiting confirmation proposal."""
    await store.pop_pending_action(nic, session_id, booking_id, "cancelled")


async def handle_a2a_async_update(
    owner_ref: str,
    task_id: str,
    skill: str,
    case_id: str,
    state: str,
    status_message: str | None,
) -> dict[str, Any]:
    """Update shared memory, session context, and mock email on async A2A events."""
    entry: dict[str, Any] = {
        "task_id": task_id,
        "skill": skill,
        "case_id": case_id,
        "state": state,
        "status_message": status_message or "",
    }
    try:
        detail = await sovereign("GET", f"/internal/cases/{case_id}")
        if isinstance(detail, dict):
            req = detail.get("request") or {}
            if req.get("offered_start") or req.get("preferred_start"):
                entry["start_time"] = req.get("offered_start") or req.get("preferred_start")
            if req.get("permit_nos"):
                entry["permit_nos"] = req.get("permit_nos")
    except Exception:
        pass

    await store.upsert_active_request(owner_ref, entry)
    session_row = await store.latest_session_for_user(owner_ref)
    note_parts = [f"Government update for {skill} ({state})"]
    if status_message:
        note_parts.append(status_message)
    if entry.get("start_time"):
        note_parts.append(f"Start time: {entry['start_time']}")
    if entry.get("permit_nos"):
        note_parts.append(f"Permits: {', '.join(entry['permit_nos'])}")
    update_text = " · ".join(note_parts)

    if session_row is not None:
        await store.append_message(session_row.id, "system", update_text)
        existing = await _adk_sessions.get_session(
            app_name=APP_NAME, user_id=session_row.user_ref, session_id=session_row.id
        )
        if existing is not None:
            await _adk_sessions.append_event(
                existing,
                Event(
                    author="citizen_coordinator",
                    content=types.Content(role="model", parts=[types.Part(text=update_text)]),
                ),
            )

    email = await send_mock_email(
        owner_ref,
        "a2a.updated",
        f"Government update: {skill} ({state})",
        update_text,
        ref_id=task_id,
    )
    return {"updated": True, "task_id": task_id, "state": state, "email_id": email["id"]}
