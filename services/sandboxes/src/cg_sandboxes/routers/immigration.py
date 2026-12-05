from datetime import date

from cg_common.errors import CGError
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel

from cg_sandboxes.common import reference
from cg_sandboxes.db import Session
from cg_sandboxes.models import Eta
from cg_sandboxes.repositories import ImmigrationRepository

router = APIRouter(prefix="/immigration", tags=["immigration"], dependencies=[InternalOnly])


class TravellerOut(BaseModel):
    passport_no: str
    nationality: str
    full_name: str
    dob: date
    passport_expiry: date


class VisitOut(BaseModel):
    name_on_record: str
    entry_date: date
    exit_date: date
    compliant: bool


class WatchlistOut(BaseModel):
    listed: bool
    reason: str | None = None


class EtaIn(BaseModel):
    passport_no: str
    valid_from: date
    valid_until: date
    case_id: str
    status: str = "approved"


class EtaOut(BaseModel):
    eta_no: str
    passport_no: str
    status: str
    valid_from: date
    valid_until: date
    case_id: str


@router.get("/travellers/{passport_no}", response_model=TravellerOut)
async def read_traveller(passport_no: str, session: Session) -> TravellerOut:
    traveller = await ImmigrationRepository(session).get_traveller(passport_no)
    if traveller is None:
        raise CGError("NOT_FOUND", "No traveller record for this passport")
    return TravellerOut.model_validate(traveller, from_attributes=True)


@router.get("/history/{passport_no}", response_model=list[VisitOut])
async def read_history(passport_no: str, session: Session) -> list[VisitOut]:
    rows = await ImmigrationRepository(session).list_visit_history(passport_no)
    return [VisitOut.model_validate(row, from_attributes=True) for row in rows]


@router.get("/watchlist/{passport_no}", response_model=WatchlistOut)
async def read_watchlist(passport_no: str, session: Session) -> WatchlistOut:
    entry = await ImmigrationRepository(session).get_watchlist_entry(passport_no)
    return WatchlistOut(listed=entry is not None, reason=entry.reason if entry else None)


@router.post("/etas", response_model=EtaOut, status_code=201)
async def issue_eta(body: EtaIn, session: Session) -> EtaOut:
    repo = ImmigrationRepository(session)
    eta = Eta(eta_no=reference("ETA"), **body.model_dump())
    repo.add_eta(eta)
    await repo.commit()
    return EtaOut.model_validate(eta, from_attributes=True)
