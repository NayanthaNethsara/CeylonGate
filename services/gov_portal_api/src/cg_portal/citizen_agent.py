import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref
from cg_common.models import get_model
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from cg_portal.clients import gateway

APP_NAME = "ceylongate-citizen"
INSTRUCTION = (Path(__file__).parent / "prompts" / "citizen.md").read_text()
SESSION_SECONDS = 30 * 60
_sessions = InMemorySessionService()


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


_conversations: dict[str, Conversation] = {}


async def _tool(nic: str, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    return await gateway("POST", f"/internal/citizen/tools/{tool}", json={"nic": nic, "args": args})


def _tools(nic: str, conversation: Conversation, trace: list[dict[str, str]]) -> list[Any]:
    async def call(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        trace.append({"name": tool, "kind": "mcp_tool"})
        try:
            return await _tool(nic, tool, args)
        except CGError as error:
            trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}

    def propose(tool: str, args: dict[str, Any], summary: str) -> dict[str, Any]:
        booking = PendingBooking(id=new_id("pbk"), tool=tool, args=args, summary=summary)
        conversation.pending[booking.id] = booking
        trace.append({"name": tool, "kind": "proposal"})
        return {"status": "waiting_for_citizen", "summary": summary}

    async def get_my_profile() -> dict[str, Any]:
        """Get the signed-in citizen's name, saved family companions, and unread alerts."""
        trace.append({"name": "citizen.profile", "kind": "internal"})
        profile = await gateway("GET", f"/internal/citizens/{nic}")
        alerts = await gateway("GET", f"/internal/citizens/{nic}/alerts")
        return {
            "name": profile["name"],
            "preferred_language": profile["preferred_language"],
            "companions": profile.get("companions", []),
            "alerts": alerts,
        }

    async def acknowledge_alert(alert_id: str) -> dict[str, Any]:
        """Mark a citizen alert as acknowledged after informing the citizen."""
        trace.append({"name": "citizen.ack_alert", "kind": "internal"})
        return await gateway("POST", f"/internal/citizens/{nic}/alerts/{alert_id}/ack")

    async def list_my_bookings() -> dict[str, Any]:
        """List the citizen's existing train and safari bookings."""
        trace.append({"name": "citizen.bookings", "kind": "internal"})
        rows = await gateway("GET", "/internal/bookings", params={"user_ref": user_ref(nic)})
        return {"bookings": rows}

    async def search_trains(
        origin: str, destination: str, date: str, pax: int = 1
    ) -> dict[str, Any]:
        """Find trains (including intermediate stops) with seats free for citizens."""
        return await call(
            "railways.search_trains",
            {"origin": origin, "destination": destination, "date": date, "pax": pax},
        )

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

    def book_seats(run_id: str, people: int, summary: str) -> dict[str, Any]:
        """Prepare a train booking for the citizen to confirm. summary is one plain sentence
        in the citizen's language with train, date, time, class and number of people."""
        travellers = [nic] + [f"{nic}-G{index}" for index in range(1, people)]
        return propose("railways.book_seats", {"run_id": run_id, "travellers": travellers}, summary)

    def rebook_train(booking_id: str, new_run_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing train booking onto another run for the citizen to confirm."""
        return propose(
            "railways.rebook_booking",
            {"booking_id": booking_id, "new_run_id": new_run_id},
            summary,
        )

    def book_permit(slot_id: str, people: int, summary: str) -> dict[str, Any]:
        """Prepare a safari permit (one jeep) for the citizen to confirm. summary is one
        plain sentence in the citizen's language with park, block, date, session and people."""
        return propose("wildlife.book_permit", {"slot_id": slot_id, "pax": people}, summary)

    def reschedule_permit(permit_no: str, new_slot_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing safari permit to another open slot for confirmation."""
        return propose(
            "wildlife.reschedule_permit",
            {"permit_no": permit_no, "new_slot_id": new_slot_id},
            summary,
        )

    def cancel_booking(service: str, ref: str, summary: str) -> dict[str, Any]:
        """Prepare cancelling a booking for the citizen to confirm.
        For railways, ref is booking_id; for wildlife, ref is permit_no."""
        if service == "railways":
            return propose("railways.cancel_booking", {"booking_id": ref}, summary)
        return propose("wildlife.cancel_permit", {"permit_no": ref}, summary)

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
            "The assistant is not available right now. Please try again later.",
            session_id or "offline",
            [],
            [],
        )
    now = time.monotonic()
    await _expire(now)
    active_id, conversation = await _session(nic, session_id, now)
    trace: list[dict[str, str]] = []
    agent = LlmAgent(
        name="citizen_assistant",
        model=get_model("CITIZEN"),
        instruction=f"{INSTRUCTION}\n\nlanguage: {language}",
        tools=_tools(nic, conversation, trace),
    )
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=_sessions)
    reply = ""
    async for event in runner.run_async(
        user_id=f"citizen:{nic}",
        session_id=active_id,
        new_message=types.Content(role="user", parts=[types.Part(text=message)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = "".join(part.text or "" for part in event.content.parts)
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
