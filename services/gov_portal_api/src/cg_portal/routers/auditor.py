from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from fastapi import APIRouter, Depends

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway, sovereign
from cg_portal.db import Session
from cg_portal.impact import compute_impact
from cg_portal.repositories import StaffRepository

router = APIRouter(prefix="/auditor", tags=["auditor"])
ReadAudit = Annotated[Grant, Depends(requires("read_audit"))]


def _all(grant: Grant) -> bool:
    return grant.scope_rule == "all"


async def _actors(grant: Grant, session: Session) -> dict[str, Any]:
    if grant.scope_rule == "own_department":
        staff = await StaffRepository(session).list_ids_by_department(grant.staff.department_id)
        return {"actor_ids": ",".join(staff)}
    return {"actor_id": grant.staff.id}


@router.get("/metrics")
async def metrics(
    grant: ReadAudit, period: Literal["today", "week", "month"] = "today"
) -> dict[str, Any]:
    gateway_metrics = await gateway("GET", "/internal/metrics", params={"period": period})
    stats = await sovereign("GET", "/internal/stats")
    if not _all(grant):
        gateway_metrics = {key: gateway_metrics[key] for key in ("audit_entries",)}
    return {**gateway_metrics, "cases": stats}


@router.get("/impact")
async def impact(_grant: ReadAudit, session: Session) -> dict[str, Any]:
    """Aggregated platform impact totals with counts under 5 suppressed."""
    return await compute_impact(session)


@router.get("/audit")
async def audit(grant: ReadAudit, session: Session, limit: int = 50) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": limit}
    if not _all(grant):
        params |= await _actors(grant, session)
    return await gateway("GET", "/internal/audit", params=params)


@router.get("/refusals")
async def refusals(grant: ReadAudit, session: Session, limit: int = 20) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": limit, "refused_only": True}
    if not _all(grant):
        params |= await _actors(grant, session)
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


@router.get("/trace/{trace_id}")
async def trace(trace_id: str, grant: ReadAudit, session: Session) -> dict[str, Any]:
    data = await gateway("GET", f"/internal/audit/trace/{trace_id}")
    if not _all(grant):
        allowed = await _actors(grant, session)
        allowed_ids = (
            set(allowed["actor_ids"].split(","))
            if "actor_ids" in allowed
            else {allowed["actor_id"]}
        )
        entries = data.get("audit_entries", [])
        if not any(entry.get("actor_id") in allowed_ids for entry in entries):
            raise CGError("FORBIDDEN", "This trace belongs to another department")
    return data


@router.get("/export")
async def export_bundle(
    grant: ReadAudit,
    session: Session,
    limit: int = 200,
    refused_only: bool = False,
) -> dict[str, Any]:
    params: dict[str, Any] = {"limit": limit, "refused_only": refused_only}
    if not _all(grant):
        params |= await _actors(grant, session)
    return await gateway("GET", "/internal/audit/export", params=params)
