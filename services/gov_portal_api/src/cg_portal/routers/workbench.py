from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.parks import in_park
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cg_portal.access import Grant, requires, staff_park
from cg_portal.clients import gateway, sovereign

router = APIRouter(prefix="/workbench", tags=["workbench"])
Decide = Annotated[Grant, Depends(requires("decide_case"))]
SKILL_FOR = {"eta": "eta_application", "permits": "group_permit_request"}


def _skill(grant: Grant) -> str:
    return SKILL_FOR[grant.qualifier or "eta"]


async def _case(grant: Grant, case_id: str) -> dict[str, Any]:
    case = await sovereign("GET", f"/internal/cases/{case_id}")
    if case["summary"]["skill"] != _skill(grant):
        raise CGError("FORBIDDEN", "This case belongs to another department")
    if case["summary"]["skill"] == "group_permit_request":
        grant.require_block(str(case["request"]["block"]))
    return case


def _mine(grant: Grant, block: str | None) -> bool:
    """A permit request or refund belongs to the warden whose office runs its park."""
    return grant.scope_rule == "all" or in_park(block, grant.park)


@router.get("/cases")
async def cases(grant: Decide, state: str | None = "awaiting_officer") -> list[dict[str, Any]]:
    params = {"skill": _skill(grant)}
    if state:
        params["state"] = state
    rows = await sovereign("GET", "/internal/cases", params=params)
    if grant.qualifier != "permits":
        return rows
    return [row for row in rows if _mine(grant, row.get("block"))]


@router.get("/cases/{case_id}")
async def case(case_id: str, grant: Decide) -> dict[str, Any]:
    return await _case(grant, case_id)


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject", "counter_offer"]
    note: str | None = Field(default=None, max_length=1000)
    start_time: str | None = None
    travellers: list[str] | None = None


@router.post("/cases/{case_id}/decision")
async def decide(case_id: str, body: DecisionIn, grant: Decide) -> dict[str, Any]:
    await _case(grant, case_id)
    return await sovereign(
        "POST",
        f"/internal/cases/{case_id}/decision",
        actor=grant.actor,
        json=body.model_dump(),
    )


class QuestionIn(BaseModel):
    question: str = Field(min_length=5)


@router.post("/cases/{case_id}/request-info")
async def request_info(case_id: str, body: QuestionIn, grant: Decide) -> dict[str, Any]:
    await _case(grant, case_id)
    return await sovereign(
        "POST",
        f"/internal/cases/{case_id}/request-info",
        actor=grant.actor,
        json={"question": body.question},
    )


@router.get("/stats")
async def stats(_grant: Decide) -> dict[str, Any]:
    return await sovereign("GET", "/internal/stats")


def _require_warden(grant: Grant) -> None:
    if grant.qualifier != "permits":
        raise CGError("FORBIDDEN", "Refunds are decided by wardens")
    staff_park(grant.staff)  # A warden whose office runs no park has no refunds to decide.


async def pending_refunds(grant: Grant) -> list[dict[str, Any]]:
    """Pending closure refunds for the park this warden's office runs."""
    rows = await gateway("GET", "/internal/wildlife/refunds", params={"status": "pending"})
    return [row for row in rows if _mine(grant, row.get("block_id"))]


@router.get("/refunds")
async def refunds(grant: Decide) -> list[dict[str, Any]]:
    _require_warden(grant)
    return await pending_refunds(grant)


class RefundBatchIn(BaseModel):
    refund_ids: list[str] = Field(min_length=1)


class RefundRejectIn(RefundBatchIn):
    note: str = Field(min_length=5, max_length=500)


async def _decide_refunds(
    grant: Grant, refund_ids: list[str], status: str, note: str | None = None
) -> list[dict[str, Any]]:
    _require_warden(grant)
    return [
        await gateway(
            "POST",
            f"/internal/wildlife/refunds/{refund_id}/decision",
            actor=grant.actor,
            json={"status": status, "note": note},
        )
        for refund_id in refund_ids
    ]


@router.post("/refunds/approve")
async def approve_refunds(body: RefundBatchIn, grant: Decide) -> list[dict[str, Any]]:
    return await _decide_refunds(grant, body.refund_ids, "approved")


@router.post("/refunds/reject")
async def reject_refunds(body: RefundRejectIn, grant: Decide) -> list[dict[str, Any]]:
    """Reject refunds with a reason; each permit holder is told the reason."""
    return await _decide_refunds(grant, body.refund_ids, "rejected", body.note)
