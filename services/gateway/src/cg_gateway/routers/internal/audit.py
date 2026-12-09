from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from cg_common.audit import ChainReport
from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import EVENTS_CHANNEL, publish_event
from cg_common.signing import canonical_body, detached_signature
from cg_common.web import ActingCitizen, ActingOfficer
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from cg_gateway import periods
from cg_gateway.audit_log import append_audit, entry_dict, verify_audit
from cg_gateway.db import Session
from cg_gateway.models import AuditEntry, Consent
from cg_gateway.repositories import AuditRepository

router = APIRouter()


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


class AuditAppendIn(BaseModel):
    actor_type: str
    actor_id: str
    on_behalf_of: str | None = None
    action: str
    resource: str
    outcome: str = "allowed"
    details: dict[str, Any] = Field(default_factory=dict)


@router.post("/audit", response_model=AuditOut, status_code=201)
async def audit_append(body: AuditAppendIn, session: Session) -> AuditOut:
    row = await append_audit(
        session,
        actor_type=body.actor_type,
        actor_id=body.actor_id,
        on_behalf_of=body.on_behalf_of,
        action=body.action,
        resource=body.resource,
        outcome=body.outcome,
        details=body.details,
    )
    return AuditOut.model_validate(row, from_attributes=True)


@router.get("/audit", response_model=list[AuditOut])
async def audit_list(
    session: Session,
    limit: int = 50,
    on_behalf_of: str | None = None,
    actor_id: str | None = None,
    actor_ids: str | None = None,
    refused_only: bool = False,
    before_seq: int | None = None,
    actor_types: str | None = None,
    exclude_actions: str | None = None,
) -> list[AuditOut]:
    rows = await AuditRepository(session).list_entries(
        limit=limit,
        on_behalf_of=on_behalf_of,
        actor_id=actor_id,
        actor_ids=actor_ids,
        refused_only=refused_only,
        before_seq=before_seq,
        actor_types=actor_types.split(",") if actor_types else None,
        exclude_actions=exclude_actions.split(",") if exclude_actions else None,
    )
    return [AuditOut.model_validate(row, from_attributes=True) for row in rows]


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
        "today": periods.today_start(),
        "week": periods.today_start() - timedelta(days=6),
        "month": periods.month_start(),
    }[period]
    repo = AuditRepository(session)
    events = await repo.list_meter_events_since(since)
    refused = await repo.count_entries(since=since, refused_only=True)
    entries = await repo.count_entries()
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
        hours[created.astimezone(periods.COLOMBO).hour][channel] += 1
    return Metrics(
        revenue_lkr=sum(event.fee_lkr for event in events),
        partner_calls=sum(1 for event in events if event.channel == "partner"),
        citizen_requests=sum(1 for event in events if event.channel == "citizen"),
        refused_calls=refused or 0,
        revenue_by_service=by_service,
        traffic_by_hour=[hours[hour] for hour in range(24)],
        audit_entries=entries or 0,
    )


@router.get("/impact")
async def impact_counts(session: Session) -> dict[str, int]:
    """Counts of online rebooks and permit reschedules recorded in the gateway audit log."""
    rows = await session.execute(
        select(AuditEntry.action, func.count())
        .where(
            AuditEntry.outcome == "allowed",
            AuditEntry.action.in_(("railways.rebook_booking", "wildlife.reschedule_permit")),
        )
        .group_by(AuditEntry.action)
    )
    counts = {action: int(total) for action, total in rows}
    return {
        "rebooks": counts.get("railways.rebook_booking", 0),
        "reschedules": counts.get("wildlife.reschedule_permit", 0),
    }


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
    rows = await AuditRepository(session).list_consents_with_partner(limit=limit, user_ref=user_ref)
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
        for consent, name in rows
    ]


@router.post("/consents/{consent_id}/withdraw", response_model=ConsentLogOut)
async def withdraw_consent(
    consent_id: str, citizen: ActingCitizen, session: Session
) -> ConsentLogOut:
    owner = citizen.user_ref
    repo = AuditRepository(session)
    consent = await repo.get_consent(consent_id)
    if consent is None or consent.user_ref != owner:
        raise CGError("NOT_FOUND", "Consent not found")
    if consent.revoked_at is None:
        consent.revoked_at = datetime.now(UTC)
        consent.revoked_reason = "withdrawn"
        await session.commit()
        await append_audit(
            session,
            actor_type="user",
            actor_id=owner,
            on_behalf_of=owner,
            action="consent.withdrawn",
            resource=consent_id,
            outcome="allowed",
        )
    return next(row for row in await consent_log(session, 200, owner) if row.id == consent_id)


@router.post("/consents/withdraw-all")
async def withdraw_all_consents(citizen: ActingCitizen, session: Session) -> dict[str, Any]:
    owner = citizen.user_ref
    repo = AuditRepository(session)
    active = await repo.list_active_user_consents(owner)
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
            actor_id=owner,
            on_behalf_of=owner,
            action="consent.withdrawn_all",
            resource=owner,
            outcome="allowed",
            details={"count": len(consent_ids), "consent_ids": consent_ids},
        )
        await publish_event(
            "consent.withdrawn_all",
            {"user_ref": owner, "count": len(consent_ids)},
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
    rows = await AuditRepository(session).list_bookings(user_ref=user_ref, limit=limit)
    return [BookingOut.model_validate(row, from_attributes=True) for row in rows]


@router.get("/events")
async def recent_events(after: int = 0, type: str | None = None) -> list[dict[str, Any]]:
    events = await get_cache().recent(EVENTS_CHANNEL, after)
    return [event for event in events if type is None or event["type"] == type]


class StaffActionIn(BaseModel):
    action: str
    resource: str
    details: dict[str, Any] = Field(default_factory=dict)


@router.post("/audit", status_code=201)
async def record_staff_action(
    body: StaffActionIn, officer: ActingOfficer, session: Session
) -> dict[str, Any]:
    entry = await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action=body.action,
        resource=body.resource,
        outcome="allowed",
        details={**body.details, "role": officer.role},
    )
    return {"seq": entry.seq, "id": entry.id}


PIPELINE_STEPS = (
    "authenticate",
    "partner_status",
    "credential",
    "service_enabled",
    "scope",
    "idempotency",
    "consent",
    "rate_limit",
    "identity_limit",
    "quota",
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
    repo = AuditRepository(session)
    audit_rows = await repo.list_audit_by_trace(trace_id)
    if not audit_rows:
        raise CGError("NOT_FOUND", "Trace not found")
    meter_rows = await repo.list_meter_by_trace(trace_id)
    booking_rows = await repo.list_bookings_by_trace(trace_id)
    webhook_rows = await repo.list_webhooks_by_trace(trace_id)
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
    rows = await AuditRepository(session).list_entries(
        limit=limit,
        ascending=True,
        actor_id=actor_id,
        actor_ids=actor_ids,
        refused_only=refused_only,
    )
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
