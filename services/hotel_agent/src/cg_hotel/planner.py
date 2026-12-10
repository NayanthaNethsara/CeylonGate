"""The Cinnamon Life Concierge: a conversation that turns "plan a trip to Sri Lanka" into a
booked journey. It asks what it needs, proposes a day-by-day plan across Cinnamon hotels,
Cinnamon fleet rides and live CeylonGate services (trains, safari permits, ETAs), holds the
rooms, asks the guest to approve the government items on CeylonGate, then books them. Fleet
rides are saved as planned; the fleet agent confirms each one shortly before pickup."""

import asyncio
import json
import logging
import re
import secrets
import time as wallclock
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter

from cg_hotel import catalog, fleet, gateway_client, rooms, store
from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError
from cg_hotel.itinerary import REGION_LABEL, TRAIN_ROUTES, Route, build_route, drive_label
from cg_hotel.ride import RideRequest
from cg_hotel.signing import verify_outcome_jws
from cg_hotel.trip import ALL_INTERESTS, TripBrief, TripBriefUpdate

logger = logging.getLogger(__name__)

BLOCKS = ["yala-b1", "yala-b5", "yala-b2", "yala-b3", "yala-b4"]
# The sandbox sells train seats and safari jeeps 21 days ahead: today plus 20.
SALE_HORIZON_DAYS = 20
MAX_SESSIONS_PER_GUEST = 12
KEEP_SECONDS = 60 * 86_400
MAX_MESSAGES = 40
STATION_BUFFER = 20
GATE_BUFFER = 15
GATE_OPENS = {"morning": "06:00", "afternoon": "14:30"}
ARRIVAL_PICKUP = "12:00"
DEPARTURE_PICKUP = "09:00"

GUEST_PARTY = [
    {"document_no": "C01X338815", "name": "Anna Müller"},
    {"document_no": "C01X561203", "name": "Jonas Müller"},
    {"document_no": "C01X449271", "name": "Lena Müller"},
]

Source = Literal["hotel", "railways", "wildlife", "immigration", "fleet"]
Stage = Literal["gather", "proposed", "awaiting_consent", "booking", "booked"]
FINAL_TASK_STATES = {"completed", "rejected", "failed", "canceled", "cancelled"}


class PlanItem(BaseModel):
    source: Source
    title: str
    detail: str
    adapted_note: str | None = None


class ProtocolTraceItem(BaseModel):
    name: str
    kind: Literal["a2a", "mcp_resource", "mcp_tool", "fleet", "agent", "workflow"]
    detail: str
    status: Literal["ok", "error"] = "ok"


class TravellerStatus(BaseModel):
    traveller: str
    status: str
    name: str | None = None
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
    # "booked", "planned" (a fleet ride the agent confirms later), "disrupted",
    # "refund_requested", "refund_approved" or "refund_rejected", with a line for the guest.
    status: str = "booked"
    notice: str | None = None


class ConsentSummary(BaseModel):
    request_id: str
    consent_url: str
    status: str
    consent_id: str | None = None


class LegOut(BaseModel):
    leg_id: str
    source: Source
    time: str | None
    title: str
    detail: str
    status: str
    note: str | None = None
    price_lkr: int = 0
    reference: str | None = None
    ride_id: str | None = None


class DayOut(BaseModel):
    day: int
    date: str | None
    title: str
    sleep: str | None = None
    legs: list[LegOut]


class BriefOut(BaseModel):
    arrival_date: str | None
    departure_date: str | None
    days: int | None
    pax: int | None
    interests: list[str]
    pace: str
    travel_class: str
    trains: bool
    include_eta: bool


class EstimateOut(BaseModel):
    hotel_lkr: int
    fleet_lkr: int
    government_lkr: int
    total_lkr: int


class MessageOut(BaseModel):
    role: Literal["guest", "concierge"]
    text: str
    # reply: an answer in the chat. update: news the agents brought back later, on their own.
    kind: Literal["reply", "update"] = "reply"
    source: str | None = None
    # How an update reads at a glance: good news, plain news, or something the guest must act on.
    tone: Literal["info", "success", "warning"] = "info"
    at: float = 0.0


class JobOut(BaseModel):
    """Background work the guest does not wait on: booking the trip, a government decision
    (an A2A task an officer answers, maybe hours later), the fleet agent's confirmations."""

    job_id: str
    kind: Literal["booking", "government", "fleet"]
    label: str
    state: Literal["running", "waiting", "done", "failed", "interrupted"]
    detail: str | None = None
    steps: list[str] = []
    started_at: float = 0.0
    updated_at: float = 0.0


class TripSummaryOut(BaseModel):
    session_id: str
    title: str
    stage: Stage
    updated_at: float


class TripStateOut(BaseModel):
    session_id: str
    stage: Stage
    title: str
    reply: str
    suggestions: list[str]
    brief: BriefOut
    itinerary: list[DayOut]
    plan: list[PlanItem]
    estimate: EstimateOut | None
    consent: ConsentSummary | None = None
    bookings: list[BookingRecord]
    tasks: list[TaskStatusView]
    tool_trace: list[ProtocolTraceItem]
    messages: list[MessageOut]
    jobs: list[JobOut] = []


@dataclass
class Leg:
    leg_id: str
    day: int
    date: str
    source: Source
    title: str
    detail: str
    time: str | None = None
    status: str = "proposed"
    note: str | None = None
    price_lkr: int = 0
    reference: str | None = None
    property_id: str | None = None
    nights: int = 0
    check_out: str | None = None
    run_id: str | None = None
    slot_id: str | None = None
    ride: dict[str, Any] | None = None
    ride_id: str | None = None


@dataclass
class TripSession:
    session_id: str
    user_id: str
    stage: Stage = "gather"
    brief: TripBrief = field(default_factory=TripBrief)
    asked: list[str] = field(default_factory=list)
    legs: list[Leg] = field(default_factory=list)
    day_titles: dict[int, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    messages: list[MessageOut] = field(default_factory=list)
    hotel_ref: str | None = None
    traveller_tokens: list[str] = field(default_factory=list)
    traveller_names: dict[str, str] = field(default_factory=dict)
    consent_request_id: str | None = None
    consent_url: str | None = None
    consent_status: str = "pending"
    consent_id: str | None = None
    bookings: list[BookingRecord] = field(default_factory=list)
    tasks: dict[str, TaskStatusView] = field(default_factory=dict)
    tool_trace: list[ProtocolTraceItem] = field(default_factory=list)
    executed: bool = False
    jobs: list[JobOut] = field(default_factory=list)
    created_at: float = field(default_factory=wallclock.time)
    updated_at: float = field(default_factory=wallclock.time)


_sessions: dict[str, TripSession] = {}
_adapter = TypeAdapter(TripSession)


def reset_sessions() -> None:
    _sessions.clear()


def load_sessions() -> None:
    for session in store.load_all("trip", _adapter, KEEP_SECONDS):
        _sessions[session.session_id] = session
        for job in session.jobs:
            if job.kind == "booking" and job.state == "running":
                # The process stopped mid-booking. Every booking call carries an idempotency
                # key, so the guest can safely run it again: nothing is booked twice.
                job.state = "interrupted"
                job.detail = "Stopped by a restart. Choose Complete bookings to finish."
                session.stage = "awaiting_consent"
                post_update(
                    session,
                    "I was interrupted while booking. Choose Complete bookings to finish; "
                    "nothing will be booked twice.",
                    "Concierge",
                    "warning",
                )


def save_session(session: TripSession) -> None:
    session.updated_at = wallclock.time()
    store.save("trip", session.session_id, session.user_id, session, _adapter)


def _evict_oldest(user_id: str) -> None:
    mine = sorted(
        (s for s in _sessions.values() if s.user_id == user_id), key=lambda s: s.updated_at
    )
    for old in mine[: max(0, len(mine) - MAX_SESSIONS_PER_GUEST + 1)]:
        _sessions.pop(old.session_id, None)
        store.forget("trip", old.session_id)


def get_or_create_session(session_id: str | None, user_id: str) -> TripSession:
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    _evict_oldest(user_id)
    session = TripSession(session_id=f"ses_{secrets.token_hex(8)}", user_id=user_id)
    _sessions[session.session_id] = session
    return session


def get_session(session_id: str) -> TripSession:
    session = _sessions.get(session_id)
    if session is None:
        raise HotelError("NOT_FOUND", "Trip session not found")
    return session


def list_sessions(user_id: str) -> list[TripSummaryOut]:
    mine = sorted(
        (s for s in _sessions.values() if s.user_id == user_id and s.messages),
        key=lambda s: s.updated_at,
        reverse=True,
    )
    return [
        TripSummaryOut(
            session_id=s.session_id, title=_title(s), stage=s.stage, updated_at=s.updated_at
        )
        for s in mine
    ]


def _today() -> date:
    return date.today()


# --- Government events -----------------------------------------------------------------


def _session_for_task(task_id: str) -> TripSession | None:
    return next((s for s in _sessions.values() if task_id in s.tasks), None)


async def on_task_update(task_id: str, state: str, status_message: str | None) -> bool:
    """A signed task.updated webhook from CeylonGate: an officer acted on an A2A task we
    opened, maybe hours after the chat ended. Record it, fetch the signed outcome with the
    agent's own token (the guest's token is long gone) and tell the guest in the chat."""
    session = _session_for_task(task_id)
    if session is None:
        return False
    task = session.tasks[task_id]
    before = task.state
    task.state = state
    if status_message is not None:
        task.status_message = status_message
    try:
        await refresh_government_task(session, task_id, await gateway_client.agent_token(), before)
    except HotelError as error:
        logger.warning("could not fetch task %s after webhook: %s", task_id, error.message)
        if state != before:
            _announce_task(session, task, before)
    save_session(session)
    return True


async def refresh_government_task(
    session: TripSession, task_id: str, token: str, before: str | None = None
) -> bool:
    """Read an A2A task from CeylonGate. Answers a proof-of-accommodation question from our
    own records, and posts a chat update when the state moved. Returns True on a change."""
    view = session.tasks[task_id]
    previous = before if before is not None else view.state
    task = _extract_task(await gateway_client.a2a_get_task(task_id, token))
    if task.get("status", {}).get("state") == "TASK_STATE_INPUT_REQUIRED":
        task = await answer_government_request(session, task, token)
    view.state = _task_state_label(task["status"]["state"])
    view.status_message = _status_text(task) or view.status_message
    view.travellers = await _parse_travellers(session, task) or view.travellers
    if view.state == previous:
        return False
    _announce_task(session, view, previous)
    return True


def _announce_task(session: TripSession, view: TaskStatusView, previous: str) -> None:
    job = _job(session, f"task:{view.task_id}")
    final = view.state in FINAL_TASK_STATES
    if job is not None:
        _set_job(
            session,
            job,
            state="done" if final else "waiting",
            detail=view.status_message or view.state,
        )
    if view.travellers and final:
        approved = [t.name or t.traveller for t in view.travellers if t.status == "approved"]
        others = [
            f"{t.name or t.traveller} ({t.status})"
            for t in view.travellers
            if t.status != "approved"
        ]
        parts = []
        if approved:
            parts.append(f"ETA approved for {', '.join(approved)}")
        if others:
            parts.append(f"still open: {', '.join(others)}")
        signed = (
            " Each outcome is signed by CeylonGate and I verified the signature."
            if all(t.verified for t in view.travellers)
            else ""
        )
        text = f"Update from the Department of Immigration: {'; '.join(parts)}.{signed}"
    else:
        text = (
            f"Update from the Department of Immigration: your ETA application is now "
            f"{view.state.replace('-', ' ')}"
            + (f" ({view.status_message})" if view.status_message else "")
            + "."
        )
    refused = any(t.status in ("refused", "rejected", "denied") for t in view.travellers)
    tone = "warning" if refused or view.state in ("failed", "rejected", "canceled") else "info"
    if final and view.travellers and not refused:
        tone = "success" if all(t.status == "approved" for t in view.travellers) else tone
    post_update(session, text, "Department of Immigration", tone)


async def watch_government_tasks_once() -> int:
    """The fallback for a lost webhook: re-read every open A2A task with the agent token."""
    open_tasks = [
        (session, task_id)
        for session in list(_sessions.values())
        for task_id, view in session.tasks.items()
        if view.state not in FINAL_TASK_STATES
    ]
    if not open_tasks:
        return 0
    token = await gateway_client.agent_token()
    changed = 0
    for session, task_id in open_tasks:
        try:
            if await refresh_government_task(session, task_id, token):
                changed += 1
                save_session(session)
        except HotelError as error:
            logger.warning("task %s check failed: %s", task_id, error.message)
    return changed


CONSENT_NEWS = {
    "approved": (
        "You approved the request on CeylonGate. Everything is in place: "
        "shall I complete the bookings now?"
    ),
    "denied": (
        "You declined the request on CeylonGate, so I won't book the trains, permits or ETAs. "
        "Your rooms stay held; tell me what to change."
    ),
    "expired": (
        "The CeylonGate request expired before it was approved. "
        "Your rooms stay held; say hold it again for a fresh request."
    ),
}


async def watch_consents_once() -> int:
    """Notice the guest's answer on CeylonGate without waiting for them to come back and say
    so: read each pending consent request with the agent token and post the news."""
    pending = [
        session
        for session in list(_sessions.values())
        if session.stage == "awaiting_consent"
        and session.consent_request_id
        and session.consent_status == "pending"
    ]
    if not pending:
        return 0
    token = await gateway_client.agent_token()
    changed = 0
    for session in pending:
        request_id = session.consent_request_id
        try:
            view = await gateway_client.read_consent_request(str(request_id), token)
        except HotelError as error:
            logger.warning("consent %s check failed: %s", request_id, error.message)
            continue
        status = str(view["status"])
        if status == "pending" or session.consent_request_id != request_id:
            continue
        session.consent_status = status
        session.consent_id = view.get("consent_id")
        if status == "approved":
            session.suggestions = ["Complete the bookings", "What happens next?"]
        changed += 1
        post_update(
            session,
            CONSENT_NEWS.get(status, f"CeylonGate request {status}."),
            "CeylonGate",
            "success" if status == "approved" else "warning",
        )
    return changed


async def run_fleet_agent_once(now: datetime | None = None) -> list[str]:
    """One round of the fleet agent: confirm rides whose window opened and tell each guest."""
    confirmed = await fleet.dispatch_due(now)
    note_ride_changes(confirmed, "Cinnamon fleet agent")
    return confirmed


def note_ride_changes(ride_ids: list[str], source: str) -> None:
    """Rides changed on their own (a driver confirmed, a train delay moved a pickup): copy
    the news onto the trip and into the chat."""
    by_trip: dict[str, list[str]] = {}
    for ride_id in ride_ids:
        ride = fleet._rides.get(ride_id)
        if ride is not None and ride.trip_id:
            by_trip.setdefault(ride.trip_id, []).append(ride_id)
    for trip_id, ids in by_trip.items():
        session = _sessions.get(trip_id)
        if session is None:
            continue
        _sync_fleet(session)
        lines = []
        for ride_id in ids:
            ride = fleet._rides[ride_id]
            last = ride.changes[-1].message if ride.changes else fleet.summary(fleet.to_out(ride))
            lines.append(f"{ride.title or 'Ride'} on {_short(ride.request.ride_date)}: {last}")
        waiting = sum(
            1 for leg in session.legs if leg.source == "fleet" and leg.status == "planned"
        )
        job = _job(session, "fleet")
        if job is not None:
            _set_job(
                session,
                job,
                state="waiting" if waiting else "done",
                detail=f"{waiting} rides still to confirm"
                if waiting
                else "Every ride has a driver",
            )
        post_update(session, " ".join(lines), source)


def _disruption_notice(data: dict[str, Any]) -> str:
    when = data.get("service_date", "")
    why = f" ({data['reason']})" if data.get("reason") else ""
    if data.get("action") == "delay_run":
        return (
            f"The train on {when} is running about {data.get('delay_minutes') or 0} minutes "
            f"late{why}. The seats stand; the fleet agent moves your pickup."
        )
    if data.get("action") == "retime_train":
        return (
            f"The train on {when} now leaves at {data.get('depart_time')} (was "
            f"{data.get('was_depart_time')}). The seats stand; the fleet agent moves your pickup."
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
        touched = False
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
            touched = True
        if touched:
            save_session(session)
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
    save_session(session)
    return _to_out(session, booking.notice)


# --- Choosing among live options ----------------------------------------------------------


def _block_number(block_id: str) -> str:
    return block_id.removeprefix("yala-b")


def choose_slot(
    slots: list[dict[str, Any]], closed: dict[str, dict[str, Any]], brief: TripBrief
) -> tuple[dict[str, Any] | None, str | None]:
    wanted = f"yala-b{brief.preferred_block}" if brief.preferred_block else BLOCKS[0]
    order = [wanted, *[block for block in BLOCKS if block != wanted]]

    def rank(slot: dict[str, Any]) -> tuple[int, int]:
        return (slot["session"] != brief.safari_session, order.index(slot["block_id"]))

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
    if chosen["session"] != brief.safari_session:
        reasons.append(f"the {brief.safari_session} safari is full")
    if not reasons:
        return chosen, None
    reason = " and ".join(reasons)
    return chosen, (
        f"{reason[0].upper()}{reason[1:]}, so I chose Block "
        f"{_block_number(chosen['block_id'])} in the {chosen['session']} instead."
    )


def choose_run(
    runs: list[dict[str, Any]], brief: TripBrief
) -> tuple[dict[str, Any] | None, str | None]:
    pax = brief.pax or 1

    def in_window(run: dict[str, Any]) -> bool:
        hour = int(run["depart_time"][:2])
        return 7 <= hour < 12 if brief.train_time == "morning" else hour >= 12

    ordered = sorted(runs, key=lambda run: (not in_window(run), run["depart_time"]))
    if not ordered:
        return None, None
    ideal = ordered[0]
    chosen = next(
        (
            run
            for run in ordered
            if run.get("status", "running") != "cancelled" and run["available_for_you"] >= pax
        ),
        None,
    )
    if chosen is None or chosen is ideal:
        return chosen, None
    problem = (
        "is cancelled"
        if ideal.get("status") == "cancelled"
        else f"has no {brief.travel_class} class seats left for {pax}"
    )
    return chosen, (
        f"The {ideal['depart_time'][:5]} {ideal['name']} {problem}, so I chose the "
        f"{chosen['depart_time'][:5]} {chosen['name']}."
    )


def _trace(session: TripSession, name: str, kind: str, detail: str, ok: bool = True) -> None:
    session.tool_trace.append(
        ProtocolTraceItem(name=name, kind=kind, detail=detail, status="ok" if ok else "error")
    )  # type: ignore[arg-type]
    del session.tool_trace[:-60]


# --- Conversation ------------------------------------------------------------------------


def trace_steps(session: TripSession, steps: list[str]) -> None:
    if steps:
        _trace(session, "concierge_workflow", "workflow", " · ".join(steps))


def _remember(session: TripSession, role: Literal["guest", "concierge"], text: str) -> None:
    session.messages.append(MessageOut(role=role, text=text, at=wallclock.time()))
    del session.messages[:-MAX_MESSAGES]


def remember_guest(session: TripSession, text: str) -> None:
    _remember(session, "guest", text)


def post_update(
    session: TripSession,
    text: str,
    source: str,
    tone: Literal["info", "success", "warning"] = "info",
) -> None:
    """News for the guest that arrives on its own: the chat shows it whenever it lands."""
    session.messages.append(
        MessageOut(
            role="concierge",
            text=text,
            kind="update",
            source=source,
            tone=tone,
            at=wallclock.time(),
        )
    )
    del session.messages[:-MAX_MESSAGES]
    save_session(session)


def _job(session: TripSession, job_id: str) -> JobOut | None:
    return next((job for job in session.jobs if job.job_id == job_id), None)


def _set_job(session: TripSession, job: JobOut, **changes: Any) -> None:
    for key, value in changes.items():
        setattr(job, key, value)
    job.updated_at = wallclock.time()
    existing = _job(session, job.job_id)
    if existing is None:
        session.jobs.append(job)
        del session.jobs[:-20]


def _party(brief: TripBrief) -> list[dict[str, str]]:
    return GUEST_PARTY[: brief.pax or len(GUEST_PARTY)]


def _short(day: date) -> str:
    return day.strftime("%a %-d %b")


def question(topic: str, today: date) -> tuple[str, list[str]]:
    if topic == "dates":
        first = today + timedelta(days=3)
        return (
            "Ayubowan, and welcome! I'd love to plan Sri Lanka with you. When do you land, and "
            "how many days can you stay? Train seats and safari permits open 21 days ahead, so "
            "if you land within the next three weeks I can secure all of it for you today.",
            [
                f"Landing {first.strftime('%-d %b')}, 7 days",
                f"Landing {(today + timedelta(days=5)).strftime('%-d %b')}, 10 days",
                f"Landing {(today + timedelta(days=2)).strftime('%-d %b')}, 5 days",
            ],
        )
    if topic == "party":
        names = ", ".join(p["name"] for p in GUEST_PARTY[:-1]) + f" and {GUEST_PARTY[-1]['name']}"
        return (
            f"Who is travelling with you? Your profile lists {names}. I'll only use their "
            "passport details for train seats, safari permits and ETAs once you approve them "
            "on CeylonGate.",
            ["All three of us", "Just me", "Anna and Jonas, 2 people"],
        )
    return (
        "What would make this trip for you? Pick as many as you like. If you're not sure, a "
        "bit of everything makes a lovely first visit: Kandy's temples, the hill-country "
        "train, Yala's leopards and a few slow days on the beach.",
        [
            "A bit of everything",
            "Wildlife and safaris",
            "Scenic trains and Kandy",
            "Wildlife and beach",
            "Beach time, relaxed pace",
        ],
    )


def noted(before: TripBrief, after: TripBrief) -> str:
    """A few words showing the guest was heard: what their last message settled."""
    parts = []
    if (
        after.arrival_date
        and after.days
        and (after.arrival_date, after.days)
        != (
            before.arrival_date,
            before.days,
        )
    ):
        parts.append(f"landing {_short(after.arrival_date)} for {after.days} days")
    if after.pax and after.pax != before.pax:
        parts.append("just you" if after.pax == 1 else f"the {after.pax} of you")
    return f"Lovely, {' and '.join(parts)}." if parts else ""


def fill_after_second_ask(brief: TripBrief, topic: str, today: date) -> tuple[TripBrief, str]:
    if topic == "dates":
        filled = replace(
            brief,
            arrival_date=brief.arrival_date or today + timedelta(days=3),
            days=brief.days or 7,
        )
        return (
            filled,
            f"I've assumed you land {_short(filled.arrival_date)} for {filled.days} days.",
        )  # type: ignore[arg-type]
    if topic == "party":
        return replace(brief, pax=len(GUEST_PARTY)), "I've planned for all three of you."
    return replace(brief, interests=ALL_INTERESTS), "I've included a bit of everything."


def apply_update(
    before: TripBrief, update: TripBriefUpdate, today: date
) -> tuple[TripBrief, list[str]]:
    notes: list[str] = []
    brief = before.merged(update)
    if update.use_defaults:
        brief = brief.with_defaults(today, len(GUEST_PARTY))
    if brief.arrival_date and brief.arrival_date < today:
        notes.append(f"{_short(brief.arrival_date)} has already passed.")
        brief = replace(brief, arrival_date=None)
    if brief.pax and brief.pax > len(GUEST_PARTY):
        notes.append(
            f"Your booking profile lists {len(GUEST_PARTY)} travellers, so I planned for "
            f"{len(GUEST_PARTY)}. Add the others to your profile and I can include them."
        )
        brief = replace(brief, pax=len(GUEST_PARTY))
    return brief, notes


def say(session: TripSession, text: str, suggestions: list[str]) -> TripStateOut:
    session.suggestions = suggestions
    _remember(session, "concierge", text)
    save_session(session)
    return _to_out(session, text)


def answer_fallback(session: TripSession) -> str:
    if session.stage in ("gather", "proposed"):
        return (
            "I can change the dates, who is travelling, what you'd like to do, the pace or "
            'the train class. When the plan looks right, say "Hold it" and I\'ll reserve '
            "everything."
        )
    if session.stage == "booking":
        return "I'm booking your trip right now; I'll post here the moment it's done."
    return "Ask me about any day of the trip; live updates from CeylonGate appear right here."


def suggestions_for(session: TripSession) -> list[str]:
    brief = session.brief
    if session.stage == "proposed":
        chips = ["Hold it and send the consent"]
        chips.append("Make it more relaxed" if brief.pace != "relaxed" else "Pack in more")
        if "beach" not in brief.interests:
            chips.append("Add some beach time")
        elif "wildlife" not in brief.interests:
            chips.append("Add a Yala safari")
        chips.append("Second class train" if brief.travel_class == "first" else "First class train")
        return chips
    if session.stage == "awaiting_consent":
        return ["I've approved it, complete the bookings", "What am I approving?"]
    if session.stage == "booking":
        return ["What are you booking now?", "When will my drivers be confirmed?"]
    if session.stage == "booked":
        return ["When will my drivers be confirmed?", "What happens if a train is late?"]
    return []


# --- Proposal ----------------------------------------------------------------------------


def _day_no(route_start: date, day: date) -> int:
    return (day - route_start).days + 1


def _hhmm_minus(clock: str, minutes: int) -> str:
    moment = datetime.combine(date.today(), time.fromisoformat(clock)) - timedelta(minutes=minutes)
    return moment.strftime("%H:%M")


def _hhmm_plus(clock: str, minutes: int) -> str:
    return _hhmm_minus(clock, -minutes)


class _Planner:
    """One proposal run: reads live government availability and lays out every leg."""

    def __init__(self, session: TripSession, route: Route, today: date, token: str) -> None:
        self.session = session
        self.brief = session.brief
        self.route = route
        self.today = today
        self.token = token
        self.legs: list[Leg] = []
        self.notes: list[str] = list(route.notes)
        self.titles: dict[int, str] = {}
        self._park_fees: dict[str, Any] | None = None
        self._looked_up: dict[str, Any] = {}

    @staticmethod
    def _key(tool: str, args: dict[str, Any]) -> str:
        return f"{tool} {json.dumps(args, sort_keys=True)}"

    async def _lookup(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        found = self._looked_up.get(self._key(tool, args))
        if found is not None:
            return found
        return await gateway_client.call_mcp(tool, args, self.token)

    def _train_args(self, day: date, origin: str, destination: str) -> dict[str, Any]:
        start, end, _, _ = TRAIN_ROUTES[(origin, destination)]
        return {
            "origin": start,
            "destination": end,
            "date": day.isoformat(),
            "pax": self.brief.pax or 1,
            "travel_class": self.brief.travel_class,
        }

    def _safari_args(self, day: date) -> list[tuple[str, dict[str, Any]]]:
        return [
            ("wildlife.get_park_status", {"park": "yala", "date": day.isoformat()}),
            (
                "wildlife.search_slots",
                {"park": "yala", "date": day.isoformat(), "pax": self.brief.pax or 1},
            ),
        ]

    async def _prefetch(self) -> None:
        """Every look-up the plan needs is independent of the others, so they run together;
        the legs are then laid out in order from the answers. A look-up that fails here is
        simply made again when its leg is laid out, and reports its error there."""
        calls: list[tuple[str, dict[str, Any]]] = [
            ("railways.search_trains", self._train_args(move.day, move.origin, move.destination))
            for move in self.route.moves
            if move.by == "train" and self._on_sale(move.day)
        ]
        safari_days = [s.day for s in self.route.safaris if self._on_sale(s.day)]
        for day in dict.fromkeys(safari_days):
            calls.extend(self._safari_args(day))
        if safari_days:
            calls.append(("wildlife.list_parks", {}))
        answers = await asyncio.gather(
            *(gateway_client.call_mcp(tool, args, self.token) for tool, args in calls),
            return_exceptions=True,
        )
        for (tool, args), answer in zip(calls, answers, strict=True):
            if isinstance(answer, dict):
                self._looked_up[self._key(tool, args)] = answer

    def _leg(self, day: date, source: Source, title: str, detail: str, **extra: Any) -> Leg:
        leg = Leg(
            leg_id=f"leg_{len(self.legs) + 1:02d}",
            day=_day_no(self.route.arrival, day) if source != "immigration" else 0,
            date=day.isoformat(),
            source=source,
            title=title,
            detail=detail,
            **extra,
        )
        self.legs.append(leg)
        return leg

    def _on_sale(self, day: date) -> bool:
        return day <= self.today + timedelta(days=SALE_HORIZON_DAYS)

    def _opens(self, day: date) -> str:
        return _short(day - timedelta(days=SALE_HORIZON_DAYS))

    def _ride(
        self,
        day: date,
        kind: str,
        origin: str,
        destination: str,
        pickup_time: str,
        title: str,
        **request: Any,
    ) -> None:
        drive = catalog.drive_minutes(origin, destination)
        riders = max(1, min(self.brief.pax or 1, 6))
        self._leg(
            day,
            "fleet",
            title,
            f"{catalog.place(origin)} to {catalog.place(destination)} · "
            f"{drive_label(origin, destination)} · {riders} {'guest' if riders == 1 else 'guests'}",
            time=pickup_time,
            price_lkr=fleet.fare_for(drive),
            ride={
                "kind": kind,
                "ride_date": day.isoformat(),
                "pickup": catalog.place(origin),
                "destination": catalog.place(destination),
                "pickup_time": pickup_time,
                "drive": drive,
                "riders": riders,
                **request,
            },
        )

    async def run(self) -> None:
        brief, route = self.brief, self.route
        await self._prefetch()
        first = route.stays[0]
        self.titles[1] = f"Arrive in Sri Lanka · {REGION_LABEL[first.property_id]}"
        self._ride(
            route.arrival,
            "transfer",
            "airport",
            first.property_id,
            ARRIVAL_PICKUP,
            "Airport pickup",
        )
        for stay in route.stays:
            self._stay(stay)
        for move in route.moves:
            if move.by == "train":
                await self._train_move(move.day, move.origin, move.destination)
            else:
                self._drive_move(move.day, move.origin, move.destination)
        for safari in route.safaris:
            await self._safari(safari.day, safari.session)
        last = route.stays[-1]
        self._ride(
            route.departure,
            "transfer",
            last.property_id,
            "airport",
            "07:00" if last.property_id == "yala" else DEPARTURE_PICKUP,
            "Airport drop-off",
        )
        self.titles[_day_no(route.arrival, route.departure)] = "Fly home"
        if brief.include_eta:
            names = ", ".join(p["name"] for p in _party(brief))
            self._leg(
                route.arrival,
                "immigration",
                f"Tourist ETA for {brief.pax} {'traveller' if brief.pax == 1 else 'travellers'}",
                f"{names} · {route.arrival.isoformat()} to {route.departure.isoformat()} · "
                "decided by the Department of Immigration",
                status="proposed",
            )
            self.titles[0] = "Before you fly"
        self.legs.sort(key=lambda leg: (leg.day, leg.time or "99:99", leg.leg_id))

    def _stay(self, stay: Any) -> None:
        hotel = catalog.PROPERTIES[stay.property_id]
        rooms_needed = catalog.rooms_for(self.brief.pax or 1)
        self._leg(
            stay.check_in,
            "hotel",
            hotel.name,
            f"{stay.nights} {'night' if stay.nights == 1 else 'nights'} · {rooms_needed} "
            f"{'room' if rooms_needed == 1 else 'rooms'} · {hotel.blurb}",
            time="14:00",
            price_lkr=hotel.nightly_lkr * stay.nights * rooms_needed,
            property_id=stay.property_id,
            nights=stay.nights,
            check_out=stay.check_out.isoformat(),
        )
        for offset in range(1, stay.nights):
            day_no = _day_no(self.route.arrival, stay.check_in) + offset
            self.titles.setdefault(day_no, f"{REGION_LABEL[stay.property_id]} at your own pace")

    def _drive_move(
        self, day: date, origin: str, destination: str, note: str | None = None
    ) -> None:
        self.titles[_day_no(self.route.arrival, day)] = (
            f"{REGION_LABEL[origin]} to {REGION_LABEL[destination]} by road"
        )
        leaves = "13:00" if origin == "yala" else "09:30"
        self._ride(day, "transfer", origin, destination, leaves, "Cinnamon fleet transfer")
        if note:
            self.legs[-1].note = note

    async def _train_move(self, day: date, origin: str, destination: str) -> None:
        start, end, from_station, to_station = TRAIN_ROUTES[(origin, destination)]
        day_no = _day_no(self.route.arrival, day)
        pax = self.brief.pax or 1
        if not self._on_sale(day):
            self.titles[day_no] = f"{start} to {end} by train"
            self._leg(
                day,
                "railways",
                f"Train {start} to {end}",
                f"{pax} {self.brief.travel_class} class seats",
                status="later",
                note=f"Seats go on sale {self._opens(day)}. I'll ask you to approve them then.",
            )
            return
        found = await self._lookup(
            "railways.search_trains", self._train_args(day, origin, destination)
        )
        _trace(self.session, "railways.search_trains", "mcp_tool", f"{start} to {end} on {day}")
        run, run_note = choose_run(found.get("runs", []), self.brief)
        if run is None:
            self._drive_move(
                day,
                origin,
                destination,
                f"No {self.brief.travel_class} class seats from {start} to {end} on "
                f"{_short(day)}, so our driver takes you by road instead.",
            )
            return
        depart, arrive = run["depart_time"][:5], str(run["arrive_time"])[:5]
        self.titles[day_no] = f"{start} to {end} by train" + (
            f", then on to {REGION_LABEL[destination]}" if end != REGION_LABEL[destination] else ""
        )
        to_station_drive = catalog.drive_minutes(origin, from_station)
        self._ride(
            day,
            "station",
            origin,
            from_station,
            _hhmm_minus(depart, to_station_drive + STATION_BUFFER),
            f"Drive to {start} station",
            train_no=run["train_no"],
        )
        self._leg(
            day,
            "railways",
            f"Train {run['train_no']} {run['name']} · {start} to {end}",
            f"{depart} to {arrive} · {pax} {self.brief.travel_class} class seats",
            time=depart,
            status="proposed",
            note=run_note,
            price_lkr=int(run.get("fare_lkr") or 0) * pax,
            run_id=run["run_id"],
        )
        self._ride(
            day,
            "meet",
            to_station,
            destination,
            _hhmm_plus(arrive, 10),
            f"Meet at {end} station",
            train_no=run["train_no"],
        )

    async def _fees(self) -> dict[str, Any]:
        if self._park_fees is None:
            listed = await self._lookup("wildlife.list_parks", {})
            parks = listed.get("parks", []) if isinstance(listed, dict) else []
            self._park_fees = next((p for p in parks if p.get("park_id") == "yala"), {})
        return self._park_fees

    async def _safari(self, day: date, session_name: str) -> None:
        pax = self.brief.pax or 1
        prefs = replace(self.brief, safari_session=session_name)  # type: ignore[arg-type]
        self.titles[_day_no(self.route.arrival, day)] = "Leopards at Yala"
        if not self._on_sale(day):
            self._leg(
                day,
                "wildlife",
                f"Yala {session_name} safari",
                f"{pax} guests",
                time=GATE_OPENS[session_name],
                status="later",
                note=f"Permits go on sale {self._opens(day)}. I'll ask you to approve it then.",
            )
            return
        safari_day = day.isoformat()
        (status_tool, status_args), (slots_tool, slots_args) = self._safari_args(day)
        park = await self._lookup(status_tool, status_args)
        _trace(
            self.session, "wildlife.get_park_status", "mcp_tool", f"Yala status for {safari_day}"
        )
        closed = {
            block["block_id"]: block
            for block in park.get("blocks", [])
            if block.get("status") == "closed"
        }
        taken = {leg.slot_id for leg in self.legs if leg.slot_id}
        slots = await self._lookup(slots_tool, slots_args)
        _trace(self.session, "wildlife.search_slots", "mcp_tool", f"Yala slots on {safari_day}")
        free = [s for s in slots.get("slots", []) if s["slot_id"] not in taken]
        chosen, note = choose_slot(free, closed, prefs)
        if chosen is None:
            self.notes.append(
                f"Yala has no open jeeps on {_short(day)}, so I left that safari out."
            )
            return
        fees = await self._fees()
        price = int(fees.get("entry_fee_foreign_lkr") or 0) * pax + int(
            fees.get("jeep_fee_lkr") or 0
        )
        gate = GATE_OPENS[chosen["session"]]
        block = f"Block {_block_number(chosen['block_id'])}"
        self._ride(
            day,
            "safari",
            "yala",
            "yala_gate",
            _hhmm_minus(gate, catalog.drive_minutes("yala", "yala_gate") + GATE_BUFFER),
            "Drive to the Yala gate",
            park="yala",
            block=int(_block_number(chosen["block_id"])),
            session=chosen["session"],
        )
        self._leg(
            day,
            "wildlife",
            f"Yala safari · {block}",
            f"{chosen['session'].title()} game drive from {gate} · {pax} guests · jeep and park "
            "entry",
            time=gate,
            status="proposed",
            note=note,
            price_lkr=price,
            slot_id=chosen["slot_id"],
        )


async def propose(session: TripSession, today: date, notes: list[str]) -> str:
    """Lay out the trip from live availability. Returns a plain draft of the reply."""
    route = build_route(session.brief)
    token = await gateway_client.agent_token()
    planner = _Planner(session, route, today, token)
    async with gateway_client.mcp_session(token):
        await planner.run()
    session.legs = planner.legs
    session.day_titles = planner.titles
    session.notes = [*notes, *planner.notes]
    session.stage = "proposed"
    session.consent_request_id = None
    session.consent_url = None
    session.consent_status = "pending"
    session.consent_id = None
    session.traveller_tokens = []
    session.traveller_names = {}
    session.bookings = []
    session.tasks = {}
    session.executed = False
    session.suggestions = suggestions_for(session)
    return proposal_draft(session)


def proposal_draft(session: TripSession) -> str:
    brief = session.brief
    stays = [leg for leg in session.legs if leg.source == "hotel"]
    route = ", ".join(f"{leg.title} ({leg.nights}n)" for leg in stays)
    trains = sum(1 for leg in session.legs if leg.source == "railways" and leg.run_id)
    safaris = sum(1 for leg in session.legs if leg.source == "wildlife" and leg.slot_id)
    rides = sum(1 for leg in session.legs if leg.source == "fleet")
    parts = [
        f"Here is your {brief.days}-day plan for {brief.pax} from "
        f"{_short(brief.arrival_date)}: {route}."  # type: ignore[arg-type]
    ]
    extras = []
    if trains:
        extras.append(f"{trains} government {'train' if trains == 1 else 'trains'}")
    if safaris:
        extras.append(f"{safaris} Yala {'safari' if safaris == 1 else 'safaris'}")
    extras.append(f"{rides} Cinnamon fleet rides")
    parts.append("It includes " + ", ".join(extras) + ".")
    parts.extend(session.notes)
    parts.extend(leg.note for leg in session.legs if leg.note and leg.status != "later")
    parts.append("Shall I hold it?")
    return " ".join(parts)


def facts(session: TripSession) -> str:
    brief = session.brief
    lines = [
        f"Guest party: {', '.join(p['name'] for p in _party(brief))}.",
        f"Trip: {brief.days} days from {brief.arrival_date} to {brief.departure_date}, "
        f"interests {', '.join(brief.interests) or 'not given'}, pace {brief.pace}, "
        f"{brief.travel_class} class trains.",
        f"Stage: {session.stage}.",
    ]
    for day_no in sorted({leg.day for leg in session.legs}):
        lines.append(f"Day {day_no}: {session.day_titles.get(day_no, '')}")
        for leg in (leg for leg in session.legs if leg.day == day_no):
            when = f"{leg.time} " if leg.time else ""
            note = f" ({leg.note})" if leg.note else ""
            lines.append(f"  - {when}{leg.source}: {leg.title}; {leg.detail}; {leg.status}{note}")
    lines.extend(f"Note: {note}" for note in session.notes)
    if session.stage == "awaiting_consent":
        lines.append(
            "Rooms are held. The guest must approve the government items on CeylonGate, then "
            "the concierge books them."
        )
    return "\n".join(lines)


# --- Hold, consent, booking -----------------------------------------------------------------


def discard_holds(session: TripSession) -> None:
    for leg in session.legs:
        if leg.source == "hotel" and leg.reference and leg.status == "held":
            rooms.release_hold(leg.reference)
            leg.reference = None
            leg.status = "proposed"
    session.consent_request_id = None
    session.consent_url = None
    session.consent_status = "pending"
    session.consent_id = None
    session.traveller_tokens = []
    session.traveller_names = {}


def _consent_items(session: TripSession) -> list[dict[str, Any]]:
    pax = session.brief.pax or 1
    items: list[dict[str, Any]] = []
    for leg in session.legs:
        if leg.source == "railways" and leg.run_id:
            items.append(
                {
                    "action": "railways.book_seats",
                    "label": f"Book {pax} train seats",
                    "detail": f"{leg.title} · {leg.date} · {leg.detail}",
                    "pax": pax,
                    "run_id": leg.run_id,
                }
            )
        elif leg.source == "wildlife" and leg.slot_id:
            items.append(
                {
                    "action": "wildlife.book_permit",
                    "label": "Book a Yala safari permit",
                    "detail": f"{leg.title} · {leg.date} · {pax} people",
                    "pax": pax,
                    "slot_id": leg.slot_id,
                }
            )
        elif leg.source == "immigration":
            items.append(
                {
                    "action": "immigration.eta_application",
                    "label": "Apply for travel authorisation (ETA)",
                    "detail": leg.detail,
                    "pax": pax,
                }
            )
    return items[:8]


async def hold_trip(session: TripSession) -> str:
    """Hold every room and ask the guest to approve the government items on CeylonGate.
    Returns a plain draft of the reply."""
    if session.stage == "awaiting_consent":
        return "Your rooms are held; the consent request is waiting for you on CeylonGate."
    if session.stage != "proposed":
        raise HotelError("CONFLICT", "Ask the concierge to propose a trip first")
    brief = session.brief
    party = _party(brief)
    held = []
    for leg in session.legs:
        if leg.source != "hotel" or not leg.property_id:
            continue
        booking = rooms.hold_rooms(
            guest_name=party[0]["name"],
            check_in=leg.date,
            check_out=leg.check_out or leg.date,
            guest_count=brief.pax or 1,
            property_id=leg.property_id,
            owner=session.user_id,
            rooms=catalog.rooms_for(brief.pax or 1),
        )
        leg.reference = booking.booking_ref
        leg.status = "held"
        held.append(f"{booking.property_name} ({booking.booking_ref})")
    session.hotel_ref = next(
        (leg.reference for leg in session.legs if leg.source == "hotel" and leg.reference), None
    )
    items = _consent_items(session)
    if not items:
        session.stage = "awaiting_consent"
        return await begin_booking(session)
    consent = await gateway_client.create_consent_request(
        purpose=f"{brief.days}-day Sri Lanka trip for {brief.pax}",
        items=items,
        travellers=party,
    )
    _trace(session, "consent.request", "mcp_tool", f"Asked the guest to approve {len(items)} items")
    session.traveller_tokens = [item["token"] for item in consent["traveller_tokens"]]
    session.traveller_names = {
        item["token"]: item["name"] for item in consent["traveller_tokens"] if item.get("name")
    }
    session.consent_request_id = consent["consent_request_id"]
    session.consent_url = consent["consent_url"]
    session.consent_status = "pending"
    for leg in session.legs:
        if leg.source in ("railways", "wildlife", "immigration") and leg.status == "proposed":
            leg.status = "needs_consent"
    session.stage = "awaiting_consent"
    session.suggestions = suggestions_for(session)
    save_session(session)
    return (
        f"Done. I'm holding {', '.join(held)}. Now approve the {len(items)} government items "
        "on CeylonGate: they let me book the train seats and safari permits and send the ETA "
        "applications in your name. Your passport details stay with CeylonGate; I only get "
        "tokens. Tell me when you've approved, or choose Complete bookings."
    )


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
        "TASK_STATE_FAILED": "failed",
        "TASK_STATE_CANCELED": "canceled",
    }.get(raw_state, raw_state.lower().removeprefix("task_state_"))


def _status_text(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        if "text" in part:
            return str(part["text"])
    return None


async def _parse_travellers(session: TripSession, task: dict[str, Any]) -> list[TravellerStatus]:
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
                name=session.traveller_names.get(str(item.get("traveller", ""))),
                eta_no=item.get("eta_no"),
                verified=verified,
            )
        )
    return results


# --- Background booking -------------------------------------------------------------------

_running: dict[str, asyncio.Task[None]] = {}


async def begin_booking(session: TripSession) -> str:
    """Check the consent, then book in the background so the chat stays free. Progress and
    the result arrive in the chat as updates. Returns a plain draft of the reply."""
    if session.executed:
        return "Your bookings are already in place."
    if session.stage == "booking":
        return "I'm already booking your trip; I'll post here as each part completes."
    if session.stage != "awaiting_consent":
        raise HotelError("VALIDATION_ERROR", "Ask the concierge to plan and hold a trip first")
    if session.consent_request_id:
        consent_view = await gateway_client.read_consent_request(
            session.consent_request_id, await gateway_client.agent_token()
        )
        session.consent_status = str(consent_view["status"])
        session.consent_id = consent_view.get("consent_id")
        if session.consent_status != "approved" or not session.consent_id:
            save_session(session)
            raise HotelError(
                "CONSENT_REQUIRED",
                f"Consent is currently {session.consent_status}. Approve it on CeylonGate first.",
            )
    now = wallclock.time()
    job = JobOut(
        job_id=f"job_{secrets.token_hex(4)}",
        kind="booking",
        label="Booking your trip",
        state="running",
        started_at=now,
        updated_at=now,
    )
    _set_job(session, job)
    session.stage = "booking"
    session.suggestions = suggestions_for(session)
    save_session(session)
    _running[session.session_id] = asyncio.create_task(_run_booking(session, job.job_id))
    return (
        "Approved, thank you. I'm booking everything now: the hotels, the government trains "
        "and safari permits, your Cinnamon drivers and the ETA applications. It runs in the "
        "background, so keep chatting; I'll post here as soon as it's done."
    )


async def wait_for_booking(session_id: str) -> None:
    task = _running.get(session_id)
    if task is not None:
        await asyncio.shield(task)


def _step(session: TripSession, job: JobOut, text: str) -> None:
    job.steps.append(text)
    job.updated_at = wallclock.time()
    save_session(session)


async def _run_booking(session: TripSession, job_id: str) -> None:
    job = _job(session, job_id)
    assert job is not None
    try:
        done = await _book_everything(session, job)
    except Exception as error:
        logger.exception("booking failed for %s", session.session_id)
        message = error.message if isinstance(error, HotelError) else "an unexpected error"
        # Gateway errors arrive as "CODE: message"; the guest needs only the message.
        message = re.sub(r"^[A-Z_]+: ", "", message)
        _set_job(session, job, state="failed", detail=message)
        session.stage = "awaiting_consent"
        session.suggestions = ["Complete bookings again", "What went wrong?"]
        post_update(
            session,
            f"I couldn't finish the bookings ({message}). Whatever is booked stays booked; "
            "choose Complete bookings to try the rest again. Nothing is booked twice.",
            "Concierge",
            "warning",
        )
        return
    finally:
        _running.pop(session.session_id, None)
    _set_job(session, job, state="done", detail=", ".join(done))
    session.executed = True
    session.stage = "booked"
    session.suggestions = suggestions_for(session)
    post_update(session, _booked_text(session, done), "Concierge", "success")


async def _book_everything(session: TripSession, job: JobOut) -> list[str]:
    # The hotel books as itself. The guest's approval on CeylonGate, presented as the consent,
    # is what lets the gateway act for the travellers.
    token = await gateway_client.agent_token()
    done: list[str] = []
    stays = 0
    for leg in session.legs:
        if leg.source == "hotel" and leg.reference and leg.status != "booked":
            rooms.confirm_booking(leg.reference)
            leg.status = "booked"
            session.bookings.append(
                BookingRecord(
                    source="hotel",
                    reference=leg.reference,
                    summary=f"{leg.title} · {leg.date} to {leg.check_out}",
                )
            )
            stays += 1
    if stays:
        _step(session, job, f"Confirmed {stays} Cinnamon hotel stays")
        done.append(f"{stays} hotel stays")

    for leg in session.legs:
        if leg.status == "booked":
            continue
        if leg.source == "railways" and leg.run_id:
            seats = await gateway_client.call_mcp(
                "railways.book_seats",
                {
                    "run_id": leg.run_id,
                    "travellers": session.traveller_tokens,
                    "idempotency_key": f"{session.session_id}-{leg.leg_id}",
                },
                token,
                consent_id=session.consent_id,
            )
            _trace(
                session,
                "railways.book_seats",
                "mcp_tool",
                f"Booked {seats['seats']} seats on {leg.date} (PNR {seats['pnr']})",
            )
            leg.status, leg.reference = "booked", str(seats["pnr"])
            session.bookings.append(
                BookingRecord(
                    source="railways",
                    reference=str(seats["pnr"]),
                    summary=f"{leg.title} · {leg.date} {leg.time} · {seats['seats']} seats",
                )
            )
            _step(session, job, f"Train seats booked, PNR {seats['pnr']}")
            done.append(f"train {seats['pnr']}")
        elif leg.source == "wildlife" and leg.slot_id:
            permit = await gateway_client.call_mcp(
                "wildlife.book_permit",
                {
                    "slot_id": leg.slot_id,
                    "pax": len(session.traveller_tokens),
                    "travellers": session.traveller_tokens,
                    "idempotency_key": f"{session.session_id}-{leg.leg_id}",
                },
                token,
                consent_id=session.consent_id,
            )
            _trace(
                session,
                "wildlife.book_permit",
                "mcp_tool",
                f"Issued Yala safari permit {permit['permit_no']}",
            )
            leg.status, leg.reference = "booked", str(permit["permit_no"])
            session.bookings.append(
                BookingRecord(
                    source="wildlife",
                    reference=str(permit["permit_no"]),
                    summary=(
                        f"{leg.title} · {leg.date} {leg.time} · "
                        f"{len(session.traveller_tokens)} guests"
                    ),
                )
            )
            _step(session, job, f"Safari permit issued, {permit['permit_no']}")
            done.append(f"safari permit {permit['permit_no']}")

    planned = await _plan_fleet(session)
    if planned:
        _step(session, job, f"Saved {planned} Cinnamon fleet rides with the fleet agent")
        done.append(f"{planned} fleet rides")
        waiting = sum(
            1 for leg in session.legs if leg.source == "fleet" and leg.status == "planned"
        )
        now = wallclock.time()
        _set_job(
            session,
            _job(session, "fleet")
            or JobOut(
                job_id="fleet",
                kind="fleet",
                label="Fleet agent",
                state="waiting",
                started_at=now,
            ),
            state="waiting" if waiting else "done",
            detail=(
                f"Confirms {waiting} more rides about {_window_text()} before each pickup"
                if waiting
                else "Every ride has a driver"
            ),
        )

    eta = next((leg for leg in session.legs if leg.source == "immigration"), None)
    if eta and eta.status != "submitted" and session.consent_id:
        task = await _submit_eta(session, token)
        eta.status, eta.reference = "submitted", task["id"]
        _step(session, job, "ETA applications sent to the Department of Immigration (A2A)")
        done.append(f"ETA applications ({_status_text(task) or 'in progress'})")
    return done


def _booked_text(session: TripSession, done: list[str]) -> str:
    text = f"All booked: {', '.join(done)}."
    confirmed = sum(
        1 for leg in session.legs if leg.source == "fleet" and leg.status == "scheduled"
    )
    waiting = [leg for leg in session.legs if leg.source == "fleet" and leg.status == "planned"]
    if waiting:
        already = (
            f" {confirmed} {'drive has' if confirmed == 1 else 'drives have'} a driver already;"
            f" the other {len(waiting)} stay planned."
            if confirmed
            else f" Your {len(waiting)} drives stay planned for now."
        )
        text += (
            f"{already} I don't tie up a car weeks ahead: the fleet agent re-checks each train "
            f"and park and confirms a driver about {_window_text()} before pickup."
        )
    open_tasks = [t for t in session.tasks.values() if t.state not in FINAL_TASK_STATES]
    if open_tasks:
        text += (
            " The ETA decision is with an immigration officer; it can take a few hours. "
            "I'll post the answer here the moment it arrives."
        )
    return text


def _window_text() -> str:
    return f"{get_settings().dispatch_window_hours} hours"


async def _plan_fleet(session: TripSession) -> int:
    token = await gateway_client.agent_token()
    count = 0
    for leg in session.legs:
        if leg.source != "fleet" or not leg.ride or leg.ride_id:
            continue
        params = leg.ride
        request = RideRequest(
            ride_date=date.fromisoformat(params["ride_date"]),
            kind=params["kind"],
            train_no=params.get("train_no") or "1005",
            park=params.get("park") or "yala",
            block=params.get("block"),
            session=params.get("session") or "morning",
            pickup=params["pickup"],
            riders=params["riders"],
            destination=params["destination"],
            pickup_time=params["pickup_time"],
        )
        try:
            ride = await fleet.plan_trip_ride(
                request,
                params["pickup"],
                int(params["drive"]),
                session.user_id,
                session.session_id,
                leg.title,
                token,
            )
        except HotelError as error:
            _trace(session, "fleet.plan_ride", "fleet", error.message, ok=False)
            leg.note = "The fleet desk will call you to arrange this ride."
            continue
        leg.ride_id = ride.ride_id
        count += 1
    await fleet.dispatch_due(trip_id=session.session_id, user_id=session.user_id)
    _sync_fleet(session)
    _trace(
        session,
        "fleet.plan_rides",
        "agent",
        f"Saved {count} rides; the fleet agent confirms each {_window_text()} before pickup",
    )
    return count


def _sync_fleet(session: TripSession) -> None:
    """Copy each ride's live state (time, driver, status) onto its leg and booking."""
    for leg in session.legs:
        if leg.source != "fleet" or not leg.ride_id:
            continue
        try:
            ride = fleet.to_out(fleet.get_ride(leg.ride_id, session.user_id))
        except HotelError:
            continue
        leg.status = ride.status
        leg.time = ride.pickup_at or leg.time
        if ride.status == "planned" and ride.dispatch_at:
            when = datetime.fromisoformat(ride.dispatch_at)
            leg.note = f"{_short(when.date())} at {when.strftime('%H:%M')}"
            leg.note = f"Driver confirmed from {leg.note}"
        elif ride.driver and ride.status in ("scheduled", "rescheduled"):
            leg.note = f"{ride.driver} · {ride.vehicle} · {ride.plate}"
            if ride.changes and ride.changes[-1].source != "Fleet agent":
                leg.note += f" · {ride.changes[-1].message}"
        elif ride.status == "cancelled":
            leg.note = ride.note or "Cancelled"
        summary = fleet.summary(ride)
        status = "planned" if ride.status == "planned" else "booked"
        existing = next((b for b in session.bookings if b.reference == ride.ride_id), None)
        if existing is None:
            session.bookings.append(
                BookingRecord(
                    source="fleet", reference=ride.ride_id, summary=summary, status=status
                )
            )
        elif existing.summary != summary or existing.status != status:
            existing.summary, existing.status = summary, status


async def _submit_eta(session: TripSession, token: str) -> dict[str, Any]:
    brief = session.brief
    submitted = await gateway_client.a2a_send(
        {
            "skill": "eta_application",
            "travellers": session.traveller_tokens,
            "arrival_date": brief.arrival_date.isoformat() if brief.arrival_date else None,
            "departure_date": brief.departure_date.isoformat() if brief.departure_date else None,
            "purpose": "tourism",
        },
        token,
        consent_id=session.consent_id,
    )
    task = _extract_task(submitted)
    _trace(session, "eta_application", "a2a", f"Submitted ETA task {task['id']}")
    if task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED":
        task = await answer_government_request(session, task, token)
    view = TaskStatusView(
        task_id=task["id"],
        skill="eta_application",
        state=_task_state_label(task["status"]["state"]),
        status_message=_status_text(task),
        travellers=await _parse_travellers(session, task),
    )
    session.tasks[task["id"]] = view
    now = wallclock.time()
    _set_job(
        session,
        JobOut(
            job_id=f"task:{task['id']}",
            kind="government",
            label="ETA decision · Department of Immigration",
            state="done" if view.state in FINAL_TASK_STATES else "waiting",
            detail=view.status_message or view.state,
            steps=[f"A2A task {task['id']} opened with the sovereign agent"],
            started_at=now,
        ),
    )
    return task


def _requested(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        data = part.get("data")
        if isinstance(data, dict) and data.get("request"):
            return str(data["request"])
    return None


async def answer_government_request(
    session: TripSession, task: dict[str, Any], token: str
) -> dict[str, Any]:
    if _requested(task) != "proof_of_accommodation":
        return task
    proof = rooms.find_booking_for_query(session.hotel_ref)
    answered = await gateway_client.a2a_send(
        proof, token, task_id=task["id"], context_id=task.get("contextId")
    )
    _trace(
        session,
        "proof_of_accommodation",
        "a2a",
        f"Answered the accommodation check from hotel records ({proof['booking_ref']})",
    )
    return _extract_task(answered)


async def refresh_session_status(session: TripSession) -> TripStateOut:
    if session.consent_request_id and session.consent_status == "pending":
        try:
            view = await gateway_client.read_consent_request(
                session.consent_request_id, await gateway_client.agent_token()
            )
            session.consent_status = str(view["status"])
            session.consent_id = view.get("consent_id")
        except HotelError as error:
            logger.warning("consent status refresh failed: %s", error.code)
    if session.tasks:
        token = await gateway_client.agent_token()
        for task_id in list(session.tasks):
            try:
                await refresh_government_task(session, task_id, token)
            except HotelError as error:
                logger.warning("task %s refresh failed: %s", task_id, error.message)
    _sync_fleet(session)
    save_session(session)
    return _to_out(session, "Updated live status.")


def view_session(session: TripSession) -> TripStateOut:
    _sync_fleet(session)
    last = next((m.text for m in reversed(session.messages) if m.role == "concierge"), "")
    return _to_out(session, last)


# --- Output --------------------------------------------------------------------------------


def _title(session: TripSession) -> str:
    brief = session.brief
    if brief.arrival_date and brief.days:
        stays = [
            REGION_LABEL.get(leg.property_id or "", "")
            for leg in session.legs
            if leg.source == "hotel"
        ]
        where = ", ".join(s for s in stays if s) or "Sri Lanka"
        return f"{brief.days} days from {_short(brief.arrival_date)} · {where}"
    return "New Sri Lanka trip"


def _itinerary(session: TripSession) -> list[DayOut]:
    brief = session.brief
    stays = [leg for leg in session.legs if leg.source == "hotel"]
    days: list[DayOut] = []
    for day_no in sorted({leg.day for leg in session.legs}):
        legs = [leg for leg in session.legs if leg.day == day_no]
        on = (
            brief.arrival_date + timedelta(days=day_no - 1)
            if brief.arrival_date and day_no > 0
            else None
        )
        sleep = None
        if on is not None:
            sleep = next(
                (
                    leg.title
                    for leg in stays
                    if leg.date <= on.isoformat() < (leg.check_out or leg.date)
                ),
                None,
            )
        days.append(
            DayOut(
                day=day_no,
                date=on.isoformat() if on else None,
                title=session.day_titles.get(day_no, f"Day {day_no}"),
                sleep=sleep,
                legs=[
                    LegOut(
                        leg_id=leg.leg_id,
                        source=leg.source,
                        time=leg.time,
                        title=leg.title,
                        detail=leg.detail,
                        status=leg.status,
                        note=leg.note,
                        price_lkr=leg.price_lkr,
                        reference=leg.reference,
                        ride_id=leg.ride_id,
                    )
                    for leg in legs
                ],
            )
        )
    # Free days between legs still deserve a line in the plan.
    if brief.arrival_date and brief.departure_date and days:
        known = {day.day for day in days}
        for day_no in range(1, (brief.departure_date - brief.arrival_date).days + 2):
            if day_no in known:
                continue
            on = brief.arrival_date + timedelta(days=day_no - 1)
            sleep = next(
                (leg.title for leg in stays if leg.date <= on.isoformat() < (leg.check_out or "")),
                None,
            )
            days.append(
                DayOut(
                    day=day_no,
                    date=on.isoformat(),
                    title=session.day_titles.get(day_no, "A free day"),
                    sleep=sleep,
                    legs=[],
                )
            )
        days.sort(key=lambda day: day.day)
    return days


def _estimate(session: TripSession) -> EstimateOut | None:
    if not session.legs:
        return None
    total = {"hotel": 0, "fleet": 0, "government": 0}
    for leg in session.legs:
        if leg.status in ("later", "cancelled"):
            continue
        key = leg.source if leg.source in ("hotel", "fleet") else "government"
        total[key] += leg.price_lkr
    return EstimateOut(
        hotel_lkr=total["hotel"],
        fleet_lkr=total["fleet"],
        government_lkr=total["government"],
        total_lkr=sum(total.values()),
    )


def _plan_items(session: TripSession) -> list[PlanItem]:
    return [
        PlanItem(
            source=leg.source,
            title=leg.title,
            detail=f"{leg.date}{' ' + leg.time if leg.time else ''} · {leg.detail}",
            adapted_note=leg.note if leg.source in ("railways", "wildlife") else None,
        )
        for leg in session.legs
    ]


def _to_out(session: TripSession, reply: str) -> TripStateOut:
    brief = session.brief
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
        stage=session.stage,
        title=_title(session),
        reply=reply,
        suggestions=session.suggestions,
        brief=BriefOut(
            arrival_date=brief.arrival_date.isoformat() if brief.arrival_date else None,
            departure_date=brief.departure_date.isoformat() if brief.departure_date else None,
            days=brief.days,
            pax=brief.pax,
            interests=list(brief.interests),
            pace=brief.pace,
            travel_class=brief.travel_class,
            trains=brief.trains,
            include_eta=brief.include_eta,
        ),
        itinerary=_itinerary(session),
        plan=_plan_items(session),
        estimate=_estimate(session),
        consent=consent,
        bookings=session.bookings,
        tasks=list(session.tasks.values()),
        tool_trace=session.tool_trace,
        messages=session.messages,
        jobs=session.jobs,
    )
