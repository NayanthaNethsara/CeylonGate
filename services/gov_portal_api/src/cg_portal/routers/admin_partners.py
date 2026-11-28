from pathlib import Path
from typing import Annotated, Any, Literal

from cg_common.structured import generate_structured
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway

router = APIRouter(prefix="/admin", tags=["admin partners"])
PROMPT = (Path(__file__).parent.parent / "prompts" / "partner_summary.md").read_text()
ManagePartners = Annotated[Grant, Depends(requires("manage_partners"))]


class ApplicationSummary(BaseModel):
    summary: str
    suggested_scopes: list[str]
    suggested_rate_limit: int
    risk_notes: list[str]


async def _fallback(application: dict[str, Any]) -> ApplicationSummary:
    policies = await gateway("GET", "/internal/policies")
    return ApplicationSummary(
        summary=(
            f"{application['partner_name']} asks for "
            f"{len(application['requested_scopes'])} services. "
            f"Stated purpose: {application['purpose']}"
        ),
        suggested_scopes=application["requested_scopes"],
        suggested_rate_limit=int(policies["partner.default_rate_limit"]),
        risk_notes=["Prepared without the model; read the purpose before approving."],
    )


async def _with_summary(application: dict[str, Any]) -> dict[str, Any]:
    if application["ai_summary"] or application["status"] != "pending":
        return application
    prompt = (
        f"Company: {application['partner_name']}\nPurpose: {application['purpose']}\n"
        f"Requested scopes: {application['requested_scopes']}"
    )
    summary = await generate_structured("OFFICER", PROMPT, prompt, ApplicationSummary)
    stored = (summary or await _fallback(application)).model_dump()
    stored["source"] = "model" if summary else "rules"
    return await gateway(
        "PUT", f"/internal/applications/{application['id']}/summary", json={"ai_summary": stored}
    )


@router.get("/applications")
async def applications(
    _grant: ManagePartners, status: str | None = "pending"
) -> list[dict[str, Any]]:
    rows = await gateway(
        "GET", "/internal/applications", params={"status": status} if status else None
    )
    return [await _with_summary(row) for row in rows]


class ApproveIn(BaseModel):
    scopes: list[str] = Field(min_length=1)
    rate_limit_per_min: int | None = Field(default=None, ge=1, le=6000)
    agent_card_url: str | None = None


@router.post("/applications/{application_id}/approve")
async def approve(application_id: str, body: ApproveIn, grant: ManagePartners) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/applications/{application_id}/approve",
        json={**body.model_dump(), "decided_by": grant.staff.id},
    )


class RejectIn(BaseModel):
    note: str = Field(min_length=3)


@router.post("/applications/{application_id}/reject")
async def reject(application_id: str, body: RejectIn, grant: ManagePartners) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/applications/{application_id}/reject",
        json={"note": body.note, "decided_by": grant.staff.id},
    )


@router.get("/partners")
async def partners(_grant: ManagePartners) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/partners")


@router.post("/partners/{partner_id}/{action}")
async def partner_access(
    partner_id: str, action: Literal["revoke", "reinstate"], grant: ManagePartners
) -> dict[str, Any]:
    return await gateway(
        "POST", f"/internal/partners/{partner_id}/{action}", json={"decided_by": grant.staff.id}
    )
