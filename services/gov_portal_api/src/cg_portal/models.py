from datetime import UTC, date, datetime
from typing import Any

from cg_common.outbox import OutboxMixin, ProcessedEventMixin
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "portal"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    __table_args__ = {"schema": SCHEMA}
    type_annotation_map = {dict[str, Any]: JSON, list[dict[str, Any]]: JSON}


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))


class Office(Base):
    __tablename__ = "offices"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    department_id: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(80))


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True)
    department_id: Mapped[str] = mapped_column(String(20))
    office_id: Mapped[str] = mapped_column(String(40))
    role: Mapped[str] = mapped_column(String(32))
    wso2_user_id: Mapped[str | None] = mapped_column(String(80), default=None)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="invited")
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Role(Base):
    __tablename__ = "roles"
    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    label: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    permission: Mapped[str] = mapped_column(String(40), primary_key=True)
    scope_rule: Mapped[str] = mapped_column(String(20))
    qualifier: Mapped[str | None] = mapped_column(String(20), default=None)


class StateChange(Base):
    __tablename__ = "state_changes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    officer_id: Mapped[str] = mapped_column(String(40))
    raw_text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(4))
    parsed: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    # draft, replaced (a later message in the conversation redrafted it), confirmed, cancelled,
    # answered (the assistant replied without drafting anything).
    status: Mapped[str] = mapped_column(String(16), default="draft")
    # Messages of one field-update conversation share this ID: the first message's ID.
    conversation_id: Mapped[str | None] = mapped_column(String(40), index=True, default=None)
    result: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Suggestion(Base):
    __tablename__ = "suggestions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    type: Mapped[str] = mapped_column(String(24))
    target: Mapped[str] = mapped_column(String(60), unique=True)
    evidence: Mapped[dict[str, Any]] = mapped_column(default=dict)
    ai_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="open")
    decided_by: Mapped[str | None] = mapped_column(String(40), default=None)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PolicyValue(Base):
    __tablename__ = "policy_values"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    effective_from: Mapped[date] = mapped_column(Date)
    set_by_change_id: Mapped[str | None] = mapped_column(String(40), default=None)


class PolicyChange(Base):
    __tablename__ = "policy_changes"
    __table_args__ = (
        CheckConstraint(
            "decided_by IS NULL OR decided_by <> proposed_by", name="ck_policy_two_person"
        ),
        {"schema": SCHEMA},
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    key: Mapped[str] = mapped_column(String(60))
    old_value: Mapped[dict[str, Any]] = mapped_column(default=dict)
    new_value: Mapped[dict[str, Any]] = mapped_column(default=dict)
    effective_from: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    proposed_by: Mapped[str] = mapped_column(String(40))
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    applied: Mapped[bool] = mapped_column(Boolean, default=False)
    decided_by: Mapped[str | None] = mapped_column(String(40), default=None)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class TaskDone(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(8), default="done")
    done_by: Mapped[str] = mapped_column(String(40))
    done_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CitizenSession(Base):
    __tablename__ = "citizen_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_ref: Mapped[str] = mapped_column(String(40), index=True)
    language: Mapped[str] = mapped_column(String(4), default="en")
    sealed_vault: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    summarized_up_to_id: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CitizenPendingAction(Base):
    __tablename__ = "citizen_pending_actions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    user_ref: Mapped[str] = mapped_column(String(40), index=True)
    tool: Mapped[str] = mapped_column(String(60))
    sealed_args: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CitizenMessage(Base):
    __tablename__ = "citizen_messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    tool_trace: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CitizenMemory(Base):
    __tablename__ = "citizen_memories"
    user_ref: Mapped[str] = mapped_column(String(40), primary_key=True)
    preferred_language: Mapped[str] = mapped_column(String(4), default="en")
    companion_aliases: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    trip_facts: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CitizenTask(Base):
    """A citizen request that waits on someone: a group safari permit or a closure refund.

    The record the assistant and the "My requests" list read, kept current by the events the
    gateway sends when an officer acts (`cg_portal.citizen_ai.requests`)."""

    __tablename__ = "citizen_tasks"
    __table_args__ = (UniqueConstraint("kind", "external_ref"), {"schema": SCHEMA})
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_ref: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    external_ref: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)
    state: Mapped[str] = mapped_column(String(24))
    waiting_on: Mapped[str] = mapped_column(String(12))
    status_message: Mapped[str] = mapped_column(Text, default="")
    origin_session_id: Mapped[str | None] = mapped_column(String(64), default=None, index=True)
    language: Mapped[str] = mapped_column(String(4), default="en")
    unread: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CitizenNotification(Base):
    """A message sent to a citizen by email or SMS: the inbox the mock providers write to, and
    the record of what was sent (`cg_portal.citizen_ai.notifications`). One row per channel;
    `event_id` and `channel` together are unique, so a redelivered request sends nothing twice."""

    __tablename__ = "citizen_notifications"
    __table_args__ = (UniqueConstraint("event_id", "channel"), {"schema": SCHEMA})
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(40))
    user_ref: Mapped[str] = mapped_column(String(40), index=True)
    channel: Mapped[str] = mapped_column(String(8))
    provider: Mapped[str] = mapped_column(String(24))
    recipient_label: Mapped[str] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(String(40))
    ref_id: Mapped[str | None] = mapped_column(String(64), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StaffNotification(Base):
    """An officer's inbox: a case that now waits on them (`cg_portal.officers`). Each one is
    also emailed; the mock records the address it went to."""

    __tablename__ = "staff_notifications"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    staff_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    case_id: Mapped[str | None] = mapped_column(String(40), default=None)
    emailed_to: Mapped[str | None] = mapped_column(String(160), default=None)
    unread: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxEvent(OutboxMixin, Base):
    """Events waiting to be published to Redis Streams (`cg_common.outbox`)."""

    __tablename__ = "outbox"


class ProcessedEvent(ProcessedEventMixin, Base):
    """Stream events this service has handled, so a repeat is skipped (`cg_common.streams`)."""

    __tablename__ = "processed_events"


class AssistedSession(Base):
    """Counter-desk session where an officer assists a citizen in person."""

    __tablename__ = "assisted_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    staff_id: Mapped[str] = mapped_column(String(40), index=True)
    citizen_nic_sealed: Mapped[str] = mapped_column(Text)
    citizen_user_ref: Mapped[str] = mapped_column(String(40), index=True)
    citizen_name: Mapped[str] = mapped_column(String(120))
    verification_method: Mapped[str] = mapped_column(String(16))
    otp_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    otp_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0)
    in_person_reason: Mapped[str | None] = mapped_column(Text, default=None)
    flagged_for_review: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="pending_otp")
    chat_session_id: Mapped[str | None] = mapped_column(String(64), default=None)
    receipts: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class ImpactCounter(Base):
    """Cumulative impact counters preserved when retention deletes aged rows."""

    __tablename__ = "impact_counters"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
