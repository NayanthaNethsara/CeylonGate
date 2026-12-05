"""Wildlife operations for staff and citizens: park status, slots and closure refunds."""

from datetime import date
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.web import ActingActor, ActingOfficer
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.db import Session
from cg_gateway.ministries import wildlife
from cg_gateway.repositories import AuditRepository
from cg_gateway.services.actions import record_action

router = APIRouter(prefix="/wildlife")
# Park conditions and slots: read by the portal and by the sovereign agent's case briefs.
reads = APIRouter(prefix="/wildlife")


class RefundRequestIn(BaseModel):
    permit_no: str
    reason: str = Field(min_length=3)


class RefundDecisionIn(BaseModel):
    status: Literal["approved", "rejected"]


@reads.get("/parks/{park}/status")
async def park_status(park: str, date: date | None = None) -> list[dict[str, Any]]:
    return await wildlife.park_status(park, date)


@reads.get("/slots")
async def slots(
    park: str | None = None, date: date | None = None, block: str | None = None
) -> list[dict[str, Any]]:
    return await wildlife.slots(park=park, on=date, block=block)


@router.get("/refunds")
async def refunds(status: str | None = None) -> list[dict[str, Any]]:
    return await wildlife.refunds(status)


@router.post("/refunds", status_code=201)
async def request_refund(
    body: RefundRequestIn, actor: ActingActor, session: Session
) -> dict[str, Any]:
    if actor.kind == "citizen":
        owned = await AuditRepository(session).list_bookings_by_ref("wildlife", body.permit_no)
        if not any(row.user_ref == actor.user_ref for row in owned):
            raise CGError("NOT_FOUND", "Permit not found")
    refund = await wildlife.request_refund(body.permit_no, body.reason)
    await record_action(
        session,
        actor,
        "wildlife.refund.requested",
        refund["refund_id"],
        details={"permit_no": body.permit_no, "reason": body.reason},
    )
    return refund


@router.post("/refunds/{refund_id}/decision")
async def decide_refund(
    refund_id: str, body: RefundDecisionIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    refund = await wildlife.decide_refund(refund_id, body.status, decided_by=officer.id)
    await record_action(
        session,
        officer,
        f"wildlife.refund.{body.status}",
        refund_id,
        details={"permit_no": refund["permit_no"]},
    )
    return refund
