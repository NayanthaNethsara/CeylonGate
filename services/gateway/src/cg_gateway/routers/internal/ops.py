from datetime import UTC, date, datetime
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.policy import PolicySnapshot, compare
from cg_common.web import ActingOfficer
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session
from cg_gateway.policy import (
    DEFAULTS,
    QUOTA_KEYS,
    applied_version,
    policy_value,
    push_quota,
    record_snapshot,
    set_policy_value,
)
from cg_gateway.repositories import PartnerRepository
from cg_gateway.services import operations
from cg_gateway.services.actions import record_action
from cg_gateway.services.operations import StateChangeIn

router = APIRouter()


@router.post("/state-changes")
async def publish_state_change(
    body: StateChangeIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    return await operations.change_state(session, officer, body)


@router.get("/state-changes/effect")
async def state_change_effect(
    target: str, date_from: date, date_to: date, service: str = "wildlife"
) -> dict[str, Any]:
    return await operations.affected(service, target, date_from, date_to)


class CapacityIn(BaseModel):
    run_id: str
    seats: int = Field(gt=0, le=200)


@router.post("/capacity")
async def apply_capacity(
    body: CapacityIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    return await operations.add_carriage(session, officer, body.run_id, body.seats)


class ServiceOut(BaseModel):
    service_id: str
    name: str
    owner_department: str
    exposure: str
    scopes: list[str]
    human_decision_rule: str
    fee_note: str
    enabled: bool
    disabled_reason: str | None


@router.get("/services", response_model=list[ServiceOut])
async def list_services(session: Session) -> list[ServiceOut]:
    rows = await PartnerRepository(session).list_services_ordered()
    return [ServiceOut.model_validate(row, from_attributes=True) for row in rows]


class ServiceSwitchIn(BaseModel):
    reason: str = Field(min_length=3)


@router.post("/services/{service_id}/{state}", response_model=ServiceOut)
async def switch_service(
    service_id: str,
    state: Literal["enable", "disable"],
    body: ServiceSwitchIn,
    officer: ActingOfficer,
    session: Session,
) -> ServiceOut:
    repo = PartnerRepository(session)
    service = await repo.get_service(service_id)
    if service is None:
        raise CGError("NOT_FOUND", "Service not found")
    service.enabled = state == "enable"
    service.disabled_reason = None if service.enabled else body.reason
    service.updated_by = officer.id
    service.updated_at = datetime.now(UTC)
    await repo.commit()
    change = "service.resumed" if service.enabled else "service.paused"
    await record_action(
        session,
        officer,
        change,
        service_id,
        details={"reason": body.reason},
        event=change,
        event_data={"service_id": service_id},
    )
    return ServiceOut.model_validate(service, from_attributes=True)


@router.get("/policies")
async def read_policies(session: Session) -> dict[str, Any]:
    return {key: await policy_value(session, key) for key in DEFAULTS}


@router.put("/policies")
async def apply_policies(body: PolicySnapshot, session: Session) -> dict[str, Any]:
    """Apply the portal's policy snapshot if it is newer than the one already applied."""
    unknown = set(body.values) - set(DEFAULTS)
    if unknown:
        raise CGError("VALIDATION_ERROR", f"Unknown policy keys: {', '.join(sorted(unknown))}")
    if compare(body.version, await applied_version(session)) == "same":
        await session.rollback()
        return {"version": body.version, "applied": False}
    changed = []
    for key, value in sorted(body.values.items()):
        if await policy_value(session, key) != value:
            changed.append(key)
            await set_policy_value(session, key, value)
    await record_snapshot(session, body)
    if set(changed) & set(QUOTA_KEYS):
        # Before commit: if the sandboxes refuse, nothing is applied and the portal retries.
        await push_quota(session)
    await append_audit(
        session,
        actor_type="system",
        actor_id="gov-portal-api",
        action="policy.applied",
        resource=f"policy-v{body.version}",
        outcome="allowed",
        details={"version": body.version, "change_id": body.change_id, "changed": changed},
    )
    return {"version": body.version, "applied": True}
