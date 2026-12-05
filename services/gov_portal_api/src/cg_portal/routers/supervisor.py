"""Capacity supervision: busy-run suggestions, the load chart and the carriage decisions."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

from cg_common.errors import CGError
from cg_common.events import publish_event
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.demand import CARRIAGE_SEATS, HORIZON_DAYS, LOAD_THRESHOLD, scan, spare_carriages
from cg_portal.models import Suggestion
from cg_portal.repositories import InboxRepository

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
    rows = await InboxRepository(session).list_suggestions(status=status)
    return [SuggestionOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("/scan", response_model=list[str])
async def run_scan(_grant: Capacity, session: Session) -> list[str]:
    return await scan(session)


async def _open(session: Session, suggestion_id: str) -> Suggestion:
    suggestion = await InboxRepository(session).get_suggestion(suggestion_id)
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
        actor=grant.actor,
        json={"run_id": suggestion.target, "seats": CARRIAGE_SEATS},
    )
    suggestion.status = "approved"
    suggestion.decided_by = grant.staff.id
    suggestion.decided_at = datetime.now(UTC)
    await InboxRepository(session).commit()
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
    await InboxRepository(session).commit()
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
