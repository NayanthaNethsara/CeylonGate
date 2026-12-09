"""Railway operations for officers: trains, runs and counter bookings."""

from datetime import date
from typing import Any

from cg_common.web import RailwaysOfficer
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from cg_gateway.db import Session
from cg_gateway.ministries import railways
from cg_gateway.repositories import AuditRepository
from cg_gateway.services.actions import record_action

router = APIRouter(prefix="/railways")


class TrainCreateIn(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str] | None = None
    depart_time: str
    arrive_time: str
    classes: list[str]
    fares_lkr: dict[str, int] | None = None


class TrainUpdateIn(BaseModel):
    name: str | None = None
    origin: str | None = None
    destination: str | None = None
    stops: list[str] | None = None
    depart_time: str | None = None
    arrive_time: str | None = None
    fares_lkr: dict[str, int] | None = None
    active: bool | None = None


class RunGenerateIn(BaseModel):
    train_no: str | None = None
    date_from: str
    date_to: str


class RunUpdateIn(BaseModel):
    status: str | None = None
    delay_minutes: int | None = None
    platform: str | None = None
    cancel_reason: str | None = None
    capacity: int | None = None


class CounterBookingIn(BaseModel):
    run_id: str
    seats: int = Field(ge=1, le=12)
    passenger_ref: str = "COUNTER"


def _changed(action: str, target: str) -> dict[str, Any]:
    return {"service": "railways", "action": action, "target": target}


@router.get("/summary")
async def summary() -> dict[str, Any]:
    return await railways.summary()


@router.get("/runs")
async def runs(
    origin: str | None = None,
    destination: str | None = None,
    date: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    train_no: str | None = None,
    travel_class: str | None = Query(default=None, alias="class"),
) -> list[dict[str, Any]]:
    return await railways.runs(
        origin=origin,
        destination=destination,
        on=date,
        date_from=date_from,
        date_to=date_to,
        train_no=train_no,
        travel_class=travel_class,
    )


@router.get("/trains")
async def catalogue() -> list[dict[str, Any]]:
    return await railways.catalogue()


@router.post("/trains", status_code=201)
async def create_train(
    body: TrainCreateIn, officer: RailwaysOfficer, session: Session
) -> dict[str, Any]:
    created = await railways.create_train(body.model_dump(mode="json", exclude_none=True))
    await record_action(
        session,
        officer,
        "railways.train.created",
        body.train_no,
        details={"name": body.name, "classes": body.classes},
        event="state.changed",
        event_data=_changed("train_created", body.train_no),
    )
    return created


@router.patch("/trains/{train_no}")
async def update_train(
    train_no: str, body: TrainUpdateIn, officer: RailwaysOfficer, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude_none=True)
    updated = await railways.update_train(train_no, changes)
    await record_action(
        session,
        officer,
        "railways.train.updated",
        train_no,
        details=changes,
        event="state.changed",
        event_data=_changed("train_updated", train_no),
    )
    return updated


@router.delete("/trains/{train_no}")
async def retire_train(train_no: str, officer: RailwaysOfficer, session: Session) -> dict[str, Any]:
    retired = await railways.retire_train(train_no)
    await record_action(
        session,
        officer,
        "railways.train.retired",
        train_no,
        event="state.changed",
        event_data=_changed("train_retired", train_no),
    )
    return retired


@router.post("/runs/generate")
async def generate_runs(
    body: RunGenerateIn, officer: RailwaysOfficer, session: Session
) -> dict[str, Any]:
    result = await railways.generate_runs(body.date_from, body.date_to, body.train_no)
    target = body.train_no or "all"
    await record_action(
        session,
        officer,
        "railways.runs.generated",
        target,
        details={"created": result["created"], "from": body.date_from, "to": body.date_to},
        event="state.changed",
        event_data=_changed("runs_generated", target),
    )
    return result


@router.patch("/runs/{run_id}")
async def update_run(
    run_id: str, body: RunUpdateIn, officer: RailwaysOfficer, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude_none=True)
    updated = await railways.update_run(run_id, changes)
    await record_action(
        session,
        officer,
        "railways.run.updated",
        run_id,
        details=changes,
        event="state.changed",
        event_data=_changed("run_updated", run_id),
    )
    return updated


@router.get("/bookings")
async def bookings(
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[dict[str, Any]]:
    return await railways.bookings(train_no=train_no, status=status, channel=channel, pnr=pnr)


@router.post("/bookings", status_code=201)
async def counter_booking(
    body: CounterBookingIn, officer: RailwaysOfficer, session: Session
) -> dict[str, Any]:
    travellers = [f"{body.passenger_ref}-{idx + 1}" for idx in range(body.seats)]
    created = await railways.book(body.run_id, travellers, "counter")
    await record_action(
        session,
        officer,
        "railways.booking.counter_created",
        created["pnr"],
        details={"run_id": body.run_id, "seats": body.seats, "fare_lkr": created["fare_lkr"]},
        event="booking.created",
        event_data={"service": "railways", "pnr": created["pnr"], "channel": "counter"},
    )
    return created


@router.post("/bookings/{pnr}/check-in")
async def check_in(pnr: str, officer: RailwaysOfficer, session: Session) -> dict[str, Any]:
    checked = await railways.check_in(pnr)
    await record_action(
        session,
        officer,
        "railways.booking.checked_in",
        pnr,
        event="booking.created",
        event_data={"service": "railways", "pnr": pnr},
    )
    return checked


@router.post("/bookings/{pnr}/cancel")
async def cancel_booking(pnr: str, officer: RailwaysOfficer, session: Session) -> dict[str, Any]:
    result = await railways.cancel(pnr)
    for row in await AuditRepository(session).list_bookings_by_ref("railways", pnr):
        row.status = "cancelled"
    await record_action(
        session,
        officer,
        "railways.booking.cancelled",
        pnr,
        event="booking.cancelled",
        event_data={"service": "railways", "pnr": pnr},
    )
    return result
