from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway, sovereign

router = APIRouter(prefix="/auditor", tags=["auditor"])
ReadAudit = Annotated[Grant, Depends(requires("read_audit"))]


def _all(grant: Grant) -> bool:
    return grant.scope_rule == "all"


@router.get("/metrics")
async def metrics(
    grant: ReadAudit, period: Literal["today", "week", "month"] = "today"
) -> dict[str, Any]:
    gateway_metrics = await gateway("GET", "/internal/metrics", params={"period": period})
    stats = await sovereign("GET", "/internal/stats")
    if not _all(grant):
        gateway_metrics = {key: gateway_metrics[key] for key in ("audit_entries",)}
    return {**gateway_metrics, "cases": stats}


@router.get("/audit")
async def audit(grant: ReadAudit, limit: int = 50) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": limit}
    if not _all(grant):
        params["actor_id"] = grant.staff.id
    return await gateway("GET", "/internal/audit", params=params)


@router.get("/refusals")
async def refusals(grant: ReadAudit, limit: int = 20) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": limit, "refused_only": True}
    if not _all(grant):
        params["actor_id"] = grant.staff.id
    return await gateway("GET", "/internal/audit", params=params)


@router.get("/verify")
async def verify(_grant: ReadAudit) -> dict[str, Any]:
    return await gateway("GET", "/internal/audit/verify")


@router.get("/consents")
async def consents(grant: ReadAudit, limit: int = 50) -> list[dict[str, Any]]:
    return (
        await gateway("GET", "/internal/consents", params={"limit": limit}) if _all(grant) else []
    )


@router.get("/overrides")
async def overrides(grant: ReadAudit) -> list[dict[str, Any]]:
    if not _all(grant):
        return []
    rows = await sovereign("GET", "/internal/cases", params={"limit": 200})
    return [row for row in rows if row["override"]]


@router.get("/tasks")
async def live_tasks(grant: ReadAudit) -> list[dict[str, Any]]:
    if not _all(grant):
        return []
    rows = await sovereign("GET", "/internal/cases", params={"limit": 100})
    return [row for row in rows if row["state"] not in ("completed", "rejected")]


@router.get("/records")
async def records(grant: ReadAudit, limit: int = 20) -> list[dict[str, Any]]:
    return (
        await gateway("GET", "/internal/bookings", params={"limit": limit}) if _all(grant) else []
    )
