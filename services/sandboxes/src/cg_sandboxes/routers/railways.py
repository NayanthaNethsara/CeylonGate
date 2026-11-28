from datetime import date, time
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.quota import Allocation, split_added_capacity
from cg_common.web import InternalOnly
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_sandboxes.common import (
    Channel,
    available,
    departure_at,
    ensure_capacity,
    quota_policy,
    reference,
)
from cg_sandboxes.db import Session
from cg_sandboxes.models import RailBooking, Run, Train

router = APIRouter(prefix="/railways", tags=["railways"], dependencies=[InternalOnly])


class RunOut(BaseModel):
    run_id: str
    train_no: str
    name: str
    origin: str
    destination: str
    date: date
    depart_time: time
    arrive_time: time
    travel_class: str
    capacity: int
    carriages: int
    citizen_quota: int
    booked_partner: int
    booked_citizen: int
    available_partner: int
    available_citizen: int
    load_factor: float
    status: str
    cancel_reason: str | None


class BookingIn(BaseModel):
    run_id: str
    travellers: list[str] = Field(min_length=1, max_length=12)
    channel: Channel


class BookingOut(BaseModel):
    pnr: str
    run_id: str
    seats: int
    channel: str
    status: str


class CarriageIn(BaseModel):
    seats: int = Field(gt=0, le=200)


class TrainStatusIn(BaseModel):
    status: Literal["running", "cancelled"]
    date_from: date
    date_to: date
    reason: str | None = None


class TrainStatusOut(BaseModel):
    train_no: str
    status: str
    date_from: date
    date_to: date
    runs: int


class AffectedBookings(BaseModel):
    total: int
    partner: int
    citizen: int
    pnrs: list[str]


def _allocation(run: Run) -> Allocation:
    return Allocation(run.capacity, run.citizen_quota, run.booked_partner, run.booked_citizen)


def _run_out(run: Run, train: Train, release_hours: int) -> RunOut:
    departure = departure_at(run.date, train.depart_time)
    allocation = _allocation(run)
    booked = run.booked_partner + run.booked_citizen
    running = run.status == "running"
    return RunOut(
        run_id=run.run_id,
        train_no=train.train_no,
        name=train.name,
        origin=train.origin,
        destination=train.destination,
        date=run.date,
        depart_time=train.depart_time,
        arrive_time=train.arrive_time,
        travel_class=run.travel_class,
        capacity=run.capacity,
        carriages=run.carriages,
        citizen_quota=run.citizen_quota,
        booked_partner=run.booked_partner,
        booked_citizen=run.booked_citizen,
        available_partner=available(allocation, "partner", departure, release_hours)
        if running
        else 0,
        available_citizen=available(allocation, "citizen", departure, release_hours)
        if running
        else 0,
        load_factor=round(booked / run.capacity, 3) if run.capacity else 1.0,
        status=run.status,
        cancel_reason=run.cancel_reason,
    )


async def _load_run(session: Session, run_id: str, lock: bool = False) -> tuple[Run, Train]:
    query = select(Run).where(Run.run_id == run_id)
    run = await session.scalar(query.with_for_update() if lock else query)
    if run is None:
        raise CGError("NOT_FOUND", f"Train run {run_id} not found")
    train = await session.get(Train, run.train_no)
    assert train is not None
    return run, train


@router.get("/trains", response_model=list[RunOut])
async def search_trains(
    session: Session,
    origin: str | None = None,
    destination: str | None = None,
    date: date | None = None,
    travel_class: Annotated[str | None, Query(alias="class")] = None,
) -> list[RunOut]:
    query = select(Run, Train).join(Train, Train.train_no == Run.train_no)
    if origin:
        query = query.where(Train.origin.ilike(origin))
    if destination:
        query = query.where(Train.destination.ilike(destination))
    if date:
        query = query.where(Run.date == date)
    if travel_class:
        query = query.where(Run.travel_class == travel_class)
    rows = await session.execute(query.order_by(Run.date, Train.depart_time, Run.travel_class))
    release_hours = (await quota_policy(session)).release_hours
    return [_run_out(run, train, release_hours) for run, train in rows.all()]


@router.get("/runs/{run_id}", response_model=RunOut)
async def read_run(run_id: str, session: Session) -> RunOut:
    run, train = await _load_run(session, run_id)
    return _run_out(run, train, (await quota_policy(session)).release_hours)


@router.post("/bookings", response_model=BookingOut, status_code=201)
async def create_booking(body: BookingIn, session: Session) -> BookingOut:
    run, train = await _load_run(session, body.run_id, lock=True)
    if run.status == "cancelled":
        raise CGError("RUN_CANCELLED", f"Train {train.train_no} on {run.date} is cancelled")
    seats = len(body.travellers)
    ensure_capacity(
        _allocation(run),
        body.channel,
        departure_at(run.date, train.depart_time),
        seats,
        (await quota_policy(session)).release_hours,
    )
    if body.channel == "partner":
        run.booked_partner += seats
    else:
        run.booked_citizen += seats
    booking = RailBooking(
        pnr=reference("KE"),
        run_id=run.run_id,
        seats=seats,
        traveller_ids=body.travellers,
        channel=body.channel,
    )
    session.add(booking)
    await session.commit()
    return BookingOut(
        pnr=booking.pnr, run_id=run.run_id, seats=seats, channel=body.channel, status="booked"
    )


@router.delete("/bookings/{pnr}", response_model=BookingOut)
async def cancel_booking(pnr: str, session: Session) -> BookingOut:
    booking = await session.get(RailBooking, pnr)
    if booking is None:
        raise CGError("NOT_FOUND", f"Booking {pnr} not found")
    if booking.status != "cancelled":
        run, _ = await _load_run(session, booking.run_id, lock=True)
        if booking.channel == "partner":
            run.booked_partner -= booking.seats
        else:
            run.booked_citizen -= booking.seats
        booking.status = "cancelled"
        await session.commit()
    return BookingOut(
        pnr=booking.pnr,
        run_id=booking.run_id,
        seats=booking.seats,
        channel=booking.channel,
        status=booking.status,
    )


@router.post("/runs/{run_id}/carriages", response_model=RunOut)
async def add_carriage(run_id: str, body: CarriageIn, session: Session) -> RunOut:
    run, train = await _load_run(session, run_id, lock=True)
    policy = await quota_policy(session)
    reserved, _ = split_added_capacity(body.seats, policy.railways_ratio)
    run.capacity += body.seats
    run.citizen_quota += reserved
    run.carriages += 1
    await session.commit()
    return _run_out(run, train, policy.release_hours)


def _run_window(train_no: str, date_from: date, date_to: date) -> Any:
    return select(Run).where(Run.train_no == train_no, Run.date >= date_from, Run.date <= date_to)


@router.post("/trains/{train_no}/status", response_model=TrainStatusOut)
async def set_train_status(train_no: str, body: TrainStatusIn, session: Session) -> TrainStatusOut:
    if await session.get(Train, train_no) is None:
        raise CGError("NOT_FOUND", f"Train {train_no} not found")
    runs = list(await session.scalars(_run_window(train_no, body.date_from, body.date_to)))
    for run in runs:
        run.status = body.status
        run.cancel_reason = body.reason if body.status == "cancelled" else None
    await session.commit()
    return TrainStatusOut(
        train_no=train_no,
        status=body.status,
        date_from=body.date_from,
        date_to=body.date_to,
        runs=len(runs),
    )


@router.get("/bookings/affected", response_model=AffectedBookings)
async def affected_bookings(
    session: Session, train_no: str, date_from: date, date_to: date
) -> AffectedBookings:
    run_ids = select(Run.run_id).where(
        Run.train_no == train_no, Run.date >= date_from, Run.date <= date_to
    )
    bookings = list(
        await session.scalars(
            select(RailBooking).where(
                RailBooking.run_id.in_(run_ids), RailBooking.status == "booked"
            )
        )
    )
    partner = sum(1 for booking in bookings if booking.channel == "partner")
    return AffectedBookings(
        total=len(bookings),
        partner=partner,
        citizen=len(bookings) - partner,
        pnrs=[booking.pnr for booking in bookings],
    )
