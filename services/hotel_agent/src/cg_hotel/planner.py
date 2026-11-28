from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import new_id
from pydantic import BaseModel

from cg_hotel import gateway_client, rooms
from cg_hotel.signing import verify_outcome_jws

PROMPT = (Path(__file__).parent / "prompts" / "concierge.md").read_text()

DEFAULT_TRAVELLERS = [
    {"document_no": "C01X338815", "name": "Anna Müller"},
    {"document_no": "C01X561203", "name": "Jonas Müller"},
    {"document_no": "C01X449271", "name": "Lena Müller"},
]


class PlanItem(BaseModel):
    source: Literal["hotel", "railways", "wildlife", "immigration"]
    title: str
    detail: str
    adapted_note: str | None = None


class ProtocolTraceItem(BaseModel):
    name: str
    kind: Literal["a2a", "mcp_resource", "mcp_tool"]
    detail: str
    status: Literal["ok", "error"] = "ok"


class TravellerStatus(BaseModel):
    traveller: str
    status: str
    eta_no: str | None = None
    verified: bool = False


class TaskStatusView(BaseModel):
    task_id: str
    skill: str
    state: str
    status_message: str | None = None
    travellers: list[TravellerStatus] = []


class BookingRecord(BaseModel):
    source: Literal["hotel", "railways", "wildlife"]
    reference: str
    summary: str


class ConsentSummary(BaseModel):
    request_id: str
    consent_url: str
    status: str
    consent_id: str | None = None


class TripStateOut(BaseModel):
    session_id: str
    reply: str
    plan: list[PlanItem]
    consent: ConsentSummary | None = None
    bookings: list[BookingRecord]
    tasks: list[TaskStatusView]
    tool_trace: list[ProtocolTraceItem]


@dataclass
class TripSession:
    session_id: str
    user_id: str
    plan: list[PlanItem] = field(default_factory=list)
    hotel_ref: str | None = None
    run_id: str | None = None
    slot_id: str | None = None
    arrival_date: str | None = None
    departure_date: str | None = None
    traveller_tokens: list[str] = field(default_factory=list)
    consent_request_id: str | None = None
    consent_url: str | None = None
    consent_status: str = "pending"
    consent_id: str | None = None
    bookings: list[BookingRecord] = field(default_factory=list)
    tasks: dict[str, TaskStatusView] = field(default_factory=dict)
    tool_trace: list[ProtocolTraceItem] = field(default_factory=list)
    executed: bool = False


_sessions: dict[str, TripSession] = {}


def reset_sessions() -> None:
    _sessions.clear()


def get_or_create_session(session_id: str | None, user_id: str) -> TripSession:
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    sid = session_id or new_id("ses")
    session = TripSession(session_id=sid, user_id=user_id)
    _sessions[sid] = session
    return session


def get_session(session_id: str) -> TripSession:
    session = _sessions.get(session_id)
    if session is None:
        raise CGError("NOT_FOUND", "Trip session not found")
    return session


def update_task_from_webhook(task_id: str, state: str, status_message: str | None) -> bool:
    for session in _sessions.values():
        if task_id in session.tasks:
            task = session.tasks[task_id]
            task.state = state
            if status_message is not None:
                task.status_message = status_message
            return True
    return False


def _to_out(session: TripSession, reply: str) -> TripStateOut:
    consent = (
        ConsentSummary(
            request_id=session.consent_request_id,
            consent_url=session.consent_url or "",
            status=session.consent_status,
            consent_id=session.consent_id,
        )
        if session.consent_request_id
        else None
    )
    return TripStateOut(
        session_id=session.session_id,
        reply=reply,
        plan=session.plan,
        consent=consent,
        bookings=session.bookings,
        tasks=list(session.tasks.values()),
        tool_trace=session.tool_trace,
    )


async def _polish_reply(fallback: str) -> str:
    settings = get_settings()
    if not settings.google_api_key:
        return fallback
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.google_api_key)
        response = await client.aio.models.generate_content(
            model=settings.partner_model,
            contents=(
                "Rewrite this concise itinerary summary warmly for the guest without changing "
                f"any dates, block numbers, train numbers, or prices:\n\n{fallback}"
            ),
            config=types.GenerateContentConfig(system_instruction=PROMPT, temperature=0.2),
        )
        return (response.text or "").strip() or fallback
    except Exception:
        return fallback


async def plan_trip(session: TripSession, message: str) -> TripStateOut:
    today = date.today()
    train_day = today + timedelta(days=1)
    safari_day = today + timedelta(days=2)
    departure_day = today + timedelta(days=6)
    pax = 3

    agent_tok = await gateway_client.agent_token()

    park_status = await gateway_client.call_mcp(
        "wildlife.get_park_status",
        {"park": "yala", "date": safari_day.isoformat()},
        agent_tok,
    )
    session.tool_trace.append(
        ProtocolTraceItem(
            name="wildlife.get_park_status",
            kind="mcp_tool",
            detail=f"Checked Yala status for {safari_day.isoformat()}",
        )
    )
    closed_blocks = {
        block["block_id"]: block
        for block in park_status.get("blocks", [])
        if block.get("status") == "closed"
    }

    slots_res = await gateway_client.call_mcp(
        "wildlife.search_slots",
        {"park": "yala", "date": safari_day.isoformat(), "pax": pax},
        agent_tok,
    )
    session.tool_trace.append(
        ProtocolTraceItem(
            name="wildlife.search_slots",
            kind="mcp_tool",
            detail=f"Searched open Yala safari slots on {safari_day.isoformat()}",
        )
    )
    open_slots = [
        slot
        for slot in slots_res.get("slots", [])
        if slot["block_id"] not in closed_blocks and slot.get("available_for_you", 0) > 0
    ]
    chosen_slot = next(
        (
            slot
            for slot in open_slots
            if slot["block_id"] == "yala-b5" and slot["session"] == "morning"
        ),
        None,
    ) or (open_slots[0] if open_slots else None)
    if chosen_slot is None:
        raise CGError("NO_PARTNER_AVAILABILITY", "No open Yala safari slots are available")

    trains_res = await gateway_client.call_mcp(
        "railways.search_trains",
        {
            "origin": "Kandy",
            "destination": "Ella",
            "date": train_day.isoformat(),
            "pax": pax,
            "travel_class": "first",
        },
        agent_tok,
    )
    session.tool_trace.append(
        ProtocolTraceItem(
            name="railways.search_trains",
            kind="mcp_tool",
            detail=f"Searched Kandy to Ella trains for {train_day.isoformat()}",
        )
    )
    runs = [run for run in trains_res.get("runs", []) if run.get("available_for_you", 0) >= pax]
    chosen_run = next((run for run in runs if run["train_no"] == "1005"), None) or (
        runs[0] if runs else None
    )
    if chosen_run is None:
        raise CGError("NO_PARTNER_AVAILABILITY", "No Kandy to Ella train seats are available")

    held = rooms.hold_rooms(
        guest_name=DEFAULT_TRAVELLERS[0]["name"],
        check_in=train_day.isoformat(),
        check_out=departure_day.isoformat(),
        guest_count=pax,
    )

    adapted_note: str | None = None
    if "yala-b1" in closed_blocks:
        reason = closed_blocks["yala-b1"].get("reason") or "park closure"
        adapted_note = (
            f"Yala Block 1 is closed ({reason}), so {chosen_slot['block_id']} is selected instead."
        )

    seat_class = chosen_run.get("class", "first")
    depart_hhmm = chosen_run["depart_time"][:5]
    traveller_names = ", ".join(t["name"] for t in DEFAULT_TRAVELLERS)
    consent_items = [
        {
            "action": "railways.book_seats",
            "label": f"Book {pax} train seats",
            "detail": (
                f"Kandy to Ella · {train_day.isoformat()} · {depart_hhmm} · {seat_class} class"
            ),
            "pax": pax,
            "run_id": chosen_run["run_id"],
        },
        {
            "action": "wildlife.book_permit",
            "label": "Book a Yala safari permit",
            "detail": (
                f"{chosen_slot['block_id']} · {safari_day.isoformat()} · "
                f"{chosen_slot['session']} · {pax} people"
            ),
            "pax": pax,
            "slot_id": chosen_slot["slot_id"],
        },
        {
            "action": "immigration.eta_application",
            "label": "Apply for travel authorisation (ETA)",
            "detail": f"{traveller_names} · {train_day.isoformat()} to {departure_day.isoformat()}",
            "pax": pax,
        },
    ]

    consent = await gateway_client.create_consent_request(
        purpose=f"5-day Sri Lanka trip: {message[:100]}",
        items=consent_items,
        travellers=DEFAULT_TRAVELLERS,
    )

    session.hotel_ref = held.booking_ref
    session.run_id = chosen_run["run_id"]
    session.slot_id = chosen_slot["slot_id"]
    session.arrival_date = train_day.isoformat()
    session.departure_date = departure_day.isoformat()
    session.traveller_tokens = [item["token"] for item in consent["traveller_tokens"]]
    session.consent_request_id = consent["consent_request_id"]
    session.consent_url = consent["consent_url"]
    session.consent_status = "pending"
    session.consent_id = None
    session.executed = False
    session.bookings = []
    session.tasks = {}
    session.plan = [
        PlanItem(
            source="hotel",
            title=f"{held.property_name} · Room hold {held.booking_ref}",
            detail=f"{held.check_in} to {held.check_out} · {pax} guests",
        ),
        PlanItem(
            source="railways",
            title=f"Train {chosen_run['train_no']} {chosen_run['name']} · Kandy to Ella",
            detail=f"{train_day.isoformat()} at {depart_hhmm} · {pax} {seat_class} class seats",
        ),
        PlanItem(
            source="wildlife",
            title=f"Yala Safari · {chosen_slot['block_id']}",
            detail=f"{safari_day.isoformat()} · {chosen_slot['session']} · {pax} guests",
            adapted_note=adapted_note,
        ),
        PlanItem(
            source="immigration",
            title="Tourist ETA applications (3 travellers)",
            detail="Anna, Jonas and Lena Müller · outcomes verified by government",
        ),
    ]

    summary_lines = [
        (
            "I prepared your 5-day Sri Lanka itinerary and held your room at "
            f"Cinnamon Life Colombo ({held.booking_ref})."
        ),
        (
            f"Railways: {chosen_run['train_no']} {chosen_run['name']} from Kandy to Ella "
            f"on {train_day.isoformat()} at {depart_hhmm}."
        ),
        (
            f"Wildlife: Yala {chosen_slot['block_id']} ({chosen_slot['session']}) "
            f"on {safari_day.isoformat()}." + (f" {adapted_note}" if adapted_note else "")
        ),
        "Immigration: ETA applications for Anna, Jonas and Lena Müller are ready to submit.",
        (
            "Next step: open the government consent link to allow these three actions, "
            "then click Complete bookings."
        ),
    ]
    reply = await _polish_reply("\n\n".join(summary_lines))
    return _to_out(session, reply)


def _extract_task(rpc: dict[str, Any]) -> dict[str, Any]:
    result = rpc.get("result", {})
    return dict(result.get("task", result))


def _task_state_label(raw_state: str) -> str:
    return {
        "TASK_STATE_SUBMITTED": "submitted",
        "TASK_STATE_WORKING": "working",
        "TASK_STATE_INPUT_REQUIRED": "input-required",
        "TASK_STATE_COMPLETED": "completed",
        "TASK_STATE_REJECTED": "rejected",
    }.get(raw_state, raw_state.lower())


def _status_text(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        if "text" in part:
            return str(part["text"])
    return None


async def _parse_travellers(task: dict[str, Any]) -> list[TravellerStatus]:
    artifacts = task.get("artifacts", [])
    if not artifacts:
        return []
    data = artifacts[-1].get("parts", [{}])[0].get("data", {})
    results: list[TravellerStatus] = []
    for item in data.get("travellers", []):
        verified = False
        token = item.get("outcome_jws")
        if token:
            await verify_outcome_jws(token)
            verified = True
        results.append(
            TravellerStatus(
                traveller=str(item.get("traveller", "")),
                status=str(item.get("status", "pending")),
                eta_no=item.get("eta_no"),
                verified=verified,
            )
        )
    return results


async def execute_approved_trip(session: TripSession, guest_token: str) -> TripStateOut:
    if not session.consent_request_id:
        raise CGError("VALIDATION_ERROR", "Ask the concierge to plan a trip first")
    consent_view = await gateway_client.read_consent_request(
        session.consent_request_id, guest_token
    )
    session.consent_status = str(consent_view["status"])
    session.consent_id = consent_view.get("consent_id")
    if session.consent_status != "approved" or not session.consent_id:
        raise CGError(
            "CONSENT_REQUIRED",
            f"Consent is currently {session.consent_status}. Approve it on CeylonGate first.",
        )
    if session.executed:
        return _to_out(session, "Your bookings and ETA submission are already in place.")

    obo = await gateway_client.obo_token(guest_token)
    if session.hotel_ref:
        rooms.confirm_booking(session.hotel_ref)
        session.bookings.append(
            BookingRecord(
                source="hotel",
                reference=session.hotel_ref,
                summary=(
                    f"Cinnamon Life Colombo ({session.arrival_date} to {session.departure_date})"
                ),
            )
        )

    seats = await gateway_client.call_mcp(
        "railways.book_seats",
        {
            "run_id": session.run_id,
            "travellers": session.traveller_tokens,
            "idempotency_key": f"{session.session_id}-train",
        },
        obo,
        consent_id=session.consent_id,
    )
    session.tool_trace.append(
        ProtocolTraceItem(
            name="railways.book_seats",
            kind="mcp_tool",
            detail=f"Booked {seats['seats']} seats (PNR {seats['pnr']})",
        )
    )
    session.bookings.append(
        BookingRecord(
            source="railways",
            reference=str(seats["pnr"]),
            summary=f"Kandy to Ella · {seats['seats']} seats",
        )
    )

    permit = await gateway_client.call_mcp(
        "wildlife.book_permit",
        {
            "slot_id": session.slot_id,
            "pax": len(session.traveller_tokens),
            "travellers": session.traveller_tokens,
            "idempotency_key": f"{session.session_id}-safari",
        },
        obo,
        consent_id=session.consent_id,
    )
    session.tool_trace.append(
        ProtocolTraceItem(
            name="wildlife.book_permit",
            kind="mcp_tool",
            detail=f"Issued Yala safari permit {permit['permit_no']}",
        )
    )
    session.bookings.append(
        BookingRecord(
            source="wildlife",
            reference=str(permit["permit_no"]),
            summary=f"Yala safari · {len(session.traveller_tokens)} guests",
        )
    )

    submitted = await gateway_client.a2a_send(
        {
            "skill": "eta_application",
            "travellers": session.traveller_tokens,
            "arrival_date": session.arrival_date,
            "departure_date": session.departure_date,
            "purpose": "tourism",
        },
        obo,
        consent_id=session.consent_id,
    )
    task = _extract_task(submitted)
    session.tool_trace.append(
        ProtocolTraceItem(
            name="eta_application",
            kind="a2a",
            detail=f"Submitted ETA task {task['id']}",
        )
    )

    if task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED":
        proof = rooms.find_booking_for_query(session.hotel_ref)
        answered = await gateway_client.a2a_send(
            proof,
            obo,
            task_id=task["id"],
            context_id=task.get("contextId"),
        )
        task = _extract_task(answered)
        session.tool_trace.append(
            ProtocolTraceItem(
                name="proof_of_accommodation",
                kind="a2a",
                detail=f"Answered accommodation check automatically with {proof['booking_ref']}",
            )
        )

    session.tasks[task["id"]] = TaskStatusView(
        task_id=task["id"],
        skill="eta_application",
        state=_task_state_label(task["status"]["state"]),
        status_message=_status_text(task),
        travellers=await _parse_travellers(task),
    )
    session.executed = True
    status_msg = _status_text(task) or "in progress"
    return _to_out(
        session,
        f"Booked train ({seats['pnr']}), Yala permit ({permit['permit_no']}), "
        f"and submitted ETA applications ({status_msg}).",
    )


async def refresh_session_status(session: TripSession, guest_token: str) -> TripStateOut:
    if session.consent_request_id and session.consent_status == "pending":
        try:
            view = await gateway_client.read_consent_request(
                session.consent_request_id, guest_token
            )
            session.consent_status = str(view["status"])
            session.consent_id = view.get("consent_id")
        except CGError:
            pass
    if session.tasks:
        obo = await gateway_client.obo_token(guest_token)
        for task_id in list(session.tasks):
            rpc = await gateway_client.a2a_get_task(task_id, obo)
            task = _extract_task(rpc)
            session.tasks[task_id] = TaskStatusView(
                task_id=task_id,
                skill=session.tasks[task_id].skill,
                state=_task_state_label(task["status"]["state"]),
                status_message=_status_text(task),
                travellers=await _parse_travellers(task),
            )
    return _to_out(session, "Updated live status.")
