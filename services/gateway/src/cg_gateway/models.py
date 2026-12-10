from datetime import UTC, date, datetime
from typing import Any

from cg_common.outbox import OutboxMixin, ProcessedEventMixin
from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "gw"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    __table_args__ = {"schema": SCHEMA}
    type_annotation_map = {dict[str, Any]: JSON, list[str]: JSON, list[dict[str, Any]]: JSON}


class Partner(Base):
    __tablename__ = "partners"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    wso2_client_id: Mapped[str | None] = mapped_column(String(80), default=None)
    agent_card_url: Mapped[str | None] = mapped_column(Text, default=None)
    webhook_url: Mapped[str | None] = mapped_column(Text, default=None)
    webhook_events: Mapped[list[str]] = mapped_column(default=list)
    scopes: Mapped[list[str]] = mapped_column(default=list)
    rate_limit_per_min: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_by: Mapped[str | None] = mapped_column(String(40), default=None)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class PartnerApplication(Base):
    __tablename__ = "partner_applications"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_name: Mapped[str] = mapped_column(String(120))
    requested_scopes: Mapped[list[str]] = mapped_column(default=list)
    contact: Mapped[str] = mapped_column(String(160))
    purpose: Mapped[str] = mapped_column(Text, default="")
    agent_card_url: Mapped[str | None] = mapped_column(Text, default=None)
    ai_summary: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    partner_id: Mapped[str | None] = mapped_column(String(40), default=None)
    decided_by: Mapped[str | None] = mapped_column(String(40), default=None)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    decision_note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsentRequest(Base):
    __tablename__ = "consent_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    user_ref: Mapped[str | None] = mapped_column(String(48), default=None)
    purpose: Mapped[str] = mapped_column(Text)
    items: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    travellers_enc: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(40), index=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    user_ref: Mapped[str] = mapped_column(String(48), index=True)
    scopes: Mapped[list[str]] = mapped_column(default=list)
    purpose: Mapped[str] = mapped_column(Text)
    limits: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    used: Mapped[dict[str, Any]] = mapped_column(default=dict)
    travellers_enc: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    revoked_reason: Mapped[str | None] = mapped_column(String(40), default=None)


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    service: Mapped[str] = mapped_column(String(16))
    sandbox_ref: Mapped[str] = mapped_column(String(40), index=True)
    target: Mapped[str] = mapped_column(String(60))
    service_date: Mapped[date] = mapped_column(Date)
    partner_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)
    channel: Mapped[str] = mapped_column(String(16))
    user_ref: Mapped[str] = mapped_column(String(48), index=True)
    traveller_refs: Mapped[list[str]] = mapped_column(default=list)
    units: Mapped[int] = mapped_column(Integer, default=1)
    consent_id: Mapped[str | None] = mapped_column(String(40), default=None)
    # The officer who made a citizen booking for them at a counter (Assist a citizen).
    assisted_by: Mapped[str | None] = mapped_column(String(40), default=None)
    status: Mapped[str] = mapped_column(String(16), default="booked")
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MeterEvent(Base):
    __tablename__ = "meter_events"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_id: Mapped[str | None] = mapped_column(String(40), default=None, index=True)
    channel: Mapped[str] = mapped_column(String(16))
    service: Mapped[str] = mapped_column(String(16))
    action: Mapped[str] = mapped_column(String(60))
    fee_lkr: Mapped[int] = mapped_column(Integer, default=0)
    ref_id: Mapped[str | None] = mapped_column(String(48), default=None)
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEntry(Base):
    __tablename__ = "audit_log"
    seq: Mapped[int] = mapped_column(BigInteger(), primary_key=True)
    id: Mapped[str] = mapped_column(String(40), unique=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_type: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[str] = mapped_column(String(80))
    on_behalf_of: Mapped[str | None] = mapped_column(String(48), default=None, index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    resource: Mapped[str] = mapped_column(String(120))
    outcome: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)
    prev_hash: Mapped[str] = mapped_column(String(64))
    row_hash: Mapped[str] = mapped_column(String(64))


class A2ARoute(Base):
    __tablename__ = "a2a_routes"
    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    consent_id: Mapped[str | None] = mapped_column(String(40), default=None)
    skill: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(24))
    status_message: Mapped[str | None] = mapped_column(Text, default=None)
    push_url: Mapped[str | None] = mapped_column(Text, default=None)
    billed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40))
    response: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PartnerCredential(Base):
    __tablename__ = "partner_credentials"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(80))
    environment: Mapped[str] = mapped_column(String(16), default="production")
    client_id: Mapped[str] = mapped_column(String(80), unique=True)
    secret_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    previous_secret_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    previous_valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    scopes: Mapped[list[str]] = mapped_column(default=list)
    ip_allowlist: Mapped[list[str]] = mapped_column(default=list)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_by: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status_code: Mapped[int | None] = mapped_column(Integer, default=None)
    status: Mapped[str] = mapped_column(String(16), default="delivered")
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    max_attempts: Mapped[int] = mapped_column(Integer, default=4)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    last_error: Mapped[str | None] = mapped_column(Text, default=None)
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)


class PartnerUser(Base):
    __tablename__ = "partner_users"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    email: Mapped[str] = mapped_column(String(160), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(16))
    wso2_user_id: Mapped[str | None] = mapped_column(String(80), default=None)


class ServiceEntry(Base):
    __tablename__ = "service_catalogue"
    service_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    owner_department: Mapped[str] = mapped_column(String(20))
    exposure: Mapped[str] = mapped_column(String(8))
    scopes: Mapped[list[str]] = mapped_column(default=list)
    human_decision_rule: Mapped[str] = mapped_column(Text)
    fee_note: Mapped[str] = mapped_column(String(60))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    disabled_reason: Mapped[str | None] = mapped_column(Text, default=None)
    updated_by: Mapped[str | None] = mapped_column(String(40), default=None)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PolicyValue(Base):
    __tablename__ = "policy_values"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxEvent(OutboxMixin, Base):
    """Events waiting to be published to Redis Streams (`cg_common.outbox`)."""

    __tablename__ = "outbox"


class ProcessedEvent(ProcessedEventMixin, Base):
    """Stream events this service has handled, so a repeat is skipped (`cg_common.streams`)."""

    __tablename__ = "processed_events"
