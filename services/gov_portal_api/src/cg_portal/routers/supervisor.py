from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

from cg_common.errors import CGError
from cg_common.events import publish_event
from fastapi import APIRouter, Depends
from pydantic import BaseModel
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


class LoadPoint(BaseModel):
    date: date
    run_id: str
    load_factor: float
    available_partner: int
    available_citizen: int


class LoadOut(BaseModel):
    train_no: str
    travel_class: str
    threshold: float
    spare_carriages: int
    points: list[LoadPoint]


@router.get("/load", response_model=LoadOut)
async def load(
    _grant: Capacity, session: Session, train_no: str = "1005", travel_class: str = "second"
) -> LoadOut:
    points: list[LoadPoint] = []
    start = date.today()
    for offset in range(HORIZON_DAYS):
        day = start + timedelta(days=offset)
        runs = await gateway("GET", "/internal/railways/runs", params={"date": day.isoformat()})
        for run in runs:
            if run["train_no"] == train_no and run["travel_class"] == travel_class:
                points.append(LoadPoint.model_validate(run))
    return LoadOut(
        train_no=train_no,
        travel_class=travel_class,
        threshold=LOAD_THRESHOLD,
        spare_carriages=await spare_carriages(session),
        points=points,
    )
