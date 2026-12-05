"""Ministry calls the sovereign agent makes while it carries out a case.

The sovereign agent decides cases but never calls a ministry system itself: it reads traveller
records, issues ETAs and files group safari requests here, so the gateway stays the only writer
and every change is audited in one place.
"""

import asyncio
from datetime import date, time
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.db import Session
from cg_gateway.ministries import immigration, wildlife
from cg_gateway.services.actions import record_action

router = APIRouter()
SOVEREIGN = "sovereign-agent"


class EtaIn(BaseModel):
    passport_no: str
    valid_from: date
    valid_until: date
    case_id: str


class GroupRequestIn(BaseModel):
    block_id: str
    date: date
    jeeps: int = Field(gt=0, le=40)
    start_time: time
    task_id: str


class GroupDecisionIn(BaseModel):
    status: Literal["approved", "counter_offered", "accepted", "rejected"]
    decided_start_time: time | None = None
    case_id: str
    decided_by: str


@router.get("/immigration/travellers/{passport_no}")
async def traveller(passport_no: str) -> dict[str, Any]:
    record, history, watch = await asyncio.gather(
        immigration.traveller(passport_no),
        immigration.history(passport_no),
        immigration.watchlist(passport_no),
    )
    return {"record": record, "history": history, "watchlist": watch}


@router.post("/immigration/etas", status_code=201)
async def issue_eta(body: EtaIn, session: Session) -> dict[str, Any]:
    eta = await immigration.issue_eta(
        body.passport_no, body.valid_from, body.valid_until, body.case_id
    )
    await record_action(
        session,
        SOVEREIGN,
        "immigration.eta.issued",
        eta["eta_no"],
        details={"case_id": body.case_id, "valid_until": body.valid_until.isoformat()},
    )
    return eta


@router.post("/wildlife/group-requests", status_code=201)
async def request_group(body: GroupRequestIn, session: Session) -> dict[str, Any]:
    created = await wildlife.request_group(body.block_id, body.date, body.jeeps, body.start_time)
    await record_action(
        session,
        SOVEREIGN,
        "wildlife.group_request.filed",
        created["request_id"],
        details={"task_id": body.task_id, "block": body.block_id, "jeeps": body.jeeps},
    )
    return created


@router.get("/wildlife/group-requests/{request_id}")
async def group_request(request_id: str) -> dict[str, Any]:
    return await wildlife.group_request(request_id)


@router.post("/wildlife/group-requests/{request_id}/decision")
async def decide_group_request(
    request_id: str, body: GroupDecisionIn, session: Session
) -> dict[str, Any]:
    decided = await wildlife.decide_group_request(request_id, body.status, body.decided_start_time)
    await record_action(
        session,
        SOVEREIGN,
        f"wildlife.group_request.{body.status}",
        request_id,
        details={"case_id": body.case_id, "decided_by": body.decided_by},
    )
    return decided
