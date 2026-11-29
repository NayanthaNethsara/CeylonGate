import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref
from cg_common.models import get_model
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from cg_portal.clients import gateway

logger = logging.getLogger(__name__)

APP_NAME = "ceylongate-citizen"
INSTRUCTION = (Path(__file__).parent / "prompts" / "citizen.md").read_text()
SESSION_SECONDS = 30 * 60
COLOMBO_TZ = ZoneInfo("Asia/Colombo")
MAX_WILDLIFE_PAX = 6
_sessions = InMemorySessionService()

FALLBACK_MESSAGES: dict[str, dict[str, str]] = {
    "offline": {
        "en": "The assistant is not available right now. Please try again later.",
        "si": "The assistant is not available right now. Please try again later.",
        "ta": "The assistant is not available right now. Please try again later.",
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
        "en": "I have prepared your booking plan below. Please review it and press Confirm if it looks right.",
        "si": "ඔබගේ වෙන්කිරීමේ සැලැස්ම පහතින් සූදානම් කර ඇත. එය නිවැරදි නම් Confirm ඔබන්න.",
        "ta": "உங்கள் முன்பதிவு திட்டம் கீழே தயார் செய்யப்பட்டுள்ளது. சரியாக இருந்தால் Confirm அழுத்தவும்.",
    },
}


def _fallback_text(language: str, kind: str) -> str:
    messages = FALLBACK_MESSAGES.get(kind, FALLBACK_MESSAGES["error"])
    return messages.get(language, messages["en"])


@dataclass
class PendingBooking:
    id: str
    tool: str
    args: dict[str, Any]
    summary: str


@dataclass
class Conversation:
    nic: str
    last_seen: float
    pending: dict[str, PendingBooking] = field(default_factory=dict)
    companions: list[dict[str, str]] = field(default_factory=list)


_conversations: dict[str, Conversation] = {}


async def _tool(nic: str, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    return await gateway("POST", f"/internal/citizen/tools/{tool}", json={"nic": nic, "args": args})


def _resolve_travellers(
    nic: str,
    people: int,
    companion_names: list[str] | None,
    saved_companions: list[dict[str, str]],
) -> list[str]:
    travellers: list[str] = [nic]
    if companion_names and saved_companions:
        for query in companion_names:
            needle = query.strip().lower()
            if not needle:
                continue
            for companion in saved_companions:
                comp_nic = companion.get("nic_no", "")
                if not comp_nic or comp_nic in travellers:
                    continue
                name = companion.get("name", "").lower()
                relation = companion.get("relation", "").lower()
                if needle in name or needle == relation:
                    travellers.append(comp_nic)
                    break
    guest_index = 1
    while len(travellers) < people:
        travellers.append(f"{nic}-G{guest_index}")
        guest_index += 1
    return travellers[:people]


def _tools(nic: str, conversation: Conversation, trace: list[dict[str, str]]) -> list[Any]:
    async def call(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        trace.append({"name": tool, "kind": "mcp_tool"})
        try:
            return await _tool(nic, tool, args)
        except CGError as error:
            trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Citizen tool %s failed: %s", tool, error)
            trace[-1]["status"] = "error"
            return {
                "error": "SERVICE_UNAVAILABLE",
                "message": "Service temporarily unavailable. Please try again.",
            }

    async def internal_call(
        name: str, method: str, path: str, **kwargs: Any
    ) -> dict[str, Any] | list[Any]:
        trace.append({"name": name, "kind": "mcp_resource"})
        try:
            return await gateway(method, path, **kwargs)
        except CGError as error:
            trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Citizen internal call %s failed: %s", name, error)
            trace[-1]["status"] = "error"
            return {
                "error": "SERVICE_UNAVAILABLE",
                "message": "Service temporarily unavailable. Please try again.",
            }

    def propose(tool: str, args: dict[str, Any], summary: str) -> dict[str, Any]:
        booking = PendingBooking(id=new_id("pbk"), tool=tool, args=args, summary=summary)
        conversation.pending[booking.id] = booking
        trace.append({"name": tool, "kind": "proposal"})
        return {"status": "waiting_for_citizen", "summary": summary}

    async def get_my_profile() -> dict[str, Any]:
        """Get the signed-in citizen's name, saved family companions, and unread alerts."""
        profile = await internal_call("citizen.profile", "GET", f"/internal/citizens/{nic}")
        if isinstance(profile, dict) and "error" in profile:
            return profile
        assert isinstance(profile, dict)
        raw_companions = profile.get("companions", [])
        conversation.companions = raw_companions
        alerts = await internal_call("citizen.alerts", "GET", f"/internal/citizens/{nic}/alerts")
        safe_companions = [
            {"name": item.get("name", ""), "relation": item.get("relation", "")}
            for item in raw_companions
        ]
        return {
            "name": profile.get("name", ""),
            "preferred_language": profile.get("preferred_language", "si"),
            "companions": safe_companions,
            "alerts": alerts if isinstance(alerts, list) else [],
        }

    async def acknowledge_alert(alert_id: str) -> dict[str, Any]:
        """Mark a citizen alert as acknowledged after informing the citizen."""
        if not alert_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "alert_id is required"}
        result = await internal_call(
            "citizen.ack_alert", "POST", f"/internal/citizens/{nic}/alerts/{alert_id.strip()}/ack"
        )
        return result if isinstance(result, dict) else {"result": result}

    async def list_my_bookings() -> dict[str, Any]:
        """List the citizen's existing train and safari bookings."""
        rows = await internal_call(
            "citizen.bookings", "GET", "/internal/bookings", params={"user_ref": user_ref(nic)}
        )
        if isinstance(rows, dict) and "error" in rows:
            return rows
        return {"bookings": rows if isinstance(rows, list) else []}

    async def search_trains(
        origin: str,
        destination: str,
        date: str,
        pax: int = 1,
        travel_class: str | None = None,
    ) -> dict[str, Any]:
        """Find trains (including intermediate stops) with seats free for citizens."""
        args: dict[str, Any] = {
            "origin": origin,
            "destination": destination,
            "date": date,
            "pax": max(1, pax),
        }
        if travel_class:
            args["class"] = travel_class
        return await call("railways.search_trains", args)

    async def get_train_schedule(train_no: str) -> dict[str, Any]:
        """Get a train's full route stops, LKR fares by class, and upcoming runs."""
        return await call("railways.get_train_schedule", {"train_no": train_no})

    async def get_train_booking(booking_id: str) -> dict[str, Any]:
        """Check live status, coach, seat numbers, platform, and delay for a train booking."""
        return await call("railways.get_booking", {"booking_id": booking_id})

    async def list_parks() -> dict[str, Any]:
        """List Sri Lankan national parks (Yala, Udawalawe, Wilpattu, Horton Plains) and fees."""
        return await call("wildlife.list_parks", {})

    async def get_park_status(park: str = "yala", date: str | None = None) -> dict[str, Any]:
        """Live park blocks: open or closed and why (yala, udawalawe, wilpattu, or horton)."""
        return await call("wildlife.get_park_status", {"park": park, "date": date})

    async def search_slots(
        date: str, park: str = "yala", block: str | None = None
    ) -> dict[str, Any]:
        """Find safari slots on a date for a park (yala, udawalawe, wilpattu, horton)."""
        return await call("wildlife.search_slots", {"park": park, "date": date, "block": block})

    async def get_permit(permit_no: str) -> dict[str, Any]:
        """Inspect a safari permit's park, block status, date, session, and fee in LKR."""
        return await call("wildlife.get_permit", {"permit_no": permit_no})

    def book_seats(
        run_id: str,
        people: int,
        summary: str,
        companion_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Prepare a train booking for the citizen to confirm. Pass companion_names when
        booking for saved family members. summary is one plain sentence in the citizen's
        language with train, date, time, class, number of people, and LKR fare."""
        if not run_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "A valid train run_id is required."}
        if people < 1:
            return {"error": "VALIDATION_ERROR", "message": "At least 1 seat is required."}
        travellers = _resolve_travellers(nic, people, companion_names, conversation.companions)
        return propose(
            "railways.book_seats", {"run_id": run_id.strip(), "travellers": travellers}, summary
        )

    def rebook_train(booking_id: str, new_run_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing train booking onto another run for the citizen to confirm."""
        if not booking_id.strip() or not new_run_id.strip():
            return {
                "error": "VALIDATION_ERROR",
                "message": "Both booking_id and new_run_id are required.",
            }
        return propose(
            "railways.rebook_booking",
            {"booking_id": booking_id.strip(), "new_run_id": new_run_id.strip()},
            summary,
        )

    def book_permit(
        slot_id: str,
        people: int,
        summary: str,
        companion_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Prepare a safari permit (one jeep, 1-6 people) for the citizen to confirm. Pass
        companion_names when booking for saved family members. summary is one plain sentence
        in the citizen's language with park, block, date, session, people, and LKR fee."""
        if not slot_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "A valid safari slot_id is required."}
        if people < 1 or people > MAX_WILDLIFE_PAX:
            return {
                "error": "VALIDATION_ERROR",
                "message": f"A safari jeep permit supports 1 to {MAX_WILDLIFE_PAX} people.",
            }
        travellers = _resolve_travellers(nic, people, companion_names, conversation.companions)
        return propose(
            "wildlife.book_permit",
            {"slot_id": slot_id.strip(), "pax": people, "travellers": travellers},
            summary,
        )

    def reschedule_permit(permit_no: str, new_slot_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing safari permit to another open slot for confirmation."""
        if not permit_no.strip() or not new_slot_id.strip():
            return {
                "error": "VALIDATION_ERROR",
                "message": "Both permit_no and new_slot_id are required.",
            }
        return propose(
            "wildlife.reschedule_permit",
            {"permit_no": permit_no.strip(), "new_slot_id": new_slot_id.strip()},
            summary,
        )

    def cancel_booking(service: str, ref: str, summary: str) -> dict[str, Any]:
        """Prepare cancelling a booking for the citizen to confirm.
        service must be 'railways' or 'wildlife'. For railways, ref is booking_id; for wildlife, ref is permit_no."""
        normalized = service.strip().lower()
        if normalized not in ("railways", "wildlife"):
            return {
                "error": "VALIDATION_ERROR",
                "message": "service must be 'railways' or 'wildlife'.",
            }
        if not ref.strip():
            return {"error": "VALIDATION_ERROR", "message": "Booking reference is required."}
        if normalized == "railways":
            return propose("railways.cancel_booking", {"booking_id": ref.strip()}, summary)
        return propose("wildlife.cancel_permit", {"permit_no": ref.strip()}, summary)

    return [
        get_my_profile,
        acknowledge_alert,
        list_my_bookings,
        search_trains,
        get_train_schedule,
        get_train_booking,
        list_parks,
        get_park_status,
        search_slots,
        get_permit,
        book_seats,
        rebook_train,
        book_permit,
        reschedule_permit,
        cancel_booking,
    ]


async def _expire(now: float) -> None:
    for session_id, conversation in list(_conversations.items()):
        if now - conversation.last_seen > SESSION_SECONDS:
            del _conversations[session_id]
            await _sessions.delete_session(
                app_name=APP_NAME, user_id=f"citizen:{conversation.nic}", session_id=session_id
            )


async def _session(nic: str, session_id: str | None, now: float) -> tuple[str, Conversation]:
    user_id = f"citizen:{nic}"
    conversation = _conversations.get(session_id or "")
    if session_id and conversation is not None and conversation.nic == nic:
        stored = await _sessions.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )
        if stored is not None:
            conversation.last_seen = now
            return session_id, conversation
    created = await _sessions.create_session(app_name=APP_NAME, user_id=user_id)
    _conversations[created.id] = Conversation(nic=nic, last_seen=now)
    return created.id, _conversations[created.id]


async def citizen_turn(
    nic: str, message: str, language: str, session_id: str | None
) -> tuple[str, str, list[dict[str, str]], list[PendingBooking]]:
    if get_settings().citizen_model_provider == "gemini" and not get_settings().google_api_key:
        return (
            _fallback_text(language, "offline"),
            session_id or "offline",
            [],
            [],
        )
    now = time.monotonic()
    await _expire(now)
    active_id, conversation = await _session(nic, session_id, now)
    today_colombo = datetime.now(COLOMBO_TZ).strftime("%Y-%m-%d (%A)")
    trace: list[dict[str, str]] = []
    agent = LlmAgent(
        name="citizen_assistant",
        model=get_model("CITIZEN"),
        instruction=f"{INSTRUCTION}\n\nlanguage: {language}\ntoday: {today_colombo}",
        tools=_tools(nic, conversation, trace),
    )
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=_sessions)
    reply = ""
    try:
        async for event in runner.run_async(
            user_id=f"citizen:{nic}",
            session_id=active_id,
            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                reply = "".join(part.text or "" for part in event.content.parts)
    except Exception:
        logger.exception("Citizen assistant turn failed for session %s", active_id)
        return (
            _fallback_text(language, "error"),
            active_id,
            trace,
            list(conversation.pending.values()),
        )
    if not reply.strip():
        reply = _fallback_text(language, "pending_only" if conversation.pending else "empty")
    return reply, active_id, trace, list(conversation.pending.values())


def _pending(nic: str, session_id: str, booking_id: str) -> tuple[Conversation, PendingBooking]:
    conversation = _conversations.get(session_id)
    if conversation is None or conversation.nic != nic:
        raise CGError("NOT_FOUND", "This conversation has ended. Please ask again.")
    booking = conversation.pending.get(booking_id)
    if booking is None:
        raise CGError("NOT_FOUND", "This booking is no longer waiting for you")
    return conversation, booking


async def confirm_booking(nic: str, session_id: str, booking_id: str) -> dict[str, Any]:
    conversation, booking = _pending(nic, session_id, booking_id)
    del conversation.pending[booking_id]
    return await _tool(nic, booking.tool, booking.args)


def cancel_booking(nic: str, session_id: str, booking_id: str) -> None:
    conversation, _booking = _pending(nic, session_id, booking_id)
    del conversation.pending[booking_id]
