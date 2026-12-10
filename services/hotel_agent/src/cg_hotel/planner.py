import logging
import secrets
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from cg_hotel import fleet, gateway_client, rooms
from cg_hotel.ai import generate_structured
from cg_hotel.errors import HotelError
from cg_hotel.signing import verify_outcome_jws
from cg_hotel.trip import TripRequest, understand

logger = logging.getLogger(__name__)
PROMPT = (Path(__file__).parent / "prompts" / "concierge.md").read_text()

BLOCKS = ["yala-b1", "yala-b5", "yala-b2", "yala-b3", "yala-b4"]

GUEST_PARTY = [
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
    kind: Literal["a2a", "mcp_resource", "mcp_tool", "fleet"]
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
    source: Literal["hotel", "railways", "wildlife", "fleet"]
    reference: str
    summary: str
    # What the government told us since booking: "booked", "disrupted", "refund_requested",
    # "refund_approved" or "refund_rejected", with a line for the guest.
    status: str = "booked"
    notice: str | None = None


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
    request: TripRequest | None = None
    plan: list[PlanItem] = field(default_factory=list)
    include_eta: bool = True
    hotel_ref: str | None = None
    run_id: str | None = None
    chosen_run: dict[str, Any] | None = None
    fleet_ride_id: str | None = None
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
    sid = session_id or f"ses_{secrets.token_hex(8)}"
    session = TripSession(session_id=sid, user_id=user_id)
    _sessions[sid] = session
    return session


def get_session(session_id: str) -> TripSession:
    session = _sessions.get(session_id)
    if session is None:
        raise HotelError("NOT_FOUND", "Trip session not found")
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


def _disruption_notice(data: dict[str, Any]) -> str:
    when = data.get("service_date", "")
    why = f" ({data['reason']})" if data.get("reason") else ""
    if data.get("action") == "delay_run":
        return (
            f"The train on {when} is running about {data.get('delay_minutes') or 0} minutes "
            f"late{why}. The seats stand; we will adjust the pickup."
        )
    if data.get("action") == "retime_train":
        return (
            f"The train on {when} now leaves at {data.get('depart_time')} (was "
            f"{data.get('was_depart_time')}). The seats stand; we will adjust the pickup."
        )
    if data.get("service") == "railways":
        return (
            f"The train on {when} was cancelled{why}. We can rebook the seats or cancel them; "
            "tell us which."
        )
    return (
        f"The safari block was closed on {when}{why}. We can move the safari to an open block "
        "or ask the Department of Wildlife Conservation for a refund."
    )


def apply_booking_event(event_type: str, data: dict[str, Any]) -> bool:
    """A signed government webhook about a booking we made: a closure, cancellation, delay or
    new timetable that hit it, the lifting of a closure or cancellation, or the warden's
    decision on a refund we asked for. Marks the booking for the guest."""
    reference = str(data.get("ref") or data.get("permit_no") or "")
    if not reference:
        return False
    updated = False
    for session in _sessions.values():
        for booking in session.bookings:
            if booking.reference != reference:
                continue
            if event_type == "booking.disrupted":
                # A late train or a new timetable leaves the seats standing: a notice only.
                if data.get("action") not in ("delay_run", "retime_train"):
                    booking.status = "disrupted"
                booking.notice = _disruption_notice(data)
            elif event_type == "booking.restored":
                if booking.status != "disrupted":
                    continue
                booking.status = "booked"
                booking.notice = (
                    "The train is running again; the seats stand."
                    if data.get("service") == "railways"
                    else "The safari block is open again; the permit stands."
                )
            elif event_type == "refund.decided":
                approved = data.get("status") == "approved"
                booking.status = "refund_approved" if approved else "refund_rejected"
                booking.notice = (
                    "The warden approved the refund."
                    if approved
                    else f"The warden rejected the refund: {data.get('note') or 'no reason given'}."
                )
            else:
                continue
            updated = True
    return updated


async def request_closure_refund(session: TripSession, reference: str) -> TripStateOut:
    """Ask the government for a refund on a safari permit whose block was closed. The warden
    decides; the answer comes back as a signed refund.decided webhook."""
    booking = next((item for item in session.bookings if item.reference == reference), None)
    if booking is None or booking.source != "wildlife":
        raise HotelError("NOT_FOUND", "Safari booking not found")
    if booking.status != "disrupted":
        raise HotelError("CONFLICT", "Only a safari on a closed block can be refunded")
    refund = await gateway_client.call_mcp(
        "wildlife.request_closure_refund",
        {"permit_no": reference, "reason": "Block closed on the safari date"},
        await gateway_client.agent_token(),
    )
    _trace(
        session,
        "wildlife.request_closure_refund",
        "mcp_tool",
        f"Refund {refund.get('refund_id', '')} sent to the warden",
    )
    booking.status = "refund_requested"
    booking.notice = "Refund requested. The warden decides; we will update this booking."
    return _to_out(session, booking.notice)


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


class Reply(BaseModel):
    text: str


async def _write_reply(facts: str) -> str:
    written = await generate_structured(
        PROMPT,
        "Write the reply to the guest from these facts. Keep every date, block, train number "
        f"and reference exactly as given.\n\n{facts}",
        Reply,
    )
    return written.text.strip() if written and written.text.strip() else facts


def _block_number(block_id: str) -> str:
    return block_id.removeprefix("yala-b")


def choose_slot(
    slots: list[dict[str, Any]],
    closed: dict[str, dict[str, Any]],
    request: TripRequest,
) -> tuple[dict[str, Any] | None, str | None]:
    wanted = f"yala-b{request.preferred_block}" if request.preferred_block else BLOCKS[0]
    order = [wanted, *[block for block in BLOCKS if block != wanted]]

    def rank(slot: dict[str, Any]) -> tuple[int, int]:
        return (slot["session"] != request.safari_session, order.index(slot["block_id"]))

    open_slots = sorted(
        (
            slot
            for slot in slots
            if slot["block_id"] in order
            and slot["block_id"] not in closed
            and slot["available_for_you"] > 0
        ),
        key=rank,
    )
    if not open_slots:
        return None, None
    chosen = open_slots[0]
    reasons = []
    if chosen["block_id"] != wanted:
        if wanted in closed:
            why = closed[wanted].get("reason") or "a closure"
            reasons.append(f"Yala Block {_block_number(wanted)} is closed ({why})")
        else:
            reasons.append(f"Yala Block {_block_number(wanted)} has no jeeps left")
    if chosen["session"] != request.safari_session:
        reasons.append(f"the {request.safari_session} safari is full")
    if not reasons:
        return chosen, None
    reason = " and ".join(reasons)
    return chosen, (
        f"{reason[0].upper()}{reason[1:]}, so I chose Block "
        f"{_block_number(chosen['block_id'])} in the {chosen['session']} instead."
    )


def choose_run(
    runs: list[dict[str, Any]], request: TripRequest
) -> tuple[dict[str, Any] | None, str | None]:
    def in_window(run: dict[str, Any]) -> bool:
        hour = int(run["depart_time"][:2])
        return 7 <= hour < 12 if request.train_time == "morning" else hour >= 12

    ordered = sorted(runs, key=lambda run: (not in_window(run), run["depart_time"]))
    if not ordered:
        return None, None
    ideal = ordered[0]
    chosen = next(
        (
            run
            for run in ordered
            if run.get("status", "running") == "running" and run["available_for_you"] >= request.pax
        ),
        None,
    )
    if chosen is None or chosen is ideal:
        return chosen, None
    problem = (
        "is cancelled"
        if ideal.get("status") == "cancelled"
        else f"has no {request.travel_class} class seats left for {request.pax}"
    )
    return chosen, (
        f"The {ideal['depart_time'][:5]} {ideal['name']} {problem}, so I chose the "
        f"{chosen['depart_time'][:5]} {chosen['name']}."
    )


def _trace(session: TripSession, name: str, kind: str, detail: str) -> None:
    session.tool_trace.append(ProtocolTraceItem(name=name, kind=kind, detail=detail))


def _today() -> date:
    return date.today()


async def plan_trip(
    session: TripSession, message: str, guest_token: str, today: date | None = None
) -> TripStateOut:
    day = today or _today()
    previous = session.request or TripRequest(pax=len(GUEST_PARTY), arrival_date=day + timedelta(1))
    request = await understand(message, previous, day)
    notes: list[str] = []
    if request.pax > len(GUEST_PARTY):
        notes.append(
            f"Your booking lists {len(GUEST_PARTY)} travellers, so I planned for "
            f"{len(GUEST_PARTY)}."
        )
        request = replace(request, pax=len(GUEST_PARTY))
    travellers = GUEST_PARTY[: request.pax]
    agent_tok = await gateway_client.agent_token()

    chosen_slot: dict[str, Any] | None = None
    slot_note: str | None = None
    if request.include_safari:
        safari_day = request.safari_date.isoformat()
        park = await gateway_client.call_mcp(
            "wildlife.get_park_status", {"park": "yala", "date": safari_day}, agent_tok
        )
        _trace(session, "wildlife.get_park_status", "mcp_tool", f"Yala status for {safari_day}")
        closed = {
            block["block_id"]: block
            for block in park.get("blocks", [])
            if block.get("status") == "closed"
        }
        slots = await gateway_client.call_mcp(
            "wildlife.search_slots",
            {"park": "yala", "date": safari_day, "pax": request.pax},
            agent_tok,
        )
        _trace(session, "wildlife.search_slots", "mcp_tool", f"Yala slots on {safari_day}")
        chosen_slot, slot_note = choose_slot(slots.get("slots", []), closed, request)
        if chosen_slot is None:
            raise HotelError(
                "NO_PARTNER_AVAILABILITY", f"No open Yala safari jeeps on {safari_day}"
            )

    chosen_run: dict[str, Any] | None = None
    run_note: str | None = None
    if request.include_train:
        train_day = request.arrival_date.isoformat()
        trains = await gateway_client.call_mcp(
            "railways.search_trains",
            {
                "origin": "Kandy",
                "destination": "Ella",
                "date": train_day,
                "pax": request.pax,
                "travel_class": request.travel_class,
            },
            agent_tok,
        )
        _trace(session, "railways.search_trains", "mcp_tool", f"Kandy to Ella on {train_day}")
        chosen_run, run_note = choose_run(trains.get("runs", []), request)
        if chosen_run is None:
            raise HotelError(
                "NO_PARTNER_AVAILABILITY",
                f"No {request.travel_class} class seats from Kandy to Ella on {train_day}",
            )

    held = rooms.hold_rooms(
        guest_name=travellers[0]["name"],
        check_in=request.arrival_date.isoformat(),
        check_out=request.departure_date.isoformat(),
        guest_count=request.pax,
    )
    names = ", ".join(traveller["name"] for traveller in travellers)
    plan = [
        PlanItem(
            source="hotel",
            title=f"{held.property_name} · Room hold {held.booking_ref}",
            detail=f"{held.check_in} to {held.check_out} · {request.pax} guests",
        )
    ]
    items: list[dict[str, Any]] = []
    facts = [
        f"Room held at {held.property_name} ({held.booking_ref}) from {held.check_in} "
        f"to {held.check_out}.",
        *notes,
    ]
    if chosen_run is not None:
        depart = chosen_run["depart_time"][:5]
        when = f"{request.arrival_date.isoformat()} at {depart}"
        plan.append(
            PlanItem(
                source="railways",
                title=f"Train {chosen_run['train_no']} {chosen_run['name']} · Kandy to Ella",
                detail=f"{when} · {request.pax} {request.travel_class} class seats",
                adapted_note=run_note,
            )
        )
        items.append(
            {
                "action": "railways.book_seats",
                "label": f"Book {request.pax} train seats",
                "detail": f"Kandy to Ella · {when} · {request.travel_class} class",
                "pax": request.pax,
                "run_id": chosen_run["run_id"],
            }
        )
        facts.append(
            f"Train {chosen_run['train_no']} {chosen_run['name']}, Kandy to Ella, {when}."
            + (f" {run_note}" if run_note else "")
        )
    if chosen_slot is not None:
        block = f"Block {_block_number(chosen_slot['block_id'])}"
        when = f"{request.safari_date.isoformat()} · {chosen_slot['session']}"
        plan.append(
            PlanItem(
                source="wildlife",
                title=f"Yala safari · {block}",
                detail=f"{when} · {request.pax} guests",
                adapted_note=slot_note,
            )
        )
        items.append(
            {
                "action": "wildlife.book_permit",
                "label": "Book a Yala safari permit",
                "detail": f"{block} · {when} · {request.pax} people",
                "pax": request.pax,
                "slot_id": chosen_slot["slot_id"],
            }
        )
        facts.append(f"Yala safari in {block}, {when}." + (f" {slot_note}" if slot_note else ""))
    if request.include_eta:
        window = f"{request.arrival_date.isoformat()} to {request.departure_date.isoformat()}"
        plan.append(
            PlanItem(
                source="immigration",
                title=f"Tourist ETA applications ({request.pax} travellers)",
                detail=f"{names} · decided by the Department of Immigration",
            )
        )
        items.append(
            {
                "action": "immigration.eta_application",
                "label": "Apply for travel authorisation (ETA)",
                "detail": f"{names} · {window}",
                "pax": request.pax,
            }
        )
        facts.append(f"ETA applications for {names} are ready to submit.")

    session.request = request
    session.plan = plan
    session.hotel_ref = held.booking_ref
    session.run_id = chosen_run["run_id"] if chosen_run else None
    session.chosen_run = chosen_run
    session.fleet_ride_id = None
    session.slot_id = chosen_slot["slot_id"] if chosen_slot else None
    session.arrival_date = request.arrival_date.isoformat()
    session.departure_date = request.departure_date.isoformat()
    session.include_eta = request.include_eta
    session.consent_request_id = None
    session.consent_url = None
    session.consent_status = "pending"
    session.consent_id = None
    session.traveller_tokens = []
    session.executed = False
    session.bookings = []
    session.tasks = {}
    if items:
        consent = await gateway_client.create_consent_request(
            purpose=f"{request.days}-day Sri Lanka trip for {request.pax}",
            items=items,
            travellers=travellers,
            obo=await gateway_client.obo_token(guest_token),
        )
        session.traveller_tokens = [item["token"] for item in consent["traveller_tokens"]]
        session.consent_request_id = consent["consent_request_id"]
        session.consent_url = consent["consent_url"]
        facts.append(
            "Next step: approve these government items on the CeylonGate consent page, "
            "then choose Complete bookings."
        )
    return _to_out(session, await _write_reply("\n".join(facts)))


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
        raise HotelError("VALIDATION_ERROR", "Ask the concierge to plan a trip first")
    obo = await gateway_client.obo_token(guest_token)
    consent_view = await gateway_client.read_consent_request(session.consent_request_id, obo)
    session.consent_status = str(consent_view["status"])
    session.consent_id = consent_view.get("consent_id")
    if session.consent_status != "approved" or not session.consent_id:
        raise HotelError(
            "CONSENT_REQUIRED",
            f"Consent is currently {session.consent_status}. Approve it on CeylonGate first.",
        )
    if session.executed:
        return _to_out(session, "Your bookings and ETA submission are already in place.")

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

    done: list[str] = []
    if session.run_id:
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
        _trace(
            session,
            "railways.book_seats",
            "mcp_tool",
            f"Booked {seats['seats']} seats (PNR {seats['pnr']})",
        )
        session.bookings.append(
            BookingRecord(
                source="railways",
                reference=str(seats["pnr"]),
                summary=f"Kandy to Ella · {seats['seats']} seats",
            )
        )
        done.append(f"train ({seats['pnr']})")
        transfer = await _book_fleet_transfer(session)
        if transfer:
            done.append(f"fleet pickup at {transfer}")

    if session.slot_id:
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
        _trace(
            session,
            "wildlife.book_permit",
            "mcp_tool",
            f"Issued Yala safari permit {permit['permit_no']}",
        )
        session.bookings.append(
            BookingRecord(
                source="wildlife",
                reference=str(permit["permit_no"]),
                summary=f"Yala safari · {len(session.traveller_tokens)} guests",
            )
        )
        done.append(f"Yala permit ({permit['permit_no']})")

    if session.include_eta:
        task = await _submit_eta(session, obo)
        done.append(f"ETA applications ({_status_text(task) or 'in progress'})")

    session.executed = True
    return _to_out(session, f"Done: {', '.join(done)}.")


async def _book_fleet_transfer(session: TripSession) -> str | None:
    if not session.run_id:
        return None
    try:
        ride = await fleet.book_trip_transfer(
            session.chosen_run, session.run_id, len(session.traveller_tokens), session.user_id
        )
    except HotelError as error:
        session.tool_trace.append(
            ProtocolTraceItem(
                name="fleet.book_transfer", kind="fleet", detail=error.message, status="error"
            )
        )
        return None
    session.fleet_ride_id = ride.ride_id
    summary_text = fleet.summary(ride)
    _trace(session, "fleet.book_transfer", "fleet", summary_text)
    session.bookings.append(
        BookingRecord(source="fleet", reference=ride.ride_id, summary=summary_text)
    )
    return ride.pickup_at or "time to be confirmed"


def _refresh_fleet_transfer(session: TripSession) -> None:
    if not session.fleet_ride_id:
        return
    try:
        ride = fleet.to_out(fleet.get_ride(session.fleet_ride_id, session.user_id))
    except HotelError:
        return
    summary_text = fleet.summary(ride)
    for booking in session.bookings:
        if booking.source == "fleet" and booking.summary != summary_text:
            booking.summary = summary_text
            _trace(session, "fleet.refresh_transfer", "fleet", summary_text)


async def _submit_eta(session: TripSession, obo: str) -> dict[str, Any]:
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
    _trace(session, "eta_application", "a2a", f"Submitted ETA task {task['id']}")
    if task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED":
        task = await answer_government_request(session, task, obo)
    session.tasks[task["id"]] = TaskStatusView(
        task_id=task["id"],
        skill="eta_application",
        state=_task_state_label(task["status"]["state"]),
        status_message=_status_text(task),
        travellers=await _parse_travellers(task),
    )
    return task


def _requested(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        data = part.get("data")
        if isinstance(data, dict) and data.get("request"):
            return str(data["request"])
    return None


async def answer_government_request(
    session: TripSession, task: dict[str, Any], obo: str
) -> dict[str, Any]:
    if _requested(task) != "proof_of_accommodation":
        return task
    proof = rooms.find_booking_for_query(session.hotel_ref)
    answered = await gateway_client.a2a_send(
        proof, obo, task_id=task["id"], context_id=task.get("contextId")
    )
    _trace(
        session,
        "proof_of_accommodation",
        "a2a",
        f"Answered the accommodation check from hotel records ({proof['booking_ref']})",
    )
    return _extract_task(answered)


async def refresh_session_status(session: TripSession, guest_token: str) -> TripStateOut:
    if session.consent_request_id and session.consent_status == "pending":
        try:
            view = await gateway_client.read_consent_request(
                session.consent_request_id, await gateway_client.obo_token(guest_token)
            )
            session.consent_status = str(view["status"])
            session.consent_id = view.get("consent_id")
        except HotelError as error:
            logger.warning("consent status refresh failed: %s", error.code)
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
    _refresh_fleet_transfer(session)
    return _to_out(session, "Updated live status.")
