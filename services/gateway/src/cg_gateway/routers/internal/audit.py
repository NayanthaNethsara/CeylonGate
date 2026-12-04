from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from cg_common.audit import ChainReport
from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import EVENTS_CHANNEL, publish_event
from cg_common.signing import canonical_body, detached_signature
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from cg_gateway.audit_log import append_audit, entry_dict, verify_audit
from cg_gateway.db import Session
from cg_gateway.models import AuditEntry, Booking, Consent, MeterEvent, Partner, WebhookDelivery

COLOMBO = ZoneInfo("Asia/Colombo")

router = APIRouter()


def _today_start() -> datetime:
    return datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _month_start() -> datetime:
    return _today_start().replace(day=1)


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


@router.post("/consents/withdraw-all")
async def withdraw_all_consents(body: WithdrawIn, session: Session) -> dict[str, Any]:
    active = list(
        await session.scalars(
            select(Consent).where(Consent.user_ref == body.user_ref, Consent.revoked_at.is_(None))
        )
    )
    now = datetime.now(UTC)
    consent_ids = [consent.id for consent in active]
    for consent in active:
        consent.revoked_at = now
        consent.revoked_reason = "withdrawn"
    await session.commit()
    if consent_ids:
        await append_audit(
            session,
            actor_type="user",
            actor_id=body.user_ref,
            on_behalf_of=body.user_ref,
            action="consent.withdrawn_all",
            resource=body.user_ref,
            outcome="allowed",
            details={"count": len(consent_ids), "consent_ids": consent_ids},
        )
        await publish_event(
            "consent.withdrawn_all",
            {"user_ref": body.user_ref, "count": len(consent_ids)},
        )
    return {"revoked_count": len(consent_ids), "consent_ids": consent_ids}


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


PIPELINE_STEPS = (
    "authenticate",
    "partner_status",
    "credential",
    "service_enabled",
    "scope",
    "consent",
    "rate_limit",
    "identity_limit",
    "quota",
    "idempotency",
    "execute",
    "audit",
    "meter",
)


def _compute_pipeline_steps(audit_rows: list[AuditEntry], meter_count: int) -> list[dict[str, str]]:
    refused_step: str | None = None
    for row in audit_rows:
        if row.outcome.startswith("refused:") and isinstance(row.details, dict):
            step = row.details.get("step")
            if isinstance(step, str):
                refused_step = step
                break
    steps: list[dict[str, str]] = []
    if refused_step and refused_step in PIPELINE_STEPS:
        failed_idx = PIPELINE_STEPS.index(refused_step)
        for idx, name in enumerate(PIPELINE_STEPS):
            if idx < failed_idx or name == "audit":
                status = "passed"
            elif idx == failed_idx:
                status = "failed"
            else:
                status = "skipped"
            steps.append({"step": name, "status": status})
        return steps
    for name in PIPELINE_STEPS:
        status = "skipped" if name == "meter" and meter_count == 0 else "passed"
        steps.append({"step": name, "status": status})
    return steps


@router.get("/audit/trace/{trace_id}")
async def audit_trace(trace_id: str, session: Session) -> dict[str, Any]:
    audit_rows = list(
        await session.scalars(
            select(AuditEntry).where(AuditEntry.trace_id == trace_id).order_by(AuditEntry.seq)
        )
    )
    if not audit_rows:
        raise CGError("NOT_FOUND", "Trace not found")
    meter_rows = list(
        await session.scalars(
            select(MeterEvent)
            .where(MeterEvent.trace_id == trace_id)
            .order_by(MeterEvent.created_at)
        )
    )
    booking_rows = list(
        await session.scalars(
            select(Booking).where(Booking.trace_id == trace_id).order_by(Booking.created_at)
        )
    )
    webhook_rows = list(
        await session.scalars(
            select(WebhookDelivery)
            .where(WebhookDelivery.trace_id == trace_id)
            .order_by(WebhookDelivery.delivered_at)
        )
    )
    return {
        "trace_id": trace_id,
        "pipeline_steps": _compute_pipeline_steps(audit_rows, len(meter_rows)),
        "audit_entries": [
            AuditOut.model_validate(row, from_attributes=True).model_dump(mode="json")
            for row in audit_rows
        ],
        "meter_events": [
            {
                "id": row.id,
                "partner_id": row.partner_id,
                "channel": row.channel,
                "service": row.service,
                "action": row.action,
                "fee_lkr": row.fee_lkr,
                "ref_id": row.ref_id,
                "created_at": row.created_at.isoformat(),
            }
            for row in meter_rows
        ],
        "bookings": [
            BookingOut.model_validate(row, from_attributes=True).model_dump(mode="json")
            for row in booking_rows
        ],
        "webhook_deliveries": [
            {
                "id": row.id,
                "partner_id": row.partner_id,
                "event_type": row.event_type,
                "status": row.status,
                "status_code": row.status_code,
                "attempt": row.attempt,
                "delivered_at": row.delivered_at.isoformat(),
            }
            for row in webhook_rows
        ],
    }


@router.get("/audit/export")
async def audit_export(
    session: Session,
    limit: int = 200,
    refused_only: bool = False,
    actor_id: str | None = None,
    actor_ids: str | None = None,
) -> dict[str, Any]:
    query = select(AuditEntry).order_by(AuditEntry.seq.asc()).limit(min(limit, 500))
    if actor_id:
        query = query.where(AuditEntry.actor_id == actor_id)
    if actor_ids is not None:
        query = query.where(AuditEntry.actor_id.in_(actor_ids.split(",")))
    if refused_only:
        query = query.where(AuditEntry.outcome.like("refused:%"))
    rows = list(await session.scalars(query))
    report = await verify_audit(session)
    entries = []
    for row in rows:
        item = entry_dict(row)
        item["ts"] = row.ts.isoformat()
        entries.append(item)
    bundle = {
        "generated_at": datetime.now(UTC).isoformat(),
        "count": len(entries),
        "chain_report": report.model_dump(mode="json"),
        "entries": entries,
    }
    signature = detached_signature(canonical_body(bundle))
    gateway_url = get_settings().public_gateway_url.rstrip("/")
    return {
        "bundle": bundle,
        "signature": signature,
        "jwks_url": f"{gateway_url}/.well-known/jwks.json",
    }
