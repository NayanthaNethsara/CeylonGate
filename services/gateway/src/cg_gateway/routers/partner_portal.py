from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.ids import new_id
from cg_common.signing import canonical_body, detached_signature
from cg_common.telemetry import current_trace_id
from cg_common.web import CurrentPrincipal
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from cg_gateway.audit_log import append_audit
from cg_gateway.crypto import new_secret, secret_hash
from cg_gateway.db import Session
from cg_gateway.models import (
    A2ARoute,
    AuditEntry,
    Booking,
    MeterEvent,
    Partner,
    PartnerApplication,
    PartnerCredential,
    PartnerUser,
    ServiceEntry,
    WebhookDelivery,
)

router = APIRouter(tags=["partners"])

KEY_MANAGERS = {"owner", "developer"}
BILLING_VIEWERS = {"owner", "finance"}


class ApplicationIn(BaseModel):
    partner_name: str = Field(min_length=2, max_length=120)
    contact: str
    requested_scopes: list[str] = Field(min_length=1)
    purpose: str
    agent_card_url: str | None = None


class ApplicationOut(BaseModel):
    id: str
    status: str


@router.post("/partners/applications", response_model=ApplicationOut, status_code=201)
async def apply(body: ApplicationIn, session: Session) -> ApplicationOut:
    application = PartnerApplication(id=new_id("app"), **body.model_dump())
    session.add(application)
    await session.commit()
    await publish_event("partner.applied", {"application_id": application.id})
    return ApplicationOut(id=application.id, status=application.status)


async def _portal_user(session: Session, principal: Any) -> tuple[PartnerUser, Partner]:
    if principal.kind != "user":
        raise CGError("FORBIDDEN", "Sign in with your partner portal account")
    principal.require_app(get_settings().wso2_ceylongate_client_id)
    if not principal.email or not principal.email_verified:
        raise CGError("FORBIDDEN", "Sign in with your verified partner portal account")
    user = await session.scalar(select(PartnerUser).where(PartnerUser.email == principal.email))
    if user is None:
        raise CGError("FORBIDDEN", "This account is not a partner portal user")
    partner = await session.get(Partner, user.partner_id)
    assert partner is not None
    return user, partner


def _month_start() -> datetime:
    now = datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class PartnerMe(BaseModel):
    partner_id: str
    partner_name: str
    status: str
    scopes: list[str]
    user_name: str
    role: str


@router.get("/partner/me", response_model=PartnerMe)
async def me(principal: CurrentPrincipal, session: Session) -> PartnerMe:
    user, partner = await _portal_user(session, principal)
    return PartnerMe(
        partner_id=partner.id,
        partner_name=partner.name,
        status=partner.status,
        scopes=partner.scopes,
        user_name=user.name,
        role=user.role,
    )


class Usage(BaseModel):
    bookings: int
    tasks_completed: int
    tasks_open: int
    fees_lkr: int


@router.get("/partner/usage", response_model=Usage)
async def usage(principal: CurrentPrincipal, session: Session) -> Usage:
    _, partner = await _portal_user(session, principal)
    since = _month_start()
    bookings = await session.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.partner_id == partner.id, Booking.created_at >= since)
    )
    completed = await session.scalar(
        select(func.count())
        .select_from(A2ARoute)
        .where(A2ARoute.partner_id == partner.id, A2ARoute.status.in_(["completed", "rejected"]))
    )
    open_tasks = await session.scalar(
        select(func.count())
        .select_from(A2ARoute)
        .where(
            A2ARoute.partner_id == partner.id,
            A2ARoute.status.not_in(["completed", "rejected"]),
        )
    )
    fees = await session.scalar(
        select(func.coalesce(func.sum(MeterEvent.fee_lkr), 0)).where(
            MeterEvent.partner_id == partner.id, MeterEvent.created_at >= since
        )
    )
    return Usage(
        bookings=bookings or 0,
        tasks_completed=completed or 0,
        tasks_open=open_tasks or 0,
        fees_lkr=fees or 0,
    )


class BillingLine(BaseModel):
    action: str
    count: int
    unit_fee_lkr: int
    total_lkr: int


@router.get("/partner/billing", response_model=list[BillingLine])
async def billing(principal: CurrentPrincipal, session: Session) -> list[BillingLine]:
    user, partner = await _portal_user(session, principal)
    _require_role(user, BILLING_VIEWERS, "see billing")
    rows = await session.execute(
        select(
            MeterEvent.action,
            func.count(),
            func.max(MeterEvent.fee_lkr),
            func.sum(MeterEvent.fee_lkr),
        )
        .where(MeterEvent.partner_id == partner.id, MeterEvent.created_at >= _month_start())
        .group_by(MeterEvent.action)
    )
    return [
        BillingLine(action=action, count=count, unit_fee_lkr=unit or 0, total_lkr=total or 0)
        for action, count, unit, total in rows.all()
    ]


class TaskOut(BaseModel):
    task_id: str
    skill: str
    status: str
    status_message: str | None
    created_at: datetime
    completed_at: datetime | None


@router.get("/partner/tasks", response_model=list[TaskOut])
async def tasks(principal: CurrentPrincipal, session: Session) -> list[TaskOut]:
    _, partner = await _portal_user(session, principal)
    rows = await session.scalars(
        select(A2ARoute)
        .where(A2ARoute.partner_id == partner.id)
        .order_by(A2ARoute.created_at.desc())
    )
    return [TaskOut.model_validate(row, from_attributes=True) for row in rows]


class ServiceOut(BaseModel):
    service_id: str
    name: str
    exposure: str
    scopes: list[str]
    fee_note: str
    enabled: bool


@router.get("/partner/services", response_model=list[ServiceOut])
async def services(principal: CurrentPrincipal, session: Session) -> list[ServiceOut]:
    _, partner = await _portal_user(session, principal)
    rows = await session.scalars(select(ServiceEntry))
    return [
        ServiceOut.model_validate(row, from_attributes=True)
        for row in rows
        if set(row.scopes) & set(partner.scopes)
    ]


class CredentialOut(BaseModel):
    id: str
    name: str
    client_id: str
    environment: str
    scopes: list[str]
    ip_allowlist: list[str]
    expires_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class CredentialIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    scopes: list[str] = Field(min_length=1)
    environment: Literal["sandbox", "production"] = "production"
    expires_in_days: Literal[30, 90, 180] = 90
    ip_allowlist: list[str] = Field(default_factory=list)


class CredentialSecret(BaseModel):
    credential: CredentialOut
    client_secret: str


def _require_role(user: PartnerUser, roles: set[str], action: str) -> None:
    if user.role not in roles:
        raise CGError("FORBIDDEN", f"Your partner portal role cannot {action}")


def _require_key_manager(user: PartnerUser, *, allow_wso2: bool = False) -> None:
    _require_role(user, KEY_MANAGERS, "manage agent keys")
    if not allow_wso2 and get_settings().auth_provider != "local":
        raise CGError(
            "FORBIDDEN",
            "Agent credentials are managed in the identity server when AUTH_PROVIDER=wso2; "
            "you can still revoke keys here.",
        )


@router.get("/partner/credentials", response_model=list[CredentialOut])
async def list_credentials(principal: CurrentPrincipal, session: Session) -> list[CredentialOut]:
    _, partner = await _portal_user(session, principal)
    rows = await session.scalars(
        select(PartnerCredential)
        .where(PartnerCredential.partner_id == partner.id)
        .order_by(PartnerCredential.created_at)
    )
    return [CredentialOut.model_validate(row, from_attributes=True) for row in rows]


async def _audit_key(
    session: Session, user: PartnerUser, action: str, key: PartnerCredential
) -> None:
    await append_audit(
        session,
        actor_type="partner_user",
        actor_id=user.id,
        action=action,
        resource=key.client_id,
        outcome="allowed",
        details={"partner_id": key.partner_id, "environment": key.environment},
    )


@router.post("/partner/credentials", response_model=CredentialSecret, status_code=201)
async def create_credential(
    body: CredentialIn, principal: CurrentPrincipal, session: Session
) -> CredentialSecret:
    user, partner = await _portal_user(session, principal)
    _require_key_manager(user)
    extra = set(body.scopes) - set(partner.scopes)
    if extra:
        raise CGError("SCOPE_MISSING", f"Not granted to this partner: {', '.join(sorted(extra))}")
    secret = new_secret()
    slug = "".join(ch if ch.isalnum() else "_" for ch in body.name.lower()).strip("_")
    key = PartnerCredential(
        id=new_id("key"),
        partner_id=partner.id,
        name=body.name,
        environment=body.environment,
        client_id=f"cl_{partner.id[4:]}_{slug}_{new_id('k')[-4:]}",
        secret_hash=secret_hash(secret),
        scopes=sorted(body.scopes),
        ip_allowlist=body.ip_allowlist,
        expires_at=datetime.now(UTC) + timedelta(days=body.expires_in_days),
        created_by=user.id,
    )
    session.add(key)
    await session.commit()
    await _audit_key(session, user, "credential.created", key)
    await publish_event(
        "credential.created", {"partner_id": partner.id, "client_id": key.client_id}
    )
    return CredentialSecret(
        credential=CredentialOut.model_validate(key, from_attributes=True), client_secret=secret
    )


async def _own_key(session: Session, partner: Partner, key_id: str) -> PartnerCredential:
    key = await session.get(PartnerCredential, key_id)
    if key is None or key.partner_id != partner.id:
        raise CGError("NOT_FOUND", "Agent key not found")
    return key


@router.post("/partner/credentials/{key_id}/rotate", response_model=CredentialSecret)
async def rotate_credential(
    key_id: str, principal: CurrentPrincipal, session: Session
) -> CredentialSecret:
    user, partner = await _portal_user(session, principal)
    _require_key_manager(user)
    key = await _own_key(session, partner, key_id)
    if key.revoked_at is not None:
        raise CGError("KEY_REVOKED", "A revoked key cannot be rotated")
    secret = new_secret()
    key.previous_secret_hash = key.secret_hash
    key.previous_valid_until = datetime.now(UTC) + timedelta(hours=24)
    key.secret_hash = secret_hash(secret)
    await session.commit()
    await _audit_key(session, user, "credential.rotated", key)
    return CredentialSecret(
        credential=CredentialOut.model_validate(key, from_attributes=True), client_secret=secret
    )


@router.post("/partner/credentials/{key_id}/revoke", response_model=CredentialOut)
async def revoke_credential(
    key_id: str, principal: CurrentPrincipal, session: Session
) -> CredentialOut:
    user, partner = await _portal_user(session, principal)
    _require_key_manager(user, allow_wso2=True)
    key = await _own_key(session, partner, key_id)
    key.revoked_at = datetime.now(UTC)
    await session.commit()
    await _audit_key(session, user, "credential.revoked", key)
    await publish_event(
        "credential.revoked", {"partner_id": partner.id, "client_id": key.client_id}
    )
    return CredentialOut.model_validate(key, from_attributes=True)


class WebhookOut(BaseModel):
    webhook_url: str | None
    events: list[str]
    agent_card_url: str | None
    jwks_url: str


class WebhookIn(BaseModel):
    webhook_url: str
    events: list[str]


def _webhook_out(partner: Partner) -> WebhookOut:
    return WebhookOut(
        webhook_url=partner.webhook_url,
        events=partner.webhook_events,
        agent_card_url=partner.agent_card_url,
        jwks_url=f"{get_settings().public_gateway_url}/.well-known/jwks.json",
    )


@router.get("/partner/webhook", response_model=WebhookOut)
async def read_webhook(principal: CurrentPrincipal, session: Session) -> WebhookOut:
    _, partner = await _portal_user(session, principal)
    return _webhook_out(partner)


@router.put("/partner/webhook", response_model=WebhookOut)
async def update_webhook(
    body: WebhookIn, principal: CurrentPrincipal, session: Session
) -> WebhookOut:
    user, partner = await _portal_user(session, principal)
    _require_role(user, KEY_MANAGERS, "change the webhook")
    registered = urlsplit(partner.agent_card_url or "")
    wanted = urlsplit(body.webhook_url)
    if not registered.netloc or (wanted.scheme, wanted.netloc) != (
        registered.scheme,
        registered.netloc,
    ):
        raise CGError(
            "VALIDATION_ERROR",
            "The webhook must be on the host registered for your agent at onboarding",
        )
    partner.webhook_url = body.webhook_url
    partner.webhook_events = body.events
    await session.commit()
    return _webhook_out(partner)


async def deliver_signed(
    session: Session, partner: Partner, event_type: str, payload: dict[str, Any]
) -> WebhookDelivery:
    body = canonical_body(
        {"type": event_type, "data": payload, "ts": datetime.now(UTC).isoformat()}
    )
    status_code: int | None = None
    if partner.webhook_url:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.post(
                    partner.webhook_url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-CG-Signature": detached_signature(body),
                    },
                )
                status_code = response.status_code
        except httpx.HTTPError:
            status_code = None
    delivery = WebhookDelivery(
        id=new_id("whd"),
        partner_id=partner.id,
        event_type=event_type,
        status_code=status_code,
        trace_id=current_trace_id(),
    )
    session.add(delivery)
    await session.commit()
    return delivery


class DeliveryOut(BaseModel):
    id: str
    event_type: str
    status_code: int | None
    delivered_at: datetime


@router.post("/partner/webhook/test", response_model=DeliveryOut)
async def test_webhook(principal: CurrentPrincipal, session: Session) -> DeliveryOut:
    user, partner = await _portal_user(session, principal)
    _require_role(user, KEY_MANAGERS, "send test events")
    delivery = await deliver_signed(session, partner, "test.event", {"partner_id": partner.id})
    return DeliveryOut.model_validate(delivery, from_attributes=True)


@router.get("/partner/webhook/deliveries", response_model=list[DeliveryOut])
async def deliveries(principal: CurrentPrincipal, session: Session) -> list[DeliveryOut]:
    user, partner = await _portal_user(session, principal)
    _require_role(user, KEY_MANAGERS, "see webhook deliveries")
    rows = await session.scalars(
        select(WebhookDelivery)
        .where(WebhookDelivery.partner_id == partner.id)
        .order_by(WebhookDelivery.delivered_at.desc())
        .limit(20)
    )
    return [DeliveryOut.model_validate(row, from_attributes=True) for row in rows]


class ActivityOut(BaseModel):
    ts: datetime
    action: str
    resource: str


@router.get("/partner/activity", response_model=list[ActivityOut])
async def activity(principal: CurrentPrincipal, session: Session) -> list[ActivityOut]:
    _, partner = await _portal_user(session, principal)
    user_ids = list(
        await session.scalars(select(PartnerUser.id).where(PartnerUser.partner_id == partner.id))
    )
    rows = await session.scalars(
        select(AuditEntry)
        .where(AuditEntry.actor_id.in_(user_ids), AuditEntry.action.like("credential.%"))
        .order_by(AuditEntry.seq.desc())
        .limit(20)
    )
    return [ActivityOut(ts=row.ts, action=row.action, resource=row.resource) for row in rows]
