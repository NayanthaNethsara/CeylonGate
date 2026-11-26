from datetime import date, time
from typing import Annotated

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.quota import Allocation, split_added_capacity
from cg_common.web import InternalOnly
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_sandboxes.common import Channel, available, departure_at, ensure_capacity, reference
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


def _allocation(run: Run) -> Allocation:
    return Allocation(run.capacity, run.citizen_quota, run.booked_partner, run.booked_citizen)


def _run_out(run: Run, train: Train) -> RunOut:
    departure = departure_at(run.date, train.depart_time)
    allocation = _allocation(run)
    booked = run.booked_partner + run.booked_citizen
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
        available_partner=available(allocation, "partner", departure),
        available_citizen=available(allocation, "citizen", departure),
        load_factor=round(booked / run.capacity, 3) if run.capacity else 1.0,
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
    return [_run_out(run, train) for run, train in rows.all()]


@router.get("/runs/{run_id}", response_model=RunOut)
async def read_run(run_id: str, session: Session) -> RunOut:
    return _run_out(*await _load_run(session, run_id))


@router.post("/bookings", response_model=BookingOut, status_code=201)
async def create_booking(body: BookingIn, session: Session) -> BookingOut:
    run, train = await _load_run(session, body.run_id, lock=True)
    seats = len(body.travellers)
    ensure_capacity(
        _allocation(run), body.channel, departure_at(run.date, train.depart_time), seats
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
    reserved, _ = split_added_capacity(body.seats, get_settings().citizen_quota_ratio)
    run.capacity += body.seats
    run.citizen_quota += reserved
    run.carriages += 1
    await session.commit()
    return _run_out(run, train)
