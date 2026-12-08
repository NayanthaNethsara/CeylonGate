import logging
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel

from cg_hotel import gateway_client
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

RideStatus = Literal["scheduled", "rescheduled", "cancelled"]


class FleetTraceItem(BaseModel):
    name: str
    kind: Literal["mcp_tool", "event"]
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


_rides: dict[str, Ride] = {}


def reset_rides() -> None:
    _rides.clear()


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


def _train_view(run: dict[str, Any]) -> TrainView:
    return TrainView(
        train_no=run["train_no"],
        name=run["name"],
        station=run["origin"],
        depart_time=run["depart_time"][:5],
        status=run["status"],
        delay_minutes=int(run.get("delay_minutes") or 0),
        platform=run.get("platform"),
        run_id=run.get("run_id"),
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


async def _plan(
    ride_request: RideRequest, drive: int, token: str, trace: list[FleetTraceItem]
) -> Plan:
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
    _rides[ride.ride_id] = ride
    return to_out(ride)


def transfer_request(run_id: str, guests: int) -> str:
    train_no, *date_parts = run_id.split("-")
    day = "-".join(date_parts[:3])
    pickup = get_settings().fleet_pickup
    riders = max(1, min(guests, 6))
    return (
        f"Drop us at Kandy station for train {train_no} on {day} for {riders} people, "
        f"pick us up from {pickup}"
    )


async def book_trip_transfer(
    run: dict[str, Any] | None, run_id: str, guests: int, user_id: str
) -> RideOut:
    """Schedule a Cinnamon fleet station transfer from the already-planned train run."""
    if not run or run.get("status") == "cancelled":
        return await request_ride(transfer_request(run_id, guests), user_id, booked_by="concierge")
    _, *date_parts = run_id.split("-")
    ride_date = date.fromisoformat("-".join(date_parts[:3]))
    ride_request = RideRequest(
        ride_date=ride_date,
        kind="station",
        train_no=run["train_no"],
        pickup=get_settings().fleet_pickup,
        riders=max(1, min(guests, 6)),
    )
    pickup, drive = _pickup_and_drive(ride_request)
    view = _train_view(run)
    pickup_at = _station_pickup(ride_date, view, drive)
    plan = Plan(True, pickup_at, f"{run['origin']} railway station", train=view)
    ride = Ride(
        ride_id=f"ride_{secrets.token_hex(6)}",
        user_id=user_id,
        request=ride_request,
        pickup=pickup,
        drive_minutes=drive,
        plan=plan,
        status="scheduled",
        trace=[],
        booked_by="concierge",
    )
    _rides[ride.ride_id] = ride
    return to_out(ride)


def summary(ride: RideOut) -> str:
    pickup = ride.pickup_at or "no pickup"
    train = ride.train
    train_text = f" for train {train.train_no} at {train.depart_time}" if train else ""
    return (
        f"Fleet pickup {pickup} from {ride.pickup} to {ride.drop_off}{train_text} "
        f"· {ride.status} · LKR {ride.fare_lkr:,}"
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
        ride.status = "rescheduled" if new.possible else "cancelled"
    ride.plan = new
    return to_out(ride)


def _event_touches(ride: Ride, data: dict[str, Any]) -> bool:
    service = data.get("service")
    target = str(data.get("target"))
    day = ride.request.ride_date.isoformat()
    if service == "railways" and ride.request.kind == "station":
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
