from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from cg_common.errors import CGError
from cg_common.quota import Allocation, citizen_quota, split_added_capacity
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.common import (
    departure_at,
    ensure_capacity,
    now_colombo,
    quota_policy,
    reference,
)
from cg_sandboxes.models import RailBooking, Run, Train
from cg_sandboxes.seed import CLASS_CAPACITY, DEFAULT_FARES_LKR, SEED_DAYS

TravelClass = Literal["first", "second", "observation"]
Channel = Literal["partner", "citizen", "counter"]
COACH_BY_CLASS = {"first": "A1", "second": "B1", "observation": "O1"}


class RunOut(BaseModel):
    run_id: str
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str]
    date: date
    depart_time: time
    arrive_time: time
    travel_class: str
    fare_lkr: int
    capacity: int
    carriages: int
    citizen_quota: int
    booked_partner: int
    booked_citizen: int
    available_partner: int
    available_citizen: int
    load_factor: float
    status: str
    delay_minutes: int
    platform: str | None
    cancel_reason: str | None


class BookingIn(BaseModel):
    run_id: str
    travellers: list[str] = Field(min_length=1, max_length=12)
    channel: Channel = "partner"


class RebookIn(BaseModel):
    new_run_id: str


class BookingOut(BaseModel):
    pnr: str
    run_id: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str


class BookingDetailOut(BaseModel):
    pnr: str
    run_id: str
    train_no: str
    train_name: str
    origin: str
    destination: str
    date: date
    depart_time: time
    arrive_time: time
    travel_class: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str
    run_status: str
    delay_minutes: int
    platform: str | None
    cancel_reason: str | None
    checked_in_at: datetime | None
    created_at: datetime


class CarriageIn(BaseModel):
    seats: int = Field(gt=0, le=200)


class TrainStatusIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"]
    date_from: date
    date_to: date
    delay_minutes: int = Field(default=0, ge=0, le=720)
    reason: str | None = None


class TrainStatusOut(BaseModel):
    train_no: str
    status: str
    date_from: date
    date_to: date
    delay_minutes: int
    runs: int


class AffectedBookings(BaseModel):
    total: int
    partner: int
    citizen: int
    pnrs: list[str]


class TrainCatalogOut(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str]
    depart_time: time
    arrive_time: time
    classes: list[str]
    fares_lkr: dict[str, int]
    active: bool


class TrainDetailOut(BaseModel):
    train: TrainCatalogOut
    upcoming_runs: list[RunOut]


class TrainCreateIn(BaseModel):
    train_no: str = Field(pattern=r"^\d{4}$")
    name: str = Field(min_length=2, max_length=80)
    origin: str = Field(min_length=2, max_length=60)
    destination: str = Field(min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time
    arrive_time: time
    classes: list[TravelClass] = Field(min_length=1)
    fares_lkr: dict[TravelClass, int] | None = None


class TrainUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    origin: str | None = Field(default=None, min_length=2, max_length=60)
    destination: str | None = Field(default=None, min_length=2, max_length=60)
    stops: list[str] | None = None
    depart_time: time | None = None
    arrive_time: time | None = None
    fares_lkr: dict[TravelClass, int] | None = None
    active: bool | None = None


class RunGenerateIn(BaseModel):
    train_no: str | None = None
    date_from: date
    date_to: date


class RunGenerateOut(BaseModel):
    created: int
    date_from: date
    date_to: date


class RunUpdateIn(BaseModel):
    status: Literal["running", "delayed", "cancelled"] | None = None
    delay_minutes: int | None = Field(default=None, ge=0, le=720)
    platform: str | None = Field(default=None, max_length=16)
    cancel_reason: str | None = None
    capacity: int | None = Field(default=None, gt=0, le=1000)


class RailBookingListItem(BaseModel):
    pnr: str
    run_id: str
    train_no: str
    train_name: str
    origin: str
    destination: str
    date: date
    travel_class: str
    seats: int
    coach: str
    seat_numbers: list[str]
    fare_lkr: int
    channel: str
    status: str
    checked_in_at: datetime | None
    created_at: datetime


class OperationsSummaryOut(BaseModel):
    active_trains: int
    total_trains: int
    runs_today: int
    delayed_runs: int
    cancelled_runs: int
    bookings_total: int
    bookings_checked_in: int
    bookings_by_channel: dict[str, int]
    fare_revenue_lkr: int


def _allocation(run: Run) -> Allocation:
    return Allocation(run.capacity, run.citizen_quota, run.booked_partner, run.booked_citizen)


def _fare_for(train: Train, travel_class: str) -> int:
    fares = train.fares_lkr or DEFAULT_FARES_LKR
    return int(fares.get(travel_class, DEFAULT_FARES_LKR.get(travel_class, 1500)))


def _run_out(run: Run, train: Train, release_hours: int, fare_ratio: float = 1.0) -> RunOut:
    departure = departure_at(run.date, train.depart_time)
    allocation = _allocation(run)
    now = now_colombo()
    booked = run.booked_partner + run.booked_citizen
    bookable = run.status != "cancelled"
    base_fare = _fare_for(train, run.travel_class)
    fare_lkr = round(base_fare * fare_ratio / 50) * 50 if fare_ratio < 1.0 else base_fare
    return RunOut(
        run_id=run.run_id,
        train_no=train.train_no,
        name=train.name,
        origin=train.origin,
        destination=train.destination,
        stops=list(train.stops or [train.origin, train.destination]),
        date=run.date,
        depart_time=train.depart_time,
        arrive_time=train.arrive_time,
        travel_class=run.travel_class,
        fare_lkr=fare_lkr,
        capacity=run.capacity,
        carriages=run.carriages,
        citizen_quota=run.citizen_quota,
        booked_partner=run.booked_partner,
        booked_citizen=run.booked_citizen,
        available_partner=(
            allocation.available_for("partner", departure, now, release_hours) if bookable else 0
        ),
        available_citizen=(
            allocation.available_for("citizen", departure, now, release_hours) if bookable else 0
        ),
        load_factor=round(booked / run.capacity, 3) if run.capacity else 1.0,
        status=run.status,
        delay_minutes=run.delay_minutes,
        platform=run.platform,
        cancel_reason=run.cancel_reason,
    )


def _train_catalog_out(train: Train) -> TrainCatalogOut:
    fares = {str(k): int(v) for k, v in (train.fares_lkr or DEFAULT_FARES_LKR).items()}
    return TrainCatalogOut(
        train_no=train.train_no,
        name=train.name,
        origin=train.origin,
        destination=train.destination,
        stops=list(train.stops or [train.origin, train.destination]),
        depart_time=train.depart_time,
        arrive_time=train.arrive_time,
        classes=list(train.classes),
        fares_lkr=fares,
        active=train.active,
    )


async def _load_run(session: AsyncSession, run_id: str, lock: bool = False) -> tuple[Run, Train]:
    query = select(Run).where(Run.run_id == run_id)
    run = await session.scalar(query.with_for_update() if lock else query)
    if run is None:
        raise CGError("NOT_FOUND", f"Train run {run_id} not found")
    train = await session.get(Train, run.train_no)
    assert train is not None
    return run, train


def _assign_seats(travel_class: str, prior_booked: int, seats: int) -> tuple[str, list[str]]:
    coach = COACH_BY_CLASS.get(travel_class, "S1")
    seat_numbers = [
        f"{coach}-{number}" for number in range(prior_booked + 1, prior_booked + seats + 1)
    ]
    return coach, seat_numbers


async def _create_missing_runs(
    session: AsyncSession,
    train: Train,
    date_from: date,
    date_to: date,
    ratio: float,
) -> int:
    existing_ids = set(
        await session.scalars(
            select(Run.run_id).where(
                Run.train_no == train.train_no, Run.date >= date_from, Run.date <= date_to
            )
        )
    )
    created = 0
    days = (date_to - date_from).days + 1
    for offset in range(max(0, days)):
        day = date_from + timedelta(days=offset)
        for travel_class in train.classes:
            run_id = f"{train.train_no}-{day.isoformat()}-{travel_class}"
            if run_id in existing_ids:
                continue
            capacity = CLASS_CAPACITY[travel_class]
            session.add(
                Run(
                    run_id=run_id,
                    train_no=train.train_no,
                    date=day,
                    travel_class=travel_class,
                    capacity=capacity,
                    citizen_quota=citizen_quota(capacity, ratio),
                    booked_partner=0,
                    booked_citizen=0,
                    carriages=1,
                )
            )
            created += 1
    return created


async def list_trains(
    session: AsyncSession, include_inactive: bool = False
) -> list[TrainCatalogOut]:
    query = select(Train).order_by(Train.origin, Train.depart_time, Train.train_no)
    if not include_inactive:
        query = query.where(Train.active.is_(True))
    return [_train_catalog_out(train) for train in await session.scalars(query)]


async def get_train_detail(session: AsyncSession, train_no: str) -> TrainDetailOut:
    train = await session.get(Train, train_no)
    if train is None:
        raise CGError("NOT_FOUND", f"Train {train_no} not found")
    start = now_colombo().date()
    end = start + timedelta(days=6)
    runs = await search_runs(session, train_no=train_no, date_from=start, date_to=end)
    return TrainDetailOut(train=_train_catalog_out(train), upcoming_runs=runs)


async def create_train(session: AsyncSession, body: TrainCreateIn) -> TrainCatalogOut:
    if await session.get(Train, body.train_no) is not None:
        raise CGError("CONFLICT", f"Train {body.train_no} already exists")
    unique_classes = list(dict.fromkeys(body.classes))
    origin = body.origin.strip()
    destination = body.destination.strip()
    stops = [stop.strip() for stop in (body.stops or [origin, destination]) if stop.strip()]
    fares = {
        travel_class: (
            int(body.fares_lkr[travel_class])
            if body.fares_lkr and travel_class in body.fares_lkr
            else DEFAULT_FARES_LKR[travel_class]
        )
        for travel_class in unique_classes
    }
    train = Train(
        train_no=body.train_no,
        name=body.name.strip(),
        origin=origin,
        destination=destination,
        stops=stops,
        depart_time=body.depart_time,
        arrive_time=body.arrive_time,
        classes=unique_classes,
        fares_lkr=fares,
        active=True,
    )
    session.add(train)
    ratio = (await quota_policy(session)).railways_ratio
    start = now_colombo().date()
    await _create_missing_runs(session, train, start, start + timedelta(days=SEED_DAYS - 1), ratio)
    await session.commit()
    return _train_catalog_out(train)


async def update_train(
    session: AsyncSession, train_no: str, body: TrainUpdateIn
) -> TrainCatalogOut:
    train = await session.get(Train, train_no)
    if train is None:
        raise CGError("NOT_FOUND", f"Train {train_no} not found")
    updates = body.model_dump(exclude_none=True)
    if "fares_lkr" in updates:
        merged = dict(train.fares_lkr or DEFAULT_FARES_LKR)
        for travel_class, amount in updates.pop("fares_lkr").items():
            merged[str(travel_class)] = int(amount)
        train.fares_lkr = merged
    if "stops" in updates:
        train.stops = [stop.strip() for stop in updates.pop("stops") if stop.strip()]
    for field, value in updates.items():
        setattr(train, field, value.strip() if isinstance(value, str) else value)
    await session.commit()
    return _train_catalog_out(train)


async def retire_train(session: AsyncSession, train_no: str) -> TrainCatalogOut:
    train = await session.get(Train, train_no)
    if train is None:
        raise CGError("NOT_FOUND", f"Train {train_no} not found")
    today = now_colombo().date()
    run_ids = select(Run.run_id).where(Run.train_no == train_no, Run.date >= today)
    booked_count = await session.scalar(
        select(RailBooking.pnr)
        .where(RailBooking.run_id.in_(run_ids), RailBooking.status.in_(("booked", "checked_in")))
        .limit(1)
    )
    if booked_count is not None:
        raise CGError(
            "CONFLICT",
            f"Train {train_no} has active future bookings; cancel or move bookings first",
        )
    train.active = False
    for run in await session.scalars(
        select(Run).where(Run.train_no == train_no, Run.date >= today)
    ):
        run.status = "cancelled"
        run.cancel_reason = "Train retired from schedule"
    await session.commit()
    return _train_catalog_out(train)


def _matches_segment(
    train: Train, origin: str | None, destination: str | None
) -> tuple[bool, float]:
    stops = [stop.lower() for stop in (train.stops or [train.origin, train.destination])]
    if origin and destination:
        src, dst = origin.strip().lower(), destination.strip().lower()
        if src not in stops or dst not in stops:
            return False, 1.0
        src_idx, dst_idx = stops.index(src), stops.index(dst)
        if src_idx >= dst_idx:
            return False, 1.0
        return True, (dst_idx - src_idx) / max(1, len(stops) - 1)
    if origin:
        return origin.strip().lower() in stops[:-1], 1.0
    if destination:
        return destination.strip().lower() in stops[1:], 1.0
    return True, 1.0


async def search_runs(
    session: AsyncSession,
    *,
    origin: str | None = None,
    destination: str | None = None,
    day: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    train_no: str | None = None,
    travel_class: str | None = None,
) -> list[RunOut]:
    query = select(Run, Train).join(Train, Train.train_no == Run.train_no)
    if train_no:
        query = query.where(Run.train_no == train_no)
    if day:
        query = query.where(Run.date == day)
    if date_from:
        query = query.where(Run.date >= date_from)
    if date_to:
        query = query.where(Run.date <= date_to)
    if travel_class:
        query = query.where(Run.travel_class == travel_class)
    rows = await session.execute(query.order_by(Run.date, Train.depart_time, Run.travel_class))
    release_hours = (await quota_policy(session)).release_hours
    results: list[RunOut] = []
    for run, train in rows.all():
        matched, fare_ratio = _matches_segment(train, origin, destination)
        if matched:
            results.append(_run_out(run, train, release_hours, fare_ratio=fare_ratio))
    return results


async def get_run(session: AsyncSession, run_id: str) -> RunOut:
    run, train = await _load_run(session, run_id)
    return _run_out(run, train, (await quota_policy(session)).release_hours)


async def generate_runs(session: AsyncSession, body: RunGenerateIn) -> RunGenerateOut:
    if body.date_to < body.date_from:
        raise CGError("VALIDATION_ERROR", "date_to must be on or after date_from")
    if (body.date_to - body.date_from).days > 90:
        raise CGError("VALIDATION_ERROR", "Cannot generate more than 90 days at once")
    if body.train_no:
        train = await session.get(Train, body.train_no)
        if train is None:
            raise CGError("NOT_FOUND", f"Train {body.train_no} not found")
        trains = [train]
    else:
        trains = list(await session.scalars(select(Train).where(Train.active.is_(True))))
    ratio = (await quota_policy(session)).railways_ratio
    created = 0
    for train in trains:
        created += await _create_missing_runs(session, train, body.date_from, body.date_to, ratio)
    await session.commit()
    return RunGenerateOut(created=created, date_from=body.date_from, date_to=body.date_to)


async def update_run(session: AsyncSession, run_id: str, body: RunUpdateIn) -> RunOut:
    run, train = await _load_run(session, run_id, lock=True)
    policy = await quota_policy(session)
    if body.capacity is not None:
        booked = run.booked_partner + run.booked_citizen
        if body.capacity < booked:
            raise CGError("CONFLICT", f"Cannot set capacity below {booked} booked seats")
        run.capacity = body.capacity
        run.citizen_quota = citizen_quota(body.capacity, policy.railways_ratio)
    if body.platform is not None:
        run.platform = body.platform.strip() or None
    if body.status is not None:
        run.status = body.status
        if body.status == "running":
            run.delay_minutes = 0
            run.cancel_reason = None
        elif body.status == "cancelled":
            run.cancel_reason = body.cancel_reason or run.cancel_reason
    if body.delay_minutes is not None:
        run.delay_minutes = body.delay_minutes
    if body.cancel_reason is not None and run.status == "cancelled":
        run.cancel_reason = body.cancel_reason
    await session.commit()
    return _run_out(run, train, policy.release_hours)


async def add_carriage(session: AsyncSession, run_id: str, seats: int) -> RunOut:
    run, train = await _load_run(session, run_id, lock=True)
    policy = await quota_policy(session)
    reserved, _ = split_added_capacity(seats, policy.railways_ratio)
    run.capacity += seats
    run.citizen_quota += reserved
    run.carriages += 1
    await session.commit()
    return _run_out(run, train, policy.release_hours)


async def set_train_status(
    session: AsyncSession, train_no: str, body: TrainStatusIn
) -> TrainStatusOut:
    if await session.get(Train, train_no) is None:
        raise CGError("NOT_FOUND", f"Train {train_no} not found")
    runs = list(
        await session.scalars(
            select(Run).where(
                Run.train_no == train_no, Run.date >= body.date_from, Run.date <= body.date_to
            )
        )
    )
    for run in runs:
        run.status = body.status
        if body.status == "cancelled":
            run.cancel_reason = body.reason
            run.delay_minutes = 0
        elif body.status == "delayed":
            run.delay_minutes = body.delay_minutes
            run.cancel_reason = body.reason
        else:
            run.delay_minutes = 0
            run.cancel_reason = None
    await session.commit()
    return TrainStatusOut(
        train_no=train_no,
        status=body.status,
        date_from=body.date_from,
        date_to=body.date_to,
        delay_minutes=body.delay_minutes if body.status == "delayed" else 0,
        runs=len(runs),
    )


async def affected_bookings(
    session: AsyncSession, train_no: str, date_from: date, date_to: date
) -> AffectedBookings:
    run_ids = select(Run.run_id).where(
        Run.train_no == train_no, Run.date >= date_from, Run.date <= date_to
    )
    bookings = list(
        await session.scalars(
            select(RailBooking).where(
                RailBooking.run_id.in_(run_ids), RailBooking.status.in_(("booked", "checked_in"))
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


async def create_booking(session: AsyncSession, body: BookingIn) -> BookingOut:
    run, train = await _load_run(session, body.run_id, lock=True)
    if run.status == "cancelled":
        raise CGError("RUN_CANCELLED", f"Train {train.train_no} on {run.date} is cancelled")
    seats = len(body.travellers)
    allocation_channel = "partner" if body.channel == "partner" else "citizen"
    departure = departure_at(run.date, train.depart_time)
    release_hours = (await quota_policy(session)).release_hours
    allocation = _allocation(run)
    now = now_colombo()
    if seats > allocation.available_for(allocation_channel, departure, now, release_hours):
        if allocation_channel == "partner" and seats <= allocation.total_available:
            raise CGError(
                "NO_PARTNER_AVAILABILITY", "Remaining places are kept for citizens on this date"
            )
        raise CGError("NO_AVAILABILITY", "Not enough places left")

    prior_booked = run.booked_partner + run.booked_citizen
    coach, seat_numbers = _assign_seats(run.travel_class, prior_booked, seats)
    fare_lkr = _fare_for(train, run.travel_class) * seats

    if body.channel == "partner":
        run.booked_partner += seats
    else:
        run.booked_citizen += seats
    booking = RailBooking(
        pnr=reference("KE"),
        run_id=run.run_id,
        seats=seats,
        coach=coach,
        seat_numbers=seat_numbers,
        fare_lkr=fare_lkr,
        traveller_ids=body.travellers,
        channel=body.channel,
    )
    session.add(booking)
    await session.commit()
    return BookingOut(
        pnr=booking.pnr,
        run_id=run.run_id,
        seats=seats,
        coach=coach,
        seat_numbers=seat_numbers,
        fare_lkr=fare_lkr,
        channel=body.channel,
        status="booked",
    )


async def list_bookings(
    session: AsyncSession,
    *,
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[RailBookingListItem]:
    query = (
        select(RailBooking, Run, Train)
        .join(Run, Run.run_id == RailBooking.run_id)
        .join(Train, Train.train_no == Run.train_no)
    )
    if train_no:
        query = query.where(Train.train_no == train_no)
    if status:
        query = query.where(RailBooking.status == status)
    if channel:
        query = query.where(RailBooking.channel == channel)
    if pnr:
        query = query.where(RailBooking.pnr.ilike(f"%{pnr.strip()}%"))
    rows = await session.execute(query.order_by(RailBooking.created_at.desc()).limit(100))
    return [
        RailBookingListItem(
            pnr=booking.pnr,
            run_id=booking.run_id,
            train_no=train.train_no,
            train_name=train.name,
            origin=train.origin,
            destination=train.destination,
            date=run.date,
            travel_class=run.travel_class,
            seats=booking.seats,
            coach=booking.coach,
            seat_numbers=list(booking.seat_numbers or []),
            fare_lkr=booking.fare_lkr,
            channel=booking.channel,
            status=booking.status,
            checked_in_at=booking.checked_in_at,
            created_at=booking.created_at,
        )
        for booking, run, train in rows.all()
    ]


async def get_booking(session: AsyncSession, pnr: str) -> BookingDetailOut:
    row = (
        await session.execute(
            select(RailBooking, Run, Train)
            .join(Run, Run.run_id == RailBooking.run_id)
            .join(Train, Train.train_no == Run.train_no)
            .where(RailBooking.pnr == pnr)
        )
    ).first()
    if row is None:
        raise CGError("NOT_FOUND", f"Booking {pnr} not found")
    booking, run, train = row
    return BookingDetailOut(
        pnr=booking.pnr,
        run_id=booking.run_id,
        train_no=train.train_no,
        train_name=train.name,
        origin=train.origin,
        destination=train.destination,
        date=run.date,
        depart_time=train.depart_time,
        arrive_time=train.arrive_time,
        travel_class=run.travel_class,
        seats=booking.seats,
        coach=booking.coach,
        seat_numbers=list(booking.seat_numbers or []),
        fare_lkr=booking.fare_lkr,
        channel=booking.channel,
        status=booking.status,
        run_status=run.status,
        delay_minutes=run.delay_minutes,
        platform=run.platform,
        cancel_reason=run.cancel_reason,
        checked_in_at=booking.checked_in_at,
        created_at=booking.created_at,
    )


async def checkin_booking(session: AsyncSession, pnr: str) -> BookingDetailOut:
    booking = await session.get(RailBooking, pnr)
    if booking is None:
        raise CGError("NOT_FOUND", f"Booking {pnr} not found")
    if booking.status == "cancelled":
        raise CGError("CONFLICT", f"Booking {pnr} is cancelled")
    if booking.status == "checked_in":
        raise CGError("CONFLICT", f"Booking {pnr} is already checked in")
    booking.status = "checked_in"
    booking.checked_in_at = datetime.now(UTC)
    await session.commit()
    return await get_booking(session, pnr)


async def rebook_booking(session: AsyncSession, pnr: str, new_run_id: str) -> BookingDetailOut:
    booking = await session.get(RailBooking, pnr)
    if booking is None:
        raise CGError("NOT_FOUND", f"Booking {pnr} not found")
    if booking.status != "booked":
        raise CGError("CONFLICT", f"Booking {pnr} is {booking.status} and cannot be rebooked")
    if new_run_id == booking.run_id:
        raise CGError("VALIDATION_ERROR", "new_run_id must differ from current run_id")
    old_run, _ = await _load_run(session, booking.run_id, lock=True)
    new_run, new_train = await _load_run(session, new_run_id, lock=True)
    if new_run.status == "cancelled":
        raise CGError("RUN_CANCELLED", new_run.cancel_reason or f"Run {new_run_id} is cancelled")
    quota_channel = "partner" if booking.channel == "partner" else "citizen"
    ensure_capacity(
        _allocation(new_run),
        quota_channel,
        departure_at(new_run.date, new_train.depart_time),
        booking.seats,
        (await quota_policy(session)).release_hours,
    )
    if booking.channel == "partner":
        old_run.booked_partner = max(0, old_run.booked_partner - booking.seats)
        start_seat = new_run.booked_partner + new_run.booked_citizen + 1
        new_run.booked_partner += booking.seats
    else:
        old_run.booked_citizen = max(0, old_run.booked_citizen - booking.seats)
        start_seat = new_run.booked_partner + new_run.booked_citizen + 1
        new_run.booked_citizen += booking.seats
    coach = COACH_BY_CLASS.get(new_run.travel_class, "B1")
    booking.run_id = new_run.run_id
    booking.coach = coach
    booking.seat_numbers = [f"{coach}-{start_seat + offset}" for offset in range(booking.seats)]
    booking.fare_lkr = _fare_for(new_train, new_run.travel_class) * booking.seats
    await session.commit()
    return await get_booking(session, pnr)


async def cancel_booking(session: AsyncSession, pnr: str) -> BookingOut:
    booking = await session.get(RailBooking, pnr)
    if booking is None:
        raise CGError("NOT_FOUND", f"Booking {pnr} not found")
    if booking.status == "checked_in":
        raise CGError("CONFLICT", f"Checked-in booking {pnr} cannot be cancelled")
    if booking.status != "cancelled":
        run, _ = await _load_run(session, booking.run_id, lock=True)
        if booking.channel == "partner":
            run.booked_partner = max(0, run.booked_partner - booking.seats)
        else:
            run.booked_citizen = max(0, run.booked_citizen - booking.seats)
        booking.status = "cancelled"
        await session.commit()
    return BookingOut(
        pnr=booking.pnr,
        run_id=booking.run_id,
        seats=booking.seats,
        coach=booking.coach,
        seat_numbers=list(booking.seat_numbers or []),
        fare_lkr=booking.fare_lkr,
        channel=booking.channel,
        status=booking.status,
    )


async def operations_summary(
    session: AsyncSession, today: date | None = None
) -> OperationsSummaryOut:
    target_day = today or now_colombo().date()
    trains = list(await session.scalars(select(Train)))
    today_runs = list(await session.scalars(select(Run).where(Run.date == target_day)))
    bookings = list(await session.scalars(select(RailBooking)))
    by_channel: dict[str, int] = {"partner": 0, "citizen": 0, "counter": 0}
    checked_in = 0
    revenue = 0
    for booking in bookings:
        by_channel[booking.channel] = by_channel.get(booking.channel, 0) + 1
        if booking.status == "checked_in":
            checked_in += 1
        if booking.status != "cancelled":
            revenue += booking.fare_lkr
    return OperationsSummaryOut(
        active_trains=sum(1 for train in trains if train.active),
        total_trains=len(trains),
        runs_today=len(today_runs),
        delayed_runs=sum(1 for run in today_runs if run.status == "delayed"),
        cancelled_runs=sum(1 for run in today_runs if run.status == "cancelled"),
        bookings_total=len(bookings),
        bookings_checked_in=checked_in,
        bookings_by_channel=by_channel,
        fare_revenue_lkr=revenue,
    )
