from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cg_portal.access import Grant, requires
from cg_portal.catalogue import PARK_OFFICES, park_office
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
        grant.require_office(park_office(str(case["request"]["block"])))
    return case


@router.get("/cases")
async def cases(grant: Decide, state: str | None = "awaiting_officer") -> list[dict[str, Any]]:
    params = {"skill": _skill(grant)}
    if state:
        params["state"] = state
    return await sovereign("GET", "/internal/cases", params=params)


@router.get("/cases/{case_id}")
async def case(case_id: str, grant: Decide) -> dict[str, Any]:
    return await _case(grant, case_id)


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject", "counter_offer"]
    note: str | None = None
    start_time: str | None = None
    travellers: list[str] | None = None


@router.post("/cases/{case_id}/decision")
async def decide(case_id: str, body: DecisionIn, grant: Decide) -> dict[str, Any]:
    await _case(grant, case_id)
    return await sovereign(
        "POST",
        f"/internal/cases/{case_id}/decision",
        json={**body.model_dump(), "officer_id": grant.staff.id},
    )


class QuestionIn(BaseModel):
    question: str = Field(min_length=5)


@router.post("/cases/{case_id}/request-info")
async def request_info(case_id: str, body: QuestionIn, grant: Decide) -> dict[str, Any]:
    await _case(grant, case_id)
    return await sovereign(
        "POST",
        f"/internal/cases/{case_id}/request-info",
        json={"question": body.question, "officer_id": grant.staff.id},
    )


@router.get("/stats")
async def stats(_grant: Decide) -> dict[str, Any]:
    return await sovereign("GET", "/internal/stats")


def _require_warden(grant: Grant) -> None:
    if grant.qualifier != "permits":
        raise CGError("FORBIDDEN", "Refunds are decided by wardens")
    grant.require_office(PARK_OFFICES["yala"])


@router.get("/refunds")
async def refunds(grant: Decide) -> list[dict[str, Any]]:
    _require_warden(grant)
    return await gateway("GET", "/internal/wildlife/refunds", params={"status": "pending"})


class RefundBatchIn(BaseModel):
    refund_ids: list[str] = Field(min_length=1)


@router.post("/refunds/approve")
async def approve_refunds(body: RefundBatchIn, grant: Decide) -> list[dict[str, Any]]:
    _require_warden(grant)
    return [
        await gateway(
            "POST",
            f"/internal/wildlife/refunds/{refund_id}",
            json={
                "body": {"status": "approved", "approved_by": grant.staff.id},
                "officer_id": grant.staff.id,
            },
        )
        for refund_id in body.refund_ids
    ]
