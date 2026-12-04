from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.events import publish_event
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.demand import CARRIAGE_SEATS, HORIZON_DAYS, LOAD_THRESHOLD, scan, spare_carriages
from cg_portal.models import Suggestion

router = APIRouter(prefix="/supervisor", tags=["supervisor"])
Capacity = Annotated[Grant, Depends(requires("approve_capacity"))]


class SuggestionOut(BaseModel):
    id: str
    type: str
    target: str
    evidence: dict[str, Any]
    ai_text: str
    status: str
    decided_by: str | None
    decided_at: datetime | None
    created_at: datetime


@router.get("/suggestions", response_model=list[SuggestionOut])
async def suggestions(
    _grant: Capacity, session: Session, status: str | None = None
) -> list[SuggestionOut]:
    query = select(Suggestion).order_by(Suggestion.created_at)
    if status:
        query = query.where(Suggestion.status == status)
    return [
        SuggestionOut.model_validate(row, from_attributes=True)
        for row in await session.scalars(query)
    ]


@router.post("/scan", response_model=list[str])
async def run_scan(_grant: Capacity, session: Session) -> list[str]:
    return await scan(session)


async def _open(session: Session, suggestion_id: str) -> Suggestion:
    suggestion = await session.get(Suggestion, suggestion_id)
    if suggestion is None:
        raise CGError("NOT_FOUND", "Suggestion not found")
    if suggestion.status != "open":
        raise CGError("CONFLICT", f"This suggestion is already {suggestion.status}")
    return suggestion


@router.post("/suggestions/{suggestion_id}/approve")
async def approve(suggestion_id: str, grant: Capacity, session: Session) -> dict[str, Any]:
    suggestion = await _open(session, suggestion_id)
    if await spare_carriages(session) == 0:
        raise CGError("CONFLICT", "No spare carriage is left at the depot")
    run = await gateway(
        "POST",
        "/internal/capacity",
        json={"run_id": suggestion.target, "seats": CARRIAGE_SEATS, "decided_by": grant.staff.id},
    )
    suggestion.status = "approved"
    suggestion.decided_by = grant.staff.id
    suggestion.decided_at = datetime.now(UTC)
    await session.commit()
    await publish_event(
        "suggestion.decided", {"suggestion_id": suggestion.id, "decision": "approved"}
    )
    return {
        "suggestion": SuggestionOut.model_validate(suggestion, from_attributes=True),
        "run": run,
    }


@router.post("/suggestions/{suggestion_id}/decline", response_model=SuggestionOut)
async def decline(suggestion_id: str, grant: Capacity, session: Session) -> SuggestionOut:
    suggestion = await _open(session, suggestion_id)
    suggestion.status = "declined"
    suggestion.decided_by = grant.staff.id
    suggestion.decided_at = datetime.now(UTC)
    await session.commit()
    await publish_event(
        "suggestion.decided", {"suggestion_id": suggestion.id, "decision": "declined"}
    )
    return SuggestionOut.model_validate(suggestion, from_attributes=True)


class TrainOption(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    depart_time: str


class LoadPoint(BaseModel):
    date: date
    run_id: str
    load_factor: float
    available_partner: int
    available_citizen: int
    fare_lkr: int = 0
    capacity: int = 0
    carriages: int = 1
    booked_partner: int = 0
    booked_citizen: int = 0
    status: str = "running"
    delay_minutes: int = 0
    platform: str | None = None
    cancel_reason: str | None = None


class LoadOut(BaseModel):
    train_no: str
    travel_class: str
    threshold: float
    spare_carriages: int
    trains: list[TrainOption]
    points: list[LoadPoint]


def _train_options(catalog: list[dict[str, Any]]) -> list[TrainOption]:
    return sorted(
        (
            TrainOption(
                train_no=str(train["train_no"]),
                name=str(train["name"]),
                origin=str(train["origin"]),
                destination=str(train["destination"]),
                depart_time=str(train["depart_time"])[:5],
            )
            for train in catalog
        ),
        key=lambda item: (item.origin, item.depart_time, item.train_no),
    )


def _today() -> date:
    return date.today()


@router.get("/load", response_model=LoadOut)
async def load(
    _grant: Capacity, session: Session, train_no: str = "1005", travel_class: str = "second"
) -> LoadOut:
    start = _today()
    end = start + timedelta(days=HORIZON_DAYS - 1)
    runs = await gateway(
        "GET",
        "/internal/railways/runs",
        params={
            "train_no": train_no,
            "class": travel_class,
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
        },
    )
    catalog = await gateway("GET", "/internal/railways/trains")
    return LoadOut(
        train_no=train_no,
        travel_class=travel_class,
        threshold=LOAD_THRESHOLD,
        spare_carriages=await spare_carriages(session),
        trains=_train_options(catalog),
        points=[LoadPoint.model_validate(run) for run in runs],
    )


class TrainScheduleOut(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str] = Field(default_factory=list)
    depart_time: str
    arrive_time: str
    classes: list[str]
    fares_lkr: dict[str, int] = Field(default_factory=dict)
    active: bool = True
    status: Literal["running", "delayed", "cancelled"]
    cancelled_dates: list[str]
    cancel_reason: str | None = None


class TrainCreateIn(BaseModel):
    train_no: str = Field(pattern=r"^\d{4}$")
    name: str = Field(min_length=2, max_length=80)
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time
    arrive_time: time
    classes: list[Literal["first", "second", "observation"]] = Field(min_length=1)
    fares_lkr: dict[Literal["first", "second", "observation"], int] | None = None


class TrainUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    origin: str | None = Field(default=None, min_length=2, max_length=60)
    destination: str | None = Field(default=None, min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time | None = None
    arrive_time: time | None = None
    fares_lkr: dict[Literal["first", "second", "observation"], int] | None = None
    active: bool | None = None


class TrainStatusUpdateIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"]
    date_from: date
    date_to: date
    delay_minutes: int = Field(default=0, ge=0, le=720)
    reason: str | None = None


class RunGenerateIn(BaseModel):
    train_no: str | None = None
    date_from: date
    date_to: date


class RunUpdateIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"] | None = None
    delay_minutes: int | None = Field(default=None, ge=0, le=720)
    platform: str | None = Field(default=None, max_length=16)
    cancel_reason: str | None = None
    capacity: int | None = Field(default=None, gt=0, le=1000)


class AddCarriageIn(BaseModel):
    seats: int = Field(default=CARRIAGE_SEATS, gt=0, le=200)


class CounterBookingIn(BaseModel):
    run_id: str
    seats: int = Field(ge=1, le=12)
    passenger_ref: str = Field(default="COUNTER", min_length=2, max_length=40)


class RailBookingOut(BaseModel):
    pnr: str
    run_id: str
    train_no: str
    train_name: str
    origin: str
    destination: str
    date: date
    travel_class: str
    seats: int
    coach: str = "B1"
    seat_numbers: list[str] = Field(default_factory=list)
    fare_lkr: int = 0
    channel: str
    status: str
    checked_in_at: datetime | None = None
    created_at: datetime


@router.get("/summary")
async def summary(_grant: Capacity) -> dict[str, Any]:
    return await gateway("GET", "/internal/railways/summary")


@router.get("/trains", response_model=list[TrainScheduleOut])
async def list_trains(_grant: Capacity) -> list[TrainScheduleOut]:
    start = _today()
    end = start + timedelta(days=HORIZON_DAYS - 1)
    catalog = await gateway("GET", "/internal/railways/trains")
    runs = await gateway(
        "GET",
        "/internal/railways/runs",
        params={"date_from": start.isoformat(), "date_to": end.isoformat()},
    )
    cancelled_dates: dict[str, list[str]] = {}
    delayed: set[str] = set()
    reasons: dict[str, str] = {}
    for run in runs:
        number = str(run["train_no"])
        status = run.get("status")
        if status == "delayed":
            delayed.add(number)
        if status != "cancelled":
            continue
        day = str(run["date"])
        dates = cancelled_dates.setdefault(number, [])
        if day not in dates:
            dates.append(day)
        if number not in reasons and run.get("cancel_reason"):
            reasons[number] = str(run["cancel_reason"])
    schedules = []
    for train in catalog:
        number = str(train["train_no"])
        if cancelled_dates.get(number):
            overall_status: Literal["running", "delayed", "cancelled"] = "cancelled"
        elif number in delayed:
            overall_status = "delayed"
        else:
            overall_status = "running"
        schedules.append(
            TrainScheduleOut(
                train_no=number,
                name=str(train["name"]),
                origin=str(train["origin"]),
                destination=str(train["destination"]),
                stops=[str(item) for item in train.get("stops", [])],
                depart_time=str(train["depart_time"])[:5],
                arrive_time=str(train["arrive_time"])[:5],
                classes=[str(item) for item in train["classes"]],
                fares_lkr={str(k): int(v) for k, v in train.get("fares_lkr", {}).items()},
                active=bool(train.get("active", True)),
                status=overall_status,
                cancelled_dates=sorted(cancelled_dates.get(number, [])),
                cancel_reason=reasons.get(number),
            )
        )
    return sorted(schedules, key=lambda item: (item.origin, item.depart_time, item.train_no))


@router.post("/trains", status_code=201)
async def create_train(body: TrainCreateIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/trains",
        json={**body.model_dump(mode="json", exclude_none=True), "decided_by": grant.staff.id},
    )


@router.patch("/trains/{train_no}")
async def update_train(train_no: str, body: TrainUpdateIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "PATCH",
        f"/internal/railways/trains/{train_no}",
        json={**body.model_dump(mode="json", exclude_none=True), "decided_by": grant.staff.id},
    )


@router.delete("/trains/{train_no}")
async def retire_train(train_no: str, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "DELETE",
        f"/internal/railways/trains/{train_no}",
        params={"decided_by": grant.staff.id},
    )


@router.post("/trains/{train_no}/status")
async def set_train_status(
    train_no: str, body: TrainStatusUpdateIn, grant: Capacity
) -> dict[str, Any]:
    action = {
        "cancelled": "cancel_run",
        "delayed": "delay_run",
        "running": "restore_run",
    }[body.status]
    return await gateway(
        "POST",
        "/internal/state-changes",
        json={
            "service": "railways",
            "action": action,
            "target": train_no,
            "from_date": body.date_from.isoformat(),
            "to_date": body.date_to.isoformat(),
            "delay_minutes": body.delay_minutes,
            "reason": body.reason,
            "officer_id": grant.staff.id,
        },
    )


@router.post("/runs/generate")
async def generate_runs(body: RunGenerateIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/runs/generate",
        json={**body.model_dump(mode="json", exclude_none=True), "decided_by": grant.staff.id},
    )


@router.patch("/runs/{run_id}")
async def update_run(run_id: str, body: RunUpdateIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "PATCH",
        f"/internal/railways/runs/{run_id}",
        json={**body.model_dump(mode="json", exclude_none=True), "decided_by": grant.staff.id},
    )


@router.post("/runs/{run_id}/carriages")
async def add_carriage(run_id: str, body: AddCarriageIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/capacity",
        json={"run_id": run_id, "seats": body.seats, "decided_by": grant.staff.id},
    )


@router.get("/bookings", response_model=list[RailBookingOut])
async def list_bookings(
    _grant: Capacity,
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[RailBookingOut]:
    params = {
        key: value
        for key, value in {
            "train_no": train_no,
            "status": status,
            "channel": channel,
            "pnr": pnr,
        }.items()
        if value
    }
    rows = await gateway("GET", "/internal/railways/bookings", params=params)
    return [RailBookingOut.model_validate(row) for row in rows]


@router.post("/bookings", status_code=201)
async def create_counter_booking(body: CounterBookingIn, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/bookings",
        json={**body.model_dump(mode="json"), "decided_by": grant.staff.id},
    )


@router.post("/bookings/{pnr}/check-in")
async def checkin_booking(pnr: str, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/railways/bookings/{pnr}/check-in",
        json={"decided_by": grant.staff.id},
    )


@router.post("/bookings/{pnr}/cancel")
async def cancel_booking(pnr: str, grant: Capacity) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/railways/bookings/{pnr}/cancel",
        json={"decided_by": grant.staff.id},
    )
