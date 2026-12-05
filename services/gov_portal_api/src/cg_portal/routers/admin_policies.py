from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.ids import new_id
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cg_portal import policies as policy_store
from cg_portal.access import CurrentStaff, Grant, requires
from cg_portal.catalogue import ETA_RULES, POLICIES
from cg_portal.clients import audit, gateway
from cg_portal.db import Session
from cg_portal.models import PolicyChange
from cg_portal.policies import apply_due_changes, current_value
from cg_portal.repositories import PolicyRepository

router = APIRouter(prefix="/admin", tags=["admin policies"])
Propose = Annotated[Grant, Depends(requires("propose_policy_change"))]
Approve = Annotated[Grant, Depends(requires("approve_policy_change"))]
ManagePartners = Annotated[Grant, Depends(requires("manage_partners"))]


class PolicyRow(BaseModel):
    key: str
    label: str
    unit: str
    department: str
    value: Any
    effective_from: date | None
    scheduled: list[dict[str, Any]]


class ChangeOut(BaseModel):
    id: str
    key: str
    label: str
    old_value: Any
    new_value: Any
    effective_from: date
    reason: str
    proposed_by: str
    proposed_at: datetime
    status: str
    applied: bool
    decided_by: str | None
    decided_at: datetime | None


def _change_out(change: PolicyChange) -> ChangeOut:
    return ChangeOut(
        id=change.id,
        key=change.key,
        label=POLICIES[change.key].label,
        old_value=change.old_value.get("v"),
        new_value=change.new_value.get("v"),
        effective_from=change.effective_from,
        reason=change.reason,
        proposed_by=change.proposed_by,
        proposed_at=change.proposed_at,
        status=change.status,
        applied=change.applied,
        decided_by=change.decided_by,
        decided_at=change.decided_at,
    )


class PoliciesOut(BaseModel):
    values: list[PolicyRow]
    changes: list[ChangeOut]
    eta_rules: list[dict[str, str]]


@router.get("/policies", response_model=PoliciesOut)
async def read_policies(_staff: CurrentStaff, session: Session) -> PoliciesOut:
    repo = PolicyRepository(session)
    changes = await repo.list_changes_ordered()
    rows = []
    for key, policy in POLICIES.items():
        value = await repo.get_value(key)
        rows.append(
            PolicyRow(
                key=key,
                label=policy.label,
                unit=policy.unit,
                department=policy.department,
                value=current_value(value, key),
                effective_from=value.effective_from if value else None,
                scheduled=[
                    {
                        "change_id": change.id,
                        "value": change.new_value.get("v"),
                        "effective_from": change.effective_from.isoformat(),
                    }
                    for change in changes
                    if change.key == key and change.status == "approved" and not change.applied
                ],
            )
        )
    return PoliciesOut(
        values=rows,
        changes=[_change_out(change) for change in changes],
        eta_rules=[{"rule_id": rule_id, "text": text} for rule_id, text in ETA_RULES],
    )


class ProposeIn(BaseModel):
    key: str
    new_value: float
    effective_from: date
    reason: str = Field(min_length=5)


@router.post("/policies/changes", response_model=ChangeOut, status_code=201)
async def propose(body: ProposeIn, grant: Propose, session: Session) -> ChangeOut:
    policy = POLICIES.get(body.key)
    if policy is None:
        raise CGError("VALIDATION_ERROR", "Unknown policy")
    if grant.scope_rule != "all" and policy.department != grant.staff.department_id:
        raise CGError("FORBIDDEN", "You can only propose changes for your own department")
    if body.effective_from < policy_store._today():
        raise CGError("VALIDATION_ERROR", "The effective date cannot be in the past")
    repo = PolicyRepository(session)
    value = await repo.get_value(body.key)
    change = PolicyChange(
        id=new_id("pch"),
        key=body.key,
        old_value={"v": current_value(value, body.key)},
        new_value={"v": body.new_value},
        effective_from=body.effective_from,
        reason=body.reason,
        proposed_by=grant.staff.id,
    )
    repo.add_change(change)
    await repo.commit()
    await audit(grant.actor, "policy.proposed", change.id, {"key": change.key})
    await publish_event("policy.proposed", {"change_id": change.id, "key": change.key})
    return _change_out(change)


async def _pending(session: Session, change_id: str) -> PolicyChange:
    change = await PolicyRepository(session).get_change(change_id)
    if change is None:
        raise CGError("NOT_FOUND", "Policy change not found")
    if change.status != "pending":
        raise CGError("CONFLICT", f"This change is already {change.status}")
    return change


@router.post("/policies/changes/{change_id}/approve", response_model=ChangeOut)
async def approve(change_id: str, grant: Approve, session: Session) -> ChangeOut:
    change = await _pending(session, change_id)
    if change.proposed_by == grant.staff.id:
        raise CGError("SELF_APPROVAL", "Nobody can approve their own change")
    change.status = "approved"
    change.decided_by = grant.staff.id
    change.decided_at = datetime.now(UTC)
    await PolicyRepository(session).commit()
    await audit(grant.actor, "policy.approved", change.id, {"key": change.key})
    await publish_event("policy.approved", {"change_id": change.id, "key": change.key})
    await apply_due_changes(session)
    return _change_out(change)


@router.post("/policies/changes/{change_id}/send-back", response_model=ChangeOut)
async def send_back(change_id: str, grant: Approve, session: Session) -> ChangeOut:
    change = await _pending(session, change_id)
    if change.proposed_by == grant.staff.id:
        raise CGError("SELF_APPROVAL", "Nobody can decide their own change")
    change.status = "sent_back"
    change.decided_by = grant.staff.id
    change.decided_at = datetime.now(UTC)
    await PolicyRepository(session).commit()
    await audit(grant.actor, "policy.sent_back", change.id, {"key": change.key})
    return _change_out(change)


@router.get("/services")
async def services(_staff: CurrentStaff) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/services")


class SwitchIn(BaseModel):
    reason: str = Field(min_length=3)


@router.post("/services/{service_id}/{state}")
async def switch_service(
    service_id: str, state: Literal["enable", "disable"], body: SwitchIn, grant: ManagePartners
) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/services/{service_id}/{state}",
        actor=grant.actor,
        json={"reason": body.reason},
    )
