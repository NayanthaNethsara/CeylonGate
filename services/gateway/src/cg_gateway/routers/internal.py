from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from cg_common.audit import ChainReport
from cg_common.auth import Principal
from cg_common.cache import get_cache
from cg_common.errors import CGError
from cg_common.events import EVENTS_CHANNEL, publish_event
from cg_common.ids import user_ref
from cg_common.web import InternalOnly
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from cg_gateway.audit_log import append_audit, verify_audit
from cg_gateway.db import Session
from cg_gateway.invoke import invoke_tool
from cg_gateway.models import (
    AuditEntry,
    Booking,
    Consent,
    MeterEvent,
    Partner,
    PartnerApplication,
    ServiceEntry,
)
from cg_gateway.policy import DEFAULTS, QUOTA_KEYS, policy_value, push_quota, set_policy_value
from cg_gateway.sandbox import sandbox_call

COLOMBO = ZoneInfo("Asia/Colombo")

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[InternalOnly])


def _today_start() -> datetime:
    return datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _month_start() -> datetime:
    return _today_start().replace(day=1)


class ApplicationOut(BaseModel):
    id: str
    partner_name: str
    requested_scopes: list[str]
    contact: str
    purpose: str
    agent_card_url: str | None
    ai_summary: dict[str, Any]
    status: str
    partner_id: str | None
    created_at: datetime


@router.get("/applications", response_model=list[ApplicationOut])
async def list_applications(session: Session, status: str | None = None) -> list[ApplicationOut]:
    query = select(PartnerApplication).order_by(PartnerApplication.created_at)
    if status:
        query = query.where(PartnerApplication.status == status)
    return [
        ApplicationOut.model_validate(row, from_attributes=True)
        for row in await session.scalars(query)
    ]


class SummaryIn(BaseModel):
    ai_summary: dict[str, Any]


@router.put("/applications/{application_id}/summary", response_model=ApplicationOut)
async def store_summary(application_id: str, body: SummaryIn, session: Session) -> ApplicationOut:
    application = await _application(session, application_id)
    application.ai_summary = body.ai_summary
    await session.commit()
    return ApplicationOut.model_validate(application, from_attributes=True)


class ApproveIn(BaseModel):
    scopes: list[str] = Field(min_length=1)
    rate_limit_per_min: int | None = Field(default=None, ge=1, le=6000)
    agent_card_url: str | None = None
    decided_by: str


class RejectIn(BaseModel):
    decided_by: str
    note: str


async def _application(session: Session, application_id: str) -> PartnerApplication:
    application = await session.get(PartnerApplication, application_id)
    if application is None:
        raise CGError("NOT_FOUND", "Application not found")
    return application


@router.post("/applications/{application_id}/approve", response_model=ApplicationOut)
async def approve_application(
    application_id: str, body: ApproveIn, session: Session
) -> ApplicationOut:
    application = await _application(session, application_id)
    if application.status != "pending":
        raise CGError("CONFLICT", f"Application is already {application.status}")
    invalid = set(body.scopes) - set(application.requested_scopes)
    if invalid:
        raise CGError("VALIDATION_ERROR", f"Not requested: {', '.join(sorted(invalid))}")
    now = datetime.now(UTC)
    partner = await session.get(Partner, application.partner_id) if application.partner_id else None
    if partner is None:
        partner = Partner(id=f"ptr_{application.id[4:]}", name=application.partner_name)
        session.add(partner)
        application.partner_id = partner.id
    partner.status = "active"
    partner.scopes = sorted(body.scopes)
    partner.rate_limit_per_min = body.rate_limit_per_min or int(
        await policy_value(session, "partner.default_rate_limit")
    )
    partner.agent_card_url = body.agent_card_url or application.agent_card_url
    partner.approved_by = body.decided_by
    partner.approved_at = now
    application.status = "approved"
    application.decided_by = body.decided_by
    application.decided_at = now
    await session.commit()
    await get_cache().revocation_set(partner.id, False)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="partner.approved",
        resource=partner.id,
        outcome="allowed",
        details={"scopes": partner.scopes, "rate_limit": partner.rate_limit_per_min},
    )
    await publish_event("partner.approved", {"partner_id": partner.id, "scopes": partner.scopes})
    return ApplicationOut.model_validate(application, from_attributes=True)


@router.post("/applications/{application_id}/reject", response_model=ApplicationOut)
async def reject_application(
    application_id: str, body: RejectIn, session: Session
) -> ApplicationOut:
    application = await _application(session, application_id)
    if application.status != "pending":
        raise CGError("CONFLICT", f"Application is already {application.status}")
    application.status = "rejected"
    application.decided_by = body.decided_by
    application.decided_at = datetime.now(UTC)
    application.decision_note = body.note
    await session.commit()
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="partner.rejected",
        resource=application.id,
        outcome="allowed",
    )
    return ApplicationOut.model_validate(application, from_attributes=True)


class PartnerOut(BaseModel):
    id: str
    name: str
    status: str
    scopes: list[str]
    rate_limit_per_min: int
    calls_today: int
    fees_month_lkr: int


@router.get("/partners", response_model=list[PartnerOut])
async def list_partners(session: Session) -> list[PartnerOut]:
    partners = list(await session.scalars(select(Partner).order_by(Partner.name)))
    calls = dict(
        (
            await session.execute(
                select(MeterEvent.partner_id, func.count())
                .where(MeterEvent.created_at >= _today_start())
                .group_by(MeterEvent.partner_id)
            )
        ).all()
    )
    fees = dict(
        (
            await session.execute(
                select(MeterEvent.partner_id, func.sum(MeterEvent.fee_lkr))
                .where(MeterEvent.created_at >= _month_start())
                .group_by(MeterEvent.partner_id)
            )
        ).all()
    )
    return [
        PartnerOut(
            id=partner.id,
            name=partner.name,
            status=partner.status,
            scopes=partner.scopes,
            rate_limit_per_min=partner.rate_limit_per_min,
            calls_today=calls.get(partner.id, 0),
            fees_month_lkr=fees.get(partner.id, 0) or 0,
        )
        for partner in partners
    ]


class DecisionBy(BaseModel):
    decided_by: str


@router.post("/partners/{partner_id}/revoke", response_model=PartnerOut)
async def revoke_partner(partner_id: str, body: DecisionBy, session: Session) -> PartnerOut:
    partner = await session.get(Partner, partner_id)
    if partner is None:
        raise CGError("NOT_FOUND", "Partner not found")
    now = datetime.now(UTC)
    partner.status = "revoked"
    consents = await session.scalars(
        select(Consent).where(Consent.partner_id == partner_id, Consent.revoked_at.is_(None))
    )
    for consent in consents:
        consent.revoked_at = now
        consent.revoked_reason = "partner_revoked"
    await session.commit()
    await get_cache().revocation_set(partner_id, True)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="partner.revoked",
        resource=partner_id,
        outcome="allowed",
    )
    await publish_event("partner.revoked", {"partner_id": partner_id})
    return await list_partners_by_id(session, partner_id)


@router.post("/partners/{partner_id}/reinstate", response_model=PartnerOut)
async def reinstate_partner(partner_id: str, body: DecisionBy, session: Session) -> PartnerOut:
    partner = await session.get(Partner, partner_id)
    if partner is None:
        raise CGError("NOT_FOUND", "Partner not found")
    partner.status = "active"
    await session.commit()
    await get_cache().revocation_set(partner_id, False)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="partner.reinstated",
        resource=partner_id,
        outcome="allowed",
    )
    await publish_event("partner.approved", {"partner_id": partner_id})
    return await list_partners_by_id(session, partner_id)


async def list_partners_by_id(session: Session, partner_id: str) -> PartnerOut:
    return next(row for row in await list_partners(session) if row.id == partner_id)


class StateChangeIn(BaseModel):
    service: Literal["wildlife", "railways"]
    action: Literal["close_block", "open_block", "cancel_run", "restore_run", "delay_run"]
    target: str
    from_date: date | None = None
    to_date: date | None = None
    delay_minutes: int = 0
    reason: str | None = None
    officer_id: str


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
async def publish_state_change(body: StateChangeIn, session: Session) -> dict[str, Any]:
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
        actor_id=body.officer_id,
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
    decided_by: str


@router.post("/capacity")
async def apply_capacity(body: CapacityIn, session: Session) -> dict[str, Any]:
    run = await sandbox_call(
        "POST", f"/railways/runs/{body.run_id}/carriages", json={"seats": body.seats}
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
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
    decided_by: str


class TrainUpdateInternalIn(BaseModel):
    name: str | None = None
    origin: str | None = None
    destination: str | None = None
    stops: list[str] | None = None
    depart_time: str | None = None
    arrive_time: str | None = None
    fares_lkr: dict[str, int] | None = None
    active: bool | None = None
    decided_by: str


class RunGenerateInternalIn(BaseModel):
    train_no: str | None = None
    date_from: str
    date_to: str
    decided_by: str


class RunUpdateInternalIn(BaseModel):
    status: str | None = None
    delay_minutes: int | None = None
    platform: str | None = None
    cancel_reason: str | None = None
    capacity: int | None = None
    decided_by: str


class CounterBookingInternalIn(BaseModel):
    run_id: str
    seats: int = Field(ge=1, le=12)
    passenger_ref: str = "COUNTER"
    decided_by: str


@router.get("/railways/summary")
async def railway_summary() -> dict[str, Any]:
    return await sandbox_call("GET", "/railways/summary")


@router.get("/railways/trains")
async def railway_catalog() -> list[dict[str, Any]]:
    return await sandbox_call("GET", "/railways/catalog")


@router.post("/railways/trains", status_code=201)
async def create_railway_train(body: TrainCreateInternalIn, session: Session) -> dict[str, Any]:
    created = await sandbox_call(
        "POST",
        "/railways/trains",
        json=body.model_dump(mode="json", exclude={"decided_by"}, exclude_none=True),
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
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
    train_no: str, body: TrainUpdateInternalIn, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude={"decided_by"}, exclude_none=True)
    updated = await sandbox_call("PATCH", f"/railways/trains/{train_no}", json=changes)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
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
async def retire_railway_train(train_no: str, decided_by: str, session: Session) -> dict[str, Any]:
    retired = await sandbox_call("DELETE", f"/railways/trains/{train_no}")
    await append_audit(
        session,
        actor_type="officer",
        actor_id=decided_by,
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
async def generate_railway_runs(body: RunGenerateInternalIn, session: Session) -> dict[str, Any]:
    result = await sandbox_call(
        "POST",
        "/railways/runs/generate",
        json=body.model_dump(mode="json", exclude={"decided_by"}, exclude_none=True),
    )
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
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
    run_id: str, body: RunUpdateInternalIn, session: Session
) -> dict[str, Any]:
    changes = body.model_dump(mode="json", exclude={"decided_by"}, exclude_none=True)
    updated = await sandbox_call("PATCH", f"/railways/runs/{run_id}", json=changes)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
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
    body: CounterBookingInternalIn, session: Session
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
        actor_id=body.decided_by,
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
async def checkin_railway_booking(pnr: str, body: DecisionBy, session: Session) -> dict[str, Any]:
    checked = await sandbox_call("POST", f"/railways/bookings/{pnr}/check-in")
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="railways.booking.checked_in",
        resource=pnr,
        outcome="allowed",
    )
    await publish_event("booking.created", {"service": "railways", "pnr": pnr})
    return checked


@router.post("/railways/bookings/{pnr}/cancel")
async def cancel_railway_booking(pnr: str, body: DecisionBy, session: Session) -> dict[str, Any]:
    result = await sandbox_call("DELETE", f"/railways/bookings/{pnr}")
    mirrored = list(
        await session.scalars(
            select(Booking).where(Booking.service == "railways", Booking.sandbox_ref == pnr)
        )
    )
    for row in mirrored:
        row.status = "cancelled"
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.decided_by,
        action="railways.booking.cancelled",
        resource=pnr,
        outcome="allowed",
    )
    await publish_event("booking.cancelled", {"service": "railways", "pnr": pnr})
    return result


@router.get("/wildlife/{path:path}")
async def wildlife_read(path: str, block: str | None = None, status: str | None = None) -> Any:
    if not path.startswith(("parks/", "slots", "group-requests/", "refunds")):
        raise CGError("NOT_FOUND", "Unknown wildlife resource")
    params = {key: value for key, value in {"block": block, "status": status}.items() if value}
    return await sandbox_call("GET", f"/wildlife/{path}", params=params)


class WildlifeWriteIn(BaseModel):
    body: dict[str, Any]
    officer_id: str


@router.post("/wildlife/{path:path}")
async def wildlife_write(path: str, payload: WildlifeWriteIn, session: Session) -> Any:
    if not path.startswith(("group-requests", "refunds")):
        raise CGError("NOT_FOUND", "Unknown wildlife resource")
    method = "PATCH" if path.count("/") >= 1 else "POST"
    result = await sandbox_call(method, f"/wildlife/{path}", json=payload.body)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=payload.officer_id,
        action=f"wildlife.{path.split('/')[0]}.{payload.body.get('status', 'create')}",
        resource=path,
        outcome="allowed",
    )
    return result


class CitizenToolIn(BaseModel):
    nic: str
    args: dict[str, Any] = Field(default_factory=dict)


@router.post("/citizen/tools/{tool}")
async def citizen_tool(tool: str, body: CitizenToolIn) -> dict[str, Any]:
    nic = body.nic.strip().upper()
    principal = Principal(
        kind="user",
        subject=nic,
        user_ref=user_ref(nic),
        scopes=set(),
        channel="citizen",
        token_id=f"citizen:{nic}",
    )
    args = dict(body.args)
    if tool.endswith(("book_seats", "book_permit")) and not args.get("travellers"):
        args["travellers"] = [nic]
    return await invoke_tool(tool, args, principal)


@router.get("/citizens/{nic}")
async def citizen_record(nic: str) -> dict[str, Any]:
    return await sandbox_call("GET", f"/citizens/{nic.strip().upper()}")


@router.get("/citizens/{nic}/alerts")
async def citizen_alerts(nic: str, include_acknowledged: bool = False) -> list[dict[str, Any]]:
    return await sandbox_call(
        "GET",
        f"/citizens/{nic.strip().upper()}/alerts",
        params={"include_acknowledged": str(include_acknowledged).lower()},
    )


@router.post("/citizens/{nic}/alerts/{alert_id}/ack")
async def citizen_alert_ack(nic: str, alert_id: str) -> dict[str, Any]:
    return await sandbox_call("POST", f"/citizens/{nic.strip().upper()}/alerts/{alert_id}/ack")


@router.post("/citizens/{nic}/companions")
async def citizen_add_companion(nic: str, body: dict[str, Any]) -> dict[str, Any]:
    return await sandbox_call("POST", f"/citizens/{nic.strip().upper()}/companions", json=body)


@router.get("/audit/verify", response_model=ChainReport)
async def audit_verify(session: Session) -> ChainReport:
    return await verify_audit(session)


class AuditOut(BaseModel):
    seq: int
    ts: datetime
    actor_type: str
    actor_id: str
    on_behalf_of: str | None
    action: str
    resource: str
    outcome: str
    details: dict[str, Any]
    trace_id: str | None


@router.get("/audit", response_model=list[AuditOut])
async def audit_list(
    session: Session,
    limit: int = 50,
    on_behalf_of: str | None = None,
    actor_id: str | None = None,
    actor_ids: str | None = None,
    refused_only: bool = False,
) -> list[AuditOut]:
    query = select(AuditEntry).order_by(AuditEntry.seq.desc()).limit(min(limit, 500))
    if on_behalf_of:
        query = query.where(AuditEntry.on_behalf_of == on_behalf_of)
    if actor_id:
        query = query.where(AuditEntry.actor_id == actor_id)
    if actor_ids is not None:
        query = query.where(AuditEntry.actor_id.in_(actor_ids.split(",")))
    if refused_only:
        query = query.where(AuditEntry.outcome.like("refused:%"))
    return [
        AuditOut.model_validate(row, from_attributes=True) for row in await session.scalars(query)
    ]


class Metrics(BaseModel):
    revenue_lkr: int
    partner_calls: int
    citizen_requests: int
    refused_calls: int
    revenue_by_service: dict[str, int]
    traffic_by_hour: list[dict[str, int]]
    audit_entries: int


@router.get("/metrics", response_model=Metrics)
async def metrics(session: Session, period: Literal["today", "week", "month"] = "today") -> Metrics:
    since = {
        "today": _today_start(),
        "week": _today_start() - timedelta(days=6),
        "month": _month_start(),
    }[period]
    events = list(await session.scalars(select(MeterEvent).where(MeterEvent.created_at >= since)))
    refused = await session.scalar(
        select(func.count())
        .select_from(AuditEntry)
        .where(AuditEntry.ts >= since, AuditEntry.outcome.like("refused:%"))
    )
    entries = await session.scalar(select(func.count()).select_from(AuditEntry))
    by_service: dict[str, int] = {}
    hours: dict[int, dict[str, int]] = {
        hour: {"hour": hour, "partner": 0, "citizen": 0} for hour in range(24)
    }
    for event in events:
        by_service[event.service] = by_service.get(event.service, 0) + event.fee_lkr
        created = (
            event.created_at if event.created_at.tzinfo else event.created_at.replace(tzinfo=UTC)
        )
        channel = "citizen" if event.channel == "citizen" else "partner"
        hours[created.astimezone(COLOMBO).hour][channel] += 1
    return Metrics(
        revenue_lkr=sum(event.fee_lkr for event in events),
        partner_calls=sum(1 for event in events if event.channel == "partner"),
        citizen_requests=sum(1 for event in events if event.channel == "citizen"),
        refused_calls=refused or 0,
        revenue_by_service=by_service,
        traffic_by_hour=[hours[hour] for hour in range(24)],
        audit_entries=entries or 0,
    )


class ConsentLogOut(BaseModel):
    id: str
    created_at: datetime
    user_ref: str
    partner_id: str
    partner_name: str
    purpose: str
    items: list[str]
    status: str


def _consent_status(consent: Consent) -> str:
    if consent.revoked_at is not None:
        return "ended_by_revocation" if consent.revoked_reason == "partner_revoked" else "withdrawn"
    expires = (
        consent.expires_at if consent.expires_at.tzinfo else consent.expires_at.replace(tzinfo=UTC)
    )
    return "expired" if expires <= datetime.now(UTC) else "in_use"


@router.get("/consents", response_model=list[ConsentLogOut])
async def consent_log(
    session: Session, limit: int = 50, user_ref: str | None = None
) -> list[ConsentLogOut]:
    query = select(Consent, Partner.name).join(Partner, Partner.id == Consent.partner_id)
    if user_ref:
        query = query.where(Consent.user_ref == user_ref)
    rows = await session.execute(query.order_by(Consent.created_at.desc()).limit(min(limit, 200)))
    return [
        ConsentLogOut(
            id=consent.id,
            created_at=consent.created_at,
            user_ref=consent.user_ref,
            partner_id=consent.partner_id,
            partner_name=name,
            purpose=consent.purpose,
            items=[item["label"] for item in consent.limits],
            status=_consent_status(consent),
        )
        for consent, name in rows.all()
    ]


class WithdrawIn(BaseModel):
    user_ref: str


@router.post("/consents/{consent_id}/withdraw", response_model=ConsentLogOut)
async def withdraw_consent(consent_id: str, body: WithdrawIn, session: Session) -> ConsentLogOut:
    consent = await session.get(Consent, consent_id)
    if consent is None or consent.user_ref != body.user_ref:
        raise CGError("NOT_FOUND", "Consent not found")
    if consent.revoked_at is None:
        consent.revoked_at = datetime.now(UTC)
        consent.revoked_reason = "withdrawn"
        await session.commit()
        await append_audit(
            session,
            actor_type="user",
            actor_id=body.user_ref,
            on_behalf_of=body.user_ref,
            action="consent.withdrawn",
            resource=consent_id,
            outcome="allowed",
        )
    return next(
        row for row in await consent_log(session, 200, body.user_ref) if row.id == consent_id
    )


class BookingOut(BaseModel):
    id: str
    service: str
    sandbox_ref: str
    target: str
    service_date: date
    partner_id: str | None
    channel: str
    units: int
    status: str
    created_at: datetime


@router.get("/bookings", response_model=list[BookingOut])
async def bookings(
    session: Session, user_ref: str | None = None, limit: int = 50
) -> list[BookingOut]:
    query = select(Booking).order_by(Booking.created_at.desc()).limit(min(limit, 200))
    if user_ref:
        query = query.where(Booking.user_ref == user_ref)
    return [
        BookingOut.model_validate(row, from_attributes=True) for row in await session.scalars(query)
    ]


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
    rows = await session.scalars(select(ServiceEntry).order_by(ServiceEntry.service_id))
    return [ServiceOut.model_validate(row, from_attributes=True) for row in rows]


class ServiceSwitchIn(BaseModel):
    reason: str = Field(min_length=3)
    by: str


@router.post("/services/{service_id}/{state}", response_model=ServiceOut)
async def switch_service(
    service_id: str, state: Literal["enable", "disable"], body: ServiceSwitchIn, session: Session
) -> ServiceOut:
    service = await session.get(ServiceEntry, service_id)
    if service is None:
        raise CGError("NOT_FOUND", "Service not found")
    service.enabled = state == "enable"
    service.disabled_reason = None if service.enabled else body.reason
    service.updated_by = body.by
    service.updated_at = datetime.now(UTC)
    await session.commit()
    await append_audit(
        session,
        actor_type="officer",
        actor_id=body.by,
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


class PolicyValuesIn(BaseModel):
    values: dict[str, Any]


@router.put("/policies")
async def apply_policies(body: PolicyValuesIn, session: Session) -> dict[str, Any]:
    unknown = set(body.values) - set(DEFAULTS)
    if unknown:
        raise CGError("VALIDATION_ERROR", f"Unknown policy keys: {', '.join(sorted(unknown))}")
    for key, value in body.values.items():
        await set_policy_value(session, key, value)
    await session.commit()
    if set(body.values) & set(QUOTA_KEYS):
        await push_quota(session)
    return await read_policies(session)


@router.get("/events")
async def recent_events(after: int = 0, type: str | None = None) -> list[dict[str, Any]]:
    events = await get_cache().recent(EVENTS_CHANNEL, after)
    return [event for event in events if type is None or event["type"] == type]


class StaffActionIn(BaseModel):
    actor_id: str
    role: str
    action: str
    resource: str
    details: dict[str, Any] = Field(default_factory=dict)


@router.post("/audit", status_code=201)
async def record_staff_action(body: StaffActionIn, session: Session) -> dict[str, Any]:
    entry = await append_audit(
        session,
        actor_type="officer",
        actor_id=body.actor_id,
        action=body.action,
        resource=body.resource,
        outcome="allowed",
        details={**body.details, "role": body.role},
    )
    return {"seq": entry.seq, "id": entry.id}
