from datetime import date
from typing import Annotated

from cg_common.web import InternalOnly
from fastapi import APIRouter, Query

from cg_sandboxes.db import Session
from cg_sandboxes.schemas.railways import (
    AffectedBookings,
    BookingDetailOut,
    BookingIn,
    BookingOut,
    CarriageIn,
    OperationsSummaryOut,
    RailBookingListItem,
    RebookIn,
    RunGenerateIn,
    RunGenerateOut,
    RunOut,
    RunUpdateIn,
    TrainCatalogOut,
    TrainCreateIn,
    TrainDetailOut,
    TrainStatusIn,
    TrainStatusOut,
    TrainUpdateIn,
)
from cg_sandboxes.services import railways as ops

router = APIRouter(prefix="/railways", tags=["railways"], dependencies=[InternalOnly])


@router.get("/summary", response_model=OperationsSummaryOut)
async def operations_summary(session: Session) -> OperationsSummaryOut:
    return await ops.operations_summary(session)


@router.get("/catalog", response_model=list[TrainCatalogOut])
async def list_trains(session: Session, include_inactive: bool = False) -> list[TrainCatalogOut]:
    return await ops.list_trains(session, include_inactive=include_inactive)


@router.post("/trains", response_model=TrainCatalogOut, status_code=201)
async def create_train(body: TrainCreateIn, session: Session) -> TrainCatalogOut:
    return await ops.create_train(session, body)


@router.get("/trains/{train_no}", response_model=TrainDetailOut)
async def read_train(train_no: str, session: Session) -> TrainDetailOut:
    return await ops.get_train_detail(session, train_no)


@router.patch("/trains/{train_no}", response_model=TrainCatalogOut)
async def update_train(train_no: str, body: TrainUpdateIn, session: Session) -> TrainCatalogOut:
    return await ops.update_train(session, train_no, body)


@router.delete("/trains/{train_no}", response_model=TrainCatalogOut)
async def retire_train(train_no: str, session: Session) -> TrainCatalogOut:
    return await ops.retire_train(session, train_no)


@router.post("/trains/{train_no}/status", response_model=TrainStatusOut)
async def set_train_status(train_no: str, body: TrainStatusIn, session: Session) -> TrainStatusOut:
    return await ops.set_train_status(session, train_no, body)


@router.get("/trains", response_model=list[RunOut])
async def search_trains(
    session: Session,
    origin: str | None = None,
    destination: str | None = None,
    day: Annotated[date | None, Query(alias="date")] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    train_no: str | None = None,
    travel_class: Annotated[str | None, Query(alias="class")] = None,
) -> list[RunOut]:
    return await ops.search_runs(
        session,
        origin=origin,
        destination=destination,
        day=day,
        date_from=date_from,
        date_to=date_to,
        train_no=train_no,
        travel_class=travel_class,
    )


@router.get("/runs/{run_id}", response_model=RunOut)
async def read_run(run_id: str, session: Session) -> RunOut:
    return await ops.get_run(session, run_id)


@router.patch("/runs/{run_id}", response_model=RunOut)
async def update_run(run_id: str, body: RunUpdateIn, session: Session) -> RunOut:
    return await ops.update_run(session, run_id, body)


@router.post("/runs/{run_id}/carriages", response_model=RunOut)
async def add_carriage(run_id: str, body: CarriageIn, session: Session) -> RunOut:
    return await ops.add_carriage(session, run_id, body.seats)


@router.post("/runs/generate", response_model=RunGenerateOut)
async def generate_runs(body: RunGenerateIn, session: Session) -> RunGenerateOut:
    return await ops.generate_runs(session, body)


@router.get("/bookings/affected", response_model=AffectedBookings)
async def affected_bookings(
    session: Session, train_no: str, date_from: date, date_to: date
) -> AffectedBookings:
    return await ops.affected_bookings(session, train_no, date_from, date_to)


@router.get("/bookings", response_model=list[RailBookingListItem])
async def list_bookings(
    session: Session,
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[RailBookingListItem]:
    return await ops.list_bookings(
        session, train_no=train_no, status=status, channel=channel, pnr=pnr
    )


@router.post("/bookings", response_model=BookingOut, status_code=201)
async def create_booking(body: BookingIn, session: Session) -> BookingOut:
    return await ops.create_booking(session, body)


@router.get("/bookings/{pnr}", response_model=BookingDetailOut)
async def read_booking(pnr: str, session: Session) -> BookingDetailOut:
    return await ops.get_booking(session, pnr)


@router.post("/bookings/{pnr}/check-in", response_model=BookingDetailOut)
async def checkin_booking(pnr: str, session: Session) -> BookingDetailOut:
    return await ops.checkin_booking(session, pnr)


@router.post("/bookings/{pnr}/rebook", response_model=BookingDetailOut)
async def rebook_booking(pnr: str, body: RebookIn, session: Session) -> BookingDetailOut:
    return await ops.rebook_booking(session, pnr, body.new_run_id)


@router.delete("/bookings/{pnr}", response_model=BookingOut)
async def cancel_booking(pnr: str, session: Session) -> BookingOut:
    return await ops.cancel_booking(session, pnr)
