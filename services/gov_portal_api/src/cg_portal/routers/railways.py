"""Railway operations for supervisors: the fleet, timetable changes, runs and counter bookings."""

from datetime import date, datetime, time, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from cg_portal import clock
from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.demand import CARRIAGE_SEATS, HORIZON_DAYS

router = APIRouter(prefix="/railways", tags=["railways"])
Railways = Annotated[Grant, Depends(requires("approve_capacity"))]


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
    """Platform and seats only. Cancel, delay or restore a run with the train status change,
    which tells the people holding its bookings."""

    model_config = ConfigDict(extra="forbid")
    platform: str | None = Field(default=None, max_length=16)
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
async def summary(_grant: Railways) -> dict[str, Any]:
    return await gateway("GET", "/internal/railways/summary")


@router.get("/trains", response_model=list[TrainScheduleOut])
async def list_trains(_grant: Railways) -> list[TrainScheduleOut]:
    start = clock.today()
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
async def create_train(body: TrainCreateIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/trains",
        actor=grant.actor,
        json=body.model_dump(mode="json", exclude_none=True),
    )


@router.patch("/trains/{train_no}")
async def update_train(train_no: str, body: TrainUpdateIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "PATCH",
        f"/internal/railways/trains/{train_no}",
        actor=grant.actor,
        json=body.model_dump(mode="json", exclude_none=True),
    )


@router.delete("/trains/{train_no}")
async def retire_train(train_no: str, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "DELETE",
        f"/internal/railways/trains/{train_no}",
        actor=grant.actor,
    )


@router.post("/trains/{train_no}/status")
async def set_train_status(
    train_no: str, body: TrainStatusUpdateIn, grant: Railways
) -> dict[str, Any]:
    action = {
        "cancelled": "cancel_run",
        "delayed": "delay_run",
        "running": "restore_run",
    }[body.status]
    return await gateway(
        "POST",
        "/internal/state-changes",
        actor=grant.actor,
        json={
            "service": "railways",
            "action": action,
            "target": train_no,
            "from_date": body.date_from.isoformat(),
            "to_date": body.date_to.isoformat(),
            "delay_minutes": body.delay_minutes,
            "reason": body.reason,
        },
    )


@router.post("/runs/generate")
async def generate_runs(body: RunGenerateIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/runs/generate",
        actor=grant.actor,
        json=body.model_dump(mode="json", exclude_none=True),
    )


@router.patch("/runs/{run_id}")
async def update_run(run_id: str, body: RunUpdateIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "PATCH",
        f"/internal/railways/runs/{run_id}",
        actor=grant.actor,
        json=body.model_dump(mode="json", exclude_none=True),
    )


@router.post("/runs/{run_id}/carriages")
async def add_carriage(run_id: str, body: AddCarriageIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/capacity",
        actor=grant.actor,
        json={"run_id": run_id, "seats": body.seats},
    )


@router.get("/bookings", response_model=list[RailBookingOut])
async def list_bookings(
    _grant: Railways,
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
async def create_counter_booking(body: CounterBookingIn, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/railways/bookings",
        actor=grant.actor,
        json=body.model_dump(mode="json"),
    )


@router.post("/bookings/{pnr}/check-in")
async def checkin_booking(pnr: str, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/railways/bookings/{pnr}/check-in",
        actor=grant.actor,
    )


@router.post("/bookings/{pnr}/cancel")
async def cancel_booking(pnr: str, grant: Railways) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/railways/bookings/{pnr}/cancel",
        actor=grant.actor,
    )
