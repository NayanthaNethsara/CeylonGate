import logging
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter

from cg_hotel import gateway_client, store
from cg_hotel.catalog import VEHICLES
from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError
from cg_hotel.ride import RideRequest, understand

logger = logging.getLogger(__name__)

STATION_BUFFER_MINUTES = 20
GATE_BUFFER_MINUTES = 15
GATE_OPENS = {"morning": time(6, 0), "afternoon": time(14, 30)}
DEFAULT_DRIVE_MINUTES = {"station": 25, "safari": 40}
DRIVE_MINUTES = {
    "station": {
        "kandy city": 15,
        "cinnamon citadel": 20,
        "peradeniya": 20,
        "katugastota": 20,
        "cinnamon life": 25,
        "colombo 03": 20,
    },
    "safari": {
        "cinnamon wild": 25,
        "tissamaharama": 35,
        "kataragama": 45,
        "hambantota": 60,
    },
}
DEFAULT_PICKUP = {"station": "Kandy city centre", "safari": "Tissamaharama"}
BASE_FARE_LKR = 300
FARE_PER_MINUTE_LKR = 90

# planned: saved with a trip, not yet given to a driver. The fleet agent confirms it inside
# the dispatch window before pickup; from then on it is scheduled.
RideStatus = Literal["planned", "scheduled", "rescheduled", "cancelled"]
KEEP_SECONDS = 120 * 86_400
MAX_RIDES_PER_GUEST = 80


class FleetTraceItem(BaseModel):
    name: str
    kind: Literal["mcp_tool", "event", "agent"]
    detail: str
    status: Literal["ok", "error"] = "ok"


class TrainView(BaseModel):
    train_no: str
    name: str
    station: str
    depart_time: str
    status: str
    delay_minutes: int
    platform: str | None = None
    run_id: str | None = None
    arrive_time: str | None = None


class ParkView(BaseModel):
    park: str
    block_id: str
    block_name: str
    session: str
    gate_time: str


class RideChange(BaseModel):
    at: str
    source: str
    message: str


class RideOut(BaseModel):
    ride_id: str
    status: RideStatus
    kind: str
    ride_date: str
    pickup: str
    pickup_at: str | None
    drop_off: str
    fare_lkr: int
    riders: int
    reply: str
    note: str | None
    train: TrainView | None
    park: ParkView | None
    changes: list[RideChange]
    trace: list[FleetTraceItem]
    booked_by: str | None = None
    created_at: str
    title: str | None = None
    trip_id: str | None = None
    dispatch_at: str | None = None
    driver: str | None = None
    vehicle: str | None = None
    plate: str | None = None


@dataclass
class Plan:
    possible: bool
    pickup_at: str | None
    drop_off: str
    note: str | None = None
    train: TrainView | None = None
    park: ParkView | None = None


@dataclass
class Ride:
    ride_id: str
    user_id: str
    request: RideRequest
    pickup: str
    drive_minutes: int
    plan: Plan
    status: RideStatus = "scheduled"
    changes: list[RideChange] = field(default_factory=list)
    trace: list[FleetTraceItem] = field(default_factory=list)
    booked_by: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    title: str | None = None
    trip_id: str | None = None
    driver: str | None = None
    vehicle: str | None = None
    plate: str | None = None


_rides: dict[str, Ride] = {}
_adapter = TypeAdapter(Ride)


def reset_rides() -> None:
    _rides.clear()


def load_rides() -> None:
    for ride in store.load_all("ride", _adapter, KEEP_SECONDS):
        _rides[ride.ride_id] = ride


def save(ride: Ride) -> None:
    store.save("ride", ride.ride_id, ride.user_id, ride, _adapter)


def _keep(ride: Ride) -> None:
    mine = sorted(
        (r for r in _rides.values() if r.user_id == ride.user_id), key=lambda r: r.created_at
    )
    for old in mine[: max(0, len(mine) - MAX_RIDES_PER_GUEST + 1)]:
        _rides.pop(old.ride_id, None)
        store.forget("ride", old.ride_id)
    _rides[ride.ride_id] = ride
    save(ride)


def get_ride(ride_id: str, user_id: str) -> Ride:
    ride = _rides.get(ride_id)
    if ride is None:
        raise HotelError("NOT_FOUND", "Ride not found")
    if ride.user_id != user_id:
        raise HotelError("FORBIDDEN", "Not your ride")
    return ride


def list_rides(user_id: str) -> list[RideOut]:
    mine = [ride for ride in _rides.values() if ride.user_id == user_id]
    return [to_out(ride) for ride in sorted(mine, key=lambda r: r.created_at, reverse=True)]


def _today() -> date:
    return date.today()


def _clock(moment: datetime) -> str:
    return moment.strftime("%H:%M")


def _pickup_and_drive(request: RideRequest) -> tuple[str, int]:
    pickup = request.pickup or DEFAULT_PICKUP[request.kind]
    wanted = pickup.lower()
    for area, minutes in DRIVE_MINUTES[request.kind].items():
        if area in wanted:
            return pickup, minutes
    return pickup, DEFAULT_DRIVE_MINUTES[request.kind]


def _trace(
    trace: list[FleetTraceItem],
    name: str,
    detail: str,
    kind: Literal["mcp_tool", "event"] = "mcp_tool",
) -> None:
    trace.append(FleetTraceItem(name=name, kind=kind, detail=detail))


def _train_view(run: dict[str, Any], station: str | None = None) -> TrainView:
    return TrainView(
        train_no=run["train_no"],
        name=run["name"],
        station=station or run["origin"],
        depart_time=run["depart_time"][:5],
        status=run.get("status", "running"),
        delay_minutes=int(run.get("delay_minutes") or 0),
        platform=run.get("platform"),
        run_id=run.get("run_id"),
        arrive_time=str(run["arrive_time"])[:5] if run.get("arrive_time") else None,
    )


def _station_pickup(day: date, train: TrainView, drive_minutes: int) -> str:
    departs = datetime.combine(day, time.fromisoformat(train.depart_time))
    lead_minutes = drive_minutes + STATION_BUFFER_MINUTES
    return _clock(departs + timedelta(minutes=train.delay_minutes - lead_minutes))


async def plan_station(
    request: RideRequest, drive_minutes: int, token: str, trace: list[FleetTraceItem]
) -> Plan:
    day = request.ride_date.isoformat()
    schedule = await gateway_client.call_mcp(
        "railways.get_train_schedule", {"train_no": request.train_no}, token
    )
    train = schedule["train"]
    _trace(trace, "railways.get_train_schedule", f"Train {request.train_no} {train['name']}")
    found = await gateway_client.call_mcp(
        "railways.search_trains",
        {"origin": train["origin"], "destination": train["destination"], "date": day},
        token,
    )
    _trace(trace, "railways.search_trains", f"{train['origin']} to {train['destination']} on {day}")
    runs = sorted(found.get("runs", []), key=lambda run: run["depart_time"])
    ours = next((run for run in runs if run["train_no"] == request.train_no), None)
    drop_off = f"{train['origin']} railway station"
    if ours is None and train.get("depart_time") and request.ride_date > _today() + timedelta(20):
        # Seats for far-off dates are not on sale yet: time the pickup from the timetable;
        # the fleet agent re-checks the live train before it confirms the driver.
        view = _train_view({**train, "train_no": request.train_no, "status": "running"})
        return Plan(
            True,
            _station_pickup(request.ride_date, view, drive_minutes),
            drop_off,
            "Timetable time; the fleet agent checks the live train before confirming.",
            view,
        )
    if ours is None:
        return Plan(False, None, drop_off, f"Train {request.train_no} does not run on {day}.")
    if ours["status"] != "cancelled":
        view = _train_view(ours)
        pickup_at = _station_pickup(request.ride_date, view, drive_minutes)
        return Plan(True, pickup_at, drop_off, train=view)
    why = f" ({ours['cancel_reason']})" if ours.get("cancel_reason") else ""
    cancelled = f"Train {ours['train_no']} {ours['name']} is cancelled on {day}{why}"
    later = next(
        (
            run
            for run in runs
            if run["train_no"] != request.train_no
            and run["status"] != "cancelled"
            and run["depart_time"] > ours["depart_time"]
        ),
        None,
    )
    if later is None:
        return Plan(False, None, drop_off, f"{cancelled}, and no later train runs that day.")
    view = _train_view(later)
    return Plan(
        True,
        _station_pickup(request.ride_date, view, drive_minutes),
        drop_off,
        f"{cancelled}, so the pickup now matches the {view.depart_time} {view.name}.",
        view,
    )


async def plan_safari(
    request: RideRequest, drive_minutes: int, token: str, trace: list[FleetTraceItem]
) -> Plan:
    day = request.ride_date.isoformat()
    status = await gateway_client.call_mcp(
        "wildlife.get_park_status", {"park": request.park, "date": day}, token
    )
    _trace(trace, "wildlife.get_park_status", f"{request.park.title()} blocks on {day}")
    blocks = status.get("blocks", [])
    park_name = request.park.title()
    drop_off = f"{park_name} National Park entrance"
    if not blocks:
        return Plan(False, None, drop_off, f"{park_name} has no blocks listed for {day}.")
    wanted_id = f"{request.park}-b{request.block}" if request.block else blocks[0]["block_id"]
    wanted = next((block for block in blocks if block["block_id"] == wanted_id), blocks[0])
    open_blocks = [block for block in blocks if block["status"] == "open"]
    chosen = wanted if wanted["status"] == "open" else (open_blocks[0] if open_blocks else None)
    note = None
    if chosen is not wanted:
        why = f" ({wanted['reason']})" if wanted.get("reason") else ""
        closed = f"{park_name} {wanted['name']} is closed on {day}{why}"
        if chosen is None:
            return Plan(False, None, drop_off, f"{closed}, and every other block is closed too.")
        note = f"{closed}, so the drop-off is set for {chosen['name']} instead."
    gate = datetime.combine(request.ride_date, GATE_OPENS[request.session])
    pickup_at = _clock(gate - timedelta(minutes=drive_minutes + GATE_BUFFER_MINUTES))
    view = ParkView(
        park=request.park,
        block_id=chosen["block_id"],
        block_name=chosen["name"],
        session=request.session,
        gate_time=_clock(gate),
    )
    return Plan(True, pickup_at, f"{drop_off} ({chosen['name']})", note, park=view)


async def plan_meet(request: RideRequest, token: str, trace: list[FleetTraceItem]) -> Plan:
    """Wait at the arrival station and leave when the guest's train gets in."""
    day = request.ride_date.isoformat()
    schedule = await gateway_client.call_mcp(
        "railways.get_train_schedule", {"train_no": request.train_no}, token
    )
    train = schedule["train"]
    found = await gateway_client.call_mcp(
        "railways.search_trains",
        {"origin": train["origin"], "destination": train["destination"], "date": day},
        token,
    )
    _trace(trace, "railways.search_trains", f"Train {request.train_no} arrival on {day}")
    destination = request.destination or "the hotel"
    ours = next((r for r in found.get("runs", []) if r["train_no"] == request.train_no), None)
    if ours is None:
        # Seats for far-off dates are not on sale yet: keep the timetable time for now.
        arrives = str(train.get("arrive_time") or "")[:5]
        return Plan(
            True,
            arrives or request.pickup_time,
            destination,
            "Timetable time; the fleet agent checks the live train before confirming.",
        )
    view = _train_view(ours, station=train["destination"])
    if ours.get("status") == "cancelled":
        why = f" ({ours['cancel_reason']})" if ours.get("cancel_reason") else ""
        return Plan(
            False,
            None,
            destination,
            f"Train {ours['train_no']} {ours['name']} is cancelled on {day}{why}.",
            view,
        )
    arrives = datetime.combine(request.ride_date, time.fromisoformat(view.arrive_time or "12:00"))
    pickup_at = _clock(arrives + timedelta(minutes=view.delay_minutes + 10))
    return Plan(True, pickup_at, destination, None, view)


def plan_transfer(request: RideRequest) -> Plan:
    return Plan(True, request.pickup_time or "10:00", request.destination or "the hotel")


async def _plan(
    ride_request: RideRequest, drive: int, token: str, trace: list[FleetTraceItem]
) -> Plan:
    if ride_request.kind == "transfer":
        return plan_transfer(ride_request)
    if ride_request.kind == "meet":
        return await plan_meet(ride_request, token, trace)
    if ride_request.kind == "safari":
        return await plan_safari(ride_request, drive, token, trace)
    return await plan_station(ride_request, drive, token, trace)


def fare_for(drive_minutes: int) -> int:
    return BASE_FARE_LKR + drive_minutes * FARE_PER_MINUTE_LKR


def _reply(ride: Ride) -> str:
    plan = ride.plan
    if not plan.possible:
        return f"I can't schedule this ride. {plan.note}"
    parts = [f"Pickup at {plan.pickup_at} from {ride.pickup}, drop-off at {plan.drop_off}."]
    if ride.status == "planned":
        parts.append(
            f"The fleet agent confirms the driver and the exact time from {dispatch_at(ride)}."
        )
    elif ride.driver:
        parts.append(f"Driver {ride.driver}, {ride.vehicle} ({ride.plate}).")
    if plan.train:
        late = f", running {plan.train.delay_minutes} min late" if plan.train.delay_minutes else ""
        platform = f", platform {plan.train.platform}" if plan.train.platform else ""
        parts.append(
            f"Timed for train {plan.train.train_no} {plan.train.name} at "
            f"{plan.train.depart_time}{late}{platform}."
        )
    if plan.park:
        parts.append(f"The {plan.park.session} gate opens at {plan.park.gate_time}.")
    if plan.note:
        parts.append(plan.note)
    parts.append("I'll move the pickup if the government announces a delay or closure.")
    return " ".join(parts)


def to_out(ride: Ride) -> RideOut:
    return RideOut(
        ride_id=ride.ride_id,
        status=ride.status,
        kind=ride.request.kind,
        ride_date=ride.request.ride_date.isoformat(),
        pickup=ride.pickup,
        pickup_at=ride.plan.pickup_at,
        drop_off=ride.plan.drop_off,
        fare_lkr=fare_for(ride.drive_minutes),
        riders=ride.request.riders,
        reply=_reply(ride),
        note=ride.plan.note,
        train=ride.plan.train,
        park=ride.plan.park,
        changes=ride.changes,
        trace=ride.trace,
        booked_by=ride.booked_by,
        created_at=ride.created_at,
        title=ride.title,
        trip_id=ride.trip_id,
        dispatch_at=dispatch_at(ride) if ride.status == "planned" else None,
        driver=ride.driver,
        vehicle=ride.vehicle,
        plate=ride.plate,
    )


async def request_ride(message: str, user_id: str, booked_by: str | None = None) -> RideOut:
    ride_request = await understand(message, _today())
    pickup, drive = _pickup_and_drive(ride_request)
    trace: list[FleetTraceItem] = []
    plan = await _plan(ride_request, drive, await gateway_client.agent_token(), trace)
    ride = Ride(
        ride_id=f"ride_{secrets.token_hex(6)}",
        user_id=user_id,
        request=ride_request,
        pickup=pickup,
        drive_minutes=drive,
        plan=plan,
        status="scheduled" if plan.possible else "cancelled",
        trace=trace,
        booked_by=booked_by,
    )
    if plan.possible:
        _assign(ride)
    _keep(ride)
    return to_out(ride)


async def plan_trip_ride(
    request: RideRequest,
    pickup: str,
    drive_minutes: int,
    user_id: str,
    trip_id: str,
    title: str,
    token: str | None = None,
) -> Ride:
    """Save a ride that belongs to a trip. It stays planned: no driver is held until the
    dispatch window before pickup, when the fleet agent re-checks and confirms it."""
    trace: list[FleetTraceItem] = []
    plan = await _plan(request, drive_minutes, token or await gateway_client.agent_token(), trace)
    ride = Ride(
        ride_id=f"ride_{secrets.token_hex(6)}",
        user_id=user_id,
        request=request,
        pickup=pickup,
        drive_minutes=drive_minutes,
        plan=plan,
        status="planned" if plan.possible else "cancelled",
        trace=trace,
        booked_by="concierge",
        title=title,
        trip_id=trip_id,
    )
    _trace(
        ride.trace,
        "fleet.plan_ride",
        f"Saved for {request.ride_date.isoformat()}; confirms from {dispatch_at(ride)}",
        kind="agent",
    )
    _keep(ride)
    return ride


def trip_rides(trip_id: str, user_id: str) -> list[Ride]:
    rides = [r for r in _rides.values() if r.trip_id == trip_id and r.user_id == user_id]
    return sorted(rides, key=_starts_at)


def _starts_at(ride: Ride) -> datetime:
    clock = ride.plan.pickup_at or ride.request.pickup_time or "00:00"
    return datetime.combine(ride.request.ride_date, time.fromisoformat(clock))


def dispatch_at(ride: Ride) -> str:
    window = timedelta(hours=get_settings().dispatch_window_hours)
    return (_starts_at(ride) - window).isoformat(timespec="minutes")


def _assign(ride: Ride) -> None:
    index = int(ride.ride_id.removeprefix("ride_")[:4] or "0", 16) % len(VEHICLES)
    ride.driver, ride.vehicle, ride.plate = VEHICLES[index]


def _now() -> datetime:
    return datetime.now()


async def dispatch_due(
    now: datetime | None = None, user_id: str | None = None, trip_id: str | None = None
) -> list[str]:
    """The fleet agent's round: confirm every planned ride whose dispatch window has opened.
    It re-reads the train or park first, so the driver gets the time that holds today."""
    moment = now or _now()
    window = timedelta(hours=get_settings().dispatch_window_hours)
    due = [
        ride
        for ride in _rides.values()
        if ride.status == "planned"
        and (user_id is None or ride.user_id == user_id)
        and (trip_id is None or ride.trip_id == trip_id)
        and _starts_at(ride) - window <= moment
    ]
    if not due:
        return []
    token = await gateway_client.agent_token()
    confirmed: list[str] = []
    for ride in due:
        try:
            ride.plan = await _plan(ride.request, ride.drive_minutes, token, ride.trace)
        except HotelError as error:
            logger.warning("fleet agent could not re-check %s: %s", ride.ride_id, error.message)
            continue
        if not ride.plan.possible:
            ride.status = "cancelled"
            ride.changes.append(
                RideChange(at=_clock(moment), source="Fleet agent", message=ride.plan.note or "")
            )
            save(ride)
            continue
        _assign(ride)
        ride.status = "scheduled"
        message = (
            f"Confirmed: {ride.driver} picks you up at {ride.plan.pickup_at} "
            f"in a {ride.vehicle} ({ride.plate})."
        )
        ride.changes.append(RideChange(at=_clock(moment), source="Fleet agent", message=message))
        _trace(ride.trace, "fleet.dispatch", message, kind="agent")
        save(ride)
        confirmed.append(ride.ride_id)
    return confirmed


def cancel_trip_rides(trip_id: str, user_id: str) -> None:
    for ride in trip_rides(trip_id, user_id):
        if ride.status != "cancelled":
            ride.status = "cancelled"
            save(ride)


def summary(ride: RideOut) -> str:
    pickup = ride.pickup_at or "no pickup"
    train = ride.train
    train_text = f" for train {train.train_no} at {train.depart_time}" if train else ""
    state = (
        f"planned, confirms from {ride.dispatch_at.replace('T', ' ')}"
        if ride.status == "planned" and ride.dispatch_at
        else ride.status
    )
    return (
        f"{ride.ride_date} {pickup} · {ride.pickup} to {ride.drop_off}{train_text} "
        f"· {state} · LKR {ride.fare_lkr:,}"
    )


def _describe(old: Plan, new: Plan) -> str | None:
    if not new.possible:
        return new.note if old.possible or new.note != old.note else None
    parts: list[str] = []
    if new.note and new.note != old.note:
        parts.append(new.note.rstrip("."))
    elif new.train and old.train and new.train.delay_minutes != old.train.delay_minutes:
        parts.append(
            f"Train {new.train.train_no} is now {new.train.delay_minutes} min late"
            if new.train.delay_minutes
            else f"Train {new.train.train_no} is back on time"
        )
    elif new.park and old.park and new.park.block_id != old.park.block_id:
        parts.append(f"Drop-off moved to {new.park.block_name}")
    if new.pickup_at != old.pickup_at:
        moved = f"pickup moved from {old.pickup_at} to {new.pickup_at}"
        parts.append(moved if parts else moved[0].upper() + moved[1:])
    return "; ".join(parts) + "." if parts else None


async def refresh(ride: Ride, source: str, token: str | None = None) -> RideOut:
    new = await _plan(
        ride.request, ride.drive_minutes, token or await gateway_client.agent_token(), ride.trace
    )
    message = _describe(ride.plan, new)
    if message:
        ride.changes.append(
            RideChange(at=datetime.now().strftime("%H:%M:%S"), source=source, message=message)
        )
        if not new.possible:
            ride.status = "cancelled"
        elif ride.status != "planned":
            ride.status = "rescheduled"
    ride.plan = new
    save(ride)
    return to_out(ride)


def _event_touches(ride: Ride, data: dict[str, Any]) -> bool:
    service = data.get("service")
    target = str(data.get("target"))
    day = ride.request.ride_date.isoformat()
    if ride.status == "cancelled":
        return False
    if service == "railways" and ride.request.kind in ("station", "meet"):
        trains = {ride.request.train_no, ride.plan.train.train_no if ride.plan.train else None}
        runs = {f"{train}-{day}" for train in trains if train}
        if target not in trains and not any(target.startswith(run) for run in runs):
            return False
    elif service == "wildlife" and ride.request.kind == "safari":
        if not target.startswith(f"{ride.request.park}-"):
            return False
    else:
        return False
    starts, ends = data.get("from"), data.get("to")
    if starts in (None, "None"):
        return True
    return starts <= day <= (ends if ends not in (None, "None") else starts)


async def apply_event(event: dict[str, Any]) -> list[str]:
    """Re-plan every ride a government state change touches. Returns the updated ride IDs."""
    if event.get("type") != "state.changed":
        return []
    data = event.get("data", {})
    touched = [ride for ride in _rides.values() if _event_touches(ride, data)]
    if not touched:
        return []
    token = await gateway_client.agent_token()
    reason = data.get("reason") or "no reason given"
    for ride in touched:
        _trace(
            ride.trace,
            "state.changed",
            f"{data.get('action')} {data.get('target')} ({reason})",
            kind="event",
        )
        try:
            await refresh(ride, "Government event", token)
        except HotelError as error:
            logger.warning("could not re-plan %s after event: %s", ride.ride_id, error.message)
    return [ride.ride_id for ride in touched]
