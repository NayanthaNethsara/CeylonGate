from datetime import UTC, date, datetime
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.policy import PolicySnapshot, compare
from cg_common.web import ActingActor, ActingOfficer
from fastapi import APIRouter, Query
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
from cg_gateway.repositories import AuditRepository, PartnerRepository
from cg_gateway.sandbox import sandbox_call

router = APIRouter()


class StateChangeIn(BaseModel):
    service: Literal["wildlife", "railways"]
    action: Literal["close_block", "open_block", "cancel_run", "restore_run", "delay_run"]
    target: str
    from_date: date | None = None
    to_date: date | None = None
    delay_minutes: int = 0
    reason: str | None = None


async def _affected(service: str, target: str, date_from: date, date_to: date) -> Any:
    window = {"date_from": date_from.isoformat(), "date_to": date_to.isoformat()}
    if service == "railways":
        return await sandbox_call(
            "GET", "/railways/bookings/affected", params={"train_no": target, **window}
        )
    return await sandbox_call(
        "GET", "/wildlife/permits/affected", params={"block": target, **window}
    )


async def _apply_wildlife(body: StateChangeIn) -> Any:
    closing = body.action == "close_block"
    return await sandbox_call(
        "POST",
        f"/wildlife/blocks/{body.target}/status",
        json={
            "status": "closed" if closing else "open",
            "closed_from": body.from_date.isoformat() if closing and body.from_date else None,
            "closed_to": body.to_date.isoformat() if closing and body.to_date else None,
            "reason": body.reason if closing else None,
        },
    )


async def _apply_railways(body: StateChangeIn) -> Any:
    if body.from_date is None:
        raise CGError("VALIDATION_ERROR", "A train change needs a start date")
    status = {
        "cancel_run": "cancelled",
        "delay_run": "delayed",
        "restore_run": "running",
    }[body.action]
    return await sandbox_call(
        "POST",
        f"/railways/trains/{body.target}/status",
        json={
            "status": status,
            "date_from": body.from_date.isoformat(),
            "date_to": (body.to_date or body.from_date).isoformat(),
            "delay_minutes": body.delay_minutes if body.action == "delay_run" else 0,
            "reason": body.reason,
        },
    )


ACTIONS_BY_SERVICE = {
    "wildlife": {"close_block", "open_block"},
    "railways": {"cancel_run", "restore_run", "delay_run"},
}


@router.post("/state-changes")
async def publish_state_change(
    body: StateChangeIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    if body.action not in ACTIONS_BY_SERVICE[body.service]:
        raise CGError("VALIDATION_ERROR", f"{body.action} is not a {body.service} change")
    railways = body.service == "railways"
    result = await (_apply_railways(body) if railways else _apply_wildlife(body))
    effect = None
    if body.action in ("close_block", "cancel_run") and body.from_date:
        effect = await _affected(
            body.service, body.target, body.from_date, body.to_date or body.from_date
        )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action=f"state.{body.action}",
        resource=body.target,
        outcome="allowed",
        details={
            "from": body.from_date.isoformat() if body.from_date else None,
            "to": body.to_date.isoformat() if body.to_date else None,
            "reason": body.reason,
        },
    )
    await publish_event(
        "state.changed",
        {
            "service": body.service,
            "action": body.action,
            "target": body.target,
            "from": str(body.from_date),
            "to": str(body.to_date),
            "reason": body.reason,
        },
    )
    return {"train" if railways else "block": result, "affected": effect}


@router.get("/state-changes/effect")
async def state_change_effect(
    target: str, date_from: date, date_to: date, service: str = "wildlife"
) -> dict[str, Any]:
    return await _affected(service, target, date_from, date_to)


class CapacityIn(BaseModel):
    run_id: str
    seats: int = Field(gt=0, le=200)


@router.post("/capacity")
async def apply_capacity(
    body: CapacityIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    run = await sandbox_call(
        "POST", f"/railways/runs/{body.run_id}/carriages", json={"seats": body.seats}
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="state.add_carriage",
        resource=body.run_id,
        outcome="allowed",
        details={"seats": body.seats},
    )
    await publish_event(
        "state.changed", {"service": "railways", "action": "add_carriage", "target": body.run_id}
    )
    return run


@router.get("/railways/runs")
async def railway_runs(
    origin: str | None = None,
    destination: str | None = None,
    date: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    train_no: str | None = None,
    travel_class: str | None = Query(default=None, alias="class"),
) -> list[dict[str, Any]]:
    params = {
        key: value
        for key, value in {
            "origin": origin,
            "destination": destination,
            "date": date.isoformat() if date else None,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "train_no": train_no,
            "class": travel_class,
        }.items()
        if value
    }
    return await sandbox_call("GET", "/railways/trains", params=params)


class TrainCreateInternalIn(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    stops: list[str] | None = None
    depart_time: str
    arrive_time: str
    classes: list[str]
    fares_lkr: dict[str, int] | None = None


class TrainUpdateInternalIn(BaseModel):
    name: str | None = None
    origin: str | None = None
    destination: str | None = None
    stops: list[str] | None = None
    depart_time: str | None = None
    arrive_time: str | None = None
    fares_lkr: dict[str, int] | None = None
    active: bool | None = None


class RunGenerateInternalIn(BaseModel):
    train_no: str | None = None
    date_from: str
    date_to: str


class RunUpdateInternalIn(BaseModel):
    status: str | None = None
    delay_minutes: int | None = None
    platform: str | None = None
    cancel_reason: str | None = None
    capacity: int | None = None


class CounterBookingInternalIn(BaseModel):
    run_id: str
    seats: int = Field(ge=1, le=12)
    passenger_ref: str = "COUNTER"


@router.get("/railways/summary")
async def railway_summary() -> dict[str, Any]:
    return await sandbox_call("GET", "/railways/summary")


@router.get("/railways/trains")
async def railway_catalog() -> list[dict[str, Any]]:
    return await sandbox_call("GET", "/railways/catalog")


@router.post("/railways/trains", status_code=201)
async def create_railway_train(
    body: TrainCreateInternalIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    created = await sandbox_call(
        "POST",
        "/railways/trains",
        json=body.model_dump(mode="json", exclude_none=True),
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.train.created",
        resource=body.train_no,
        outcome="allowed",
        details={"name": body.name, "classes": body.classes},
    )
    await publish_event(
        "state.changed",
        {"service": "railways", "action": "train_created", "target": body.train_no},
    )
    return created


@router.patch("/railways/trains/{train_no}")
async def update_railway_train(
    train_no: str, body: TrainUpdateInternalIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude_none=True)
    updated = await sandbox_call("PATCH", f"/railways/trains/{train_no}", json=changes)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.train.updated",
        resource=train_no,
        outcome="allowed",
        details=changes,
    )
    await publish_event(
        "state.changed",
        {"service": "railways", "action": "train_updated", "target": train_no},
    )
    return updated


@router.delete("/railways/trains/{train_no}")
async def retire_railway_train(
    train_no: str, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    retired = await sandbox_call("DELETE", f"/railways/trains/{train_no}")
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.train.retired",
        resource=train_no,
        outcome="allowed",
    )
    await publish_event(
        "state.changed",
        {"service": "railways", "action": "train_retired", "target": train_no},
    )
    return retired


@router.post("/railways/runs/generate")
async def generate_railway_runs(
    body: RunGenerateInternalIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    result = await sandbox_call(
        "POST",
        "/railways/runs/generate",
        json=body.model_dump(mode="json", exclude_none=True),
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.runs.generated",
        resource=body.train_no or "all",
        outcome="allowed",
        details={"created": result["created"], "from": body.date_from, "to": body.date_to},
    )
    await publish_event(
        "state.changed",
        {"service": "railways", "action": "runs_generated", "target": body.train_no or "all"},
    )
    return result


@router.patch("/railways/runs/{run_id}")
async def update_railway_run(
    run_id: str, body: RunUpdateInternalIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude_none=True)
    updated = await sandbox_call("PATCH", f"/railways/runs/{run_id}", json=changes)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.run.updated",
        resource=run_id,
        outcome="allowed",
        details=changes,
    )
    await publish_event(
        "state.changed",
        {"service": "railways", "action": "run_updated", "target": run_id},
    )
    return updated


@router.get("/railways/bookings")
async def railway_bookings(
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[dict[str, Any]]:
    params = {
        key: value
        for key, value in {
            "train_no": train_no,
            "status": status,
            "channel": channel,
            "pnr": pnr,
        }.items()
        if value
    }
    return await sandbox_call("GET", "/railways/bookings", params=params)


@router.post("/railways/bookings", status_code=201)
async def create_counter_booking(
    body: CounterBookingInternalIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    travellers = [f"{body.passenger_ref}-{idx + 1}" for idx in range(body.seats)]
    created = await sandbox_call(
        "POST",
        "/railways/bookings",
        json={"run_id": body.run_id, "travellers": travellers, "channel": "counter"},
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.booking.counter_created",
        resource=created["pnr"],
        outcome="allowed",
        details={"run_id": body.run_id, "seats": body.seats, "fare_lkr": created["fare_lkr"]},
    )
    await publish_event(
        "booking.created", {"service": "railways", "pnr": created["pnr"], "channel": "counter"}
    )
    return created


@router.post("/railways/bookings/{pnr}/check-in")
async def checkin_railway_booking(
    pnr: str, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    checked = await sandbox_call("POST", f"/railways/bookings/{pnr}/check-in")
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.booking.checked_in",
        resource=pnr,
        outcome="allowed",
    )
    await publish_event("booking.created", {"service": "railways", "pnr": pnr})
    return checked


@router.post("/railways/bookings/{pnr}/cancel")
async def cancel_railway_booking(
    pnr: str, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    result = await sandbox_call("DELETE", f"/railways/bookings/{pnr}")
    mirrored = await AuditRepository(session).list_bookings_by_ref("railways", pnr)
    for row in mirrored:
        row.status = "cancelled"
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="railways.booking.cancelled",
        resource=pnr,
        outcome="allowed",
    )
    await publish_event("booking.cancelled", {"service": "railways", "pnr": pnr})
    return result


@router.get("/wildlife/{path:path}")
async def wildlife_read(
    path: str,
    block: str | None = None,
    status: str | None = None,
    date: str | None = None,
    park: str | None = None,
) -> Any:
    if not path.startswith(("parks/", "slots", "group-requests/", "refunds")):
        raise CGError("NOT_FOUND", "Unknown wildlife resource")
    params = {
        key: value
        for key, value in {"block": block, "status": status, "date": date, "park": park}.items()
        if value
    }
    return await sandbox_call("GET", f"/wildlife/{path}", params=params)


class WildlifeWriteIn(BaseModel):
    body: dict[str, Any]


@router.post("/wildlife/{path:path}")
async def wildlife_write(
    path: str, payload: WildlifeWriteIn, actor: ActingActor, session: Session
) -> Any:
    if not path.startswith(("group-requests", "refunds")):
        raise CGError("NOT_FOUND", "Unknown wildlife resource")
    if actor.kind == "citizen" and path != "refunds":
        raise CGError("FORBIDDEN", "Citizens may only ask for a closure refund")
    citizen = actor.kind == "citizen"
    body = dict(payload.body)
    if path.startswith("refunds/"):
        body["approved_by"] = actor.id
    method = "PATCH" if path.count("/") >= 1 else "POST"
    result = await sandbox_call(method, f"/wildlife/{path}", json=body)
    await append_audit(
        session,
        actor_type=actor.kind,
        actor_id=actor.user_ref if citizen else actor.id,
        on_behalf_of=actor.user_ref if citizen else None,
        action=f"wildlife.{path.split('/')[0]}.{body.get('status', 'create')}",
        resource=path,
        outcome="allowed",
    )
    return result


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
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action=f"service.{'resumed' if service.enabled else 'paused'}",
        resource=service_id,
        outcome="allowed",
        details={"reason": body.reason},
    )
    await publish_event(
        "service.resumed" if service.enabled else "service.paused", {"service_id": service_id}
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
