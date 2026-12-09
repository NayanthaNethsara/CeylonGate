from datetime import UTC, datetime
from typing import Any

from a2a.server.models import TaskMixin
from cg_common.outbox import OutboxMixin, ProcessedEventMixin
from sqlalchemy import JSON, Boolean, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "sov"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    __table_args__ = {"schema": SCHEMA}
    type_annotation_map = {dict[str, Any]: JSON, list[dict[str, Any]]: JSON}


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    a2a_task_id: Mapped[str] = mapped_column(String(64), unique=True)
    context_id: Mapped[str] = mapped_column(String(64))
    partner_id: Mapped[str] = mapped_column(String(40), index=True)
    partner_name: Mapped[str] = mapped_column(String(120), default="")
    consent_id: Mapped[str | None] = mapped_column(String(40), default=None)
    skill: Mapped[str] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(String(24), index=True)
    request: Mapped[dict[str, Any]] = mapped_column(default=dict)
    travellers: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    flags: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    brief: Mapped[dict[str, Any]] = mapped_column(default=dict)
    recommendation: Mapped[str | None] = mapped_column(String(16), default=None)
    decision: Mapped[str | None] = mapped_column(String(16), default=None)
    decided_by: Mapped[str | None] = mapped_column(String(40), default=None)
    decision_note: Mapped[str | None] = mapped_column(Text, default=None)
    override: Mapped[bool | None] = mapped_column(Boolean, default=None)
    officer_question: Mapped[str | None] = mapped_column(Text, default=None)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CaseEvent(Base):
    __tablename__ = "case_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(40), index=True)
    from_state: Mapped[str | None] = mapped_column(String(24), default=None)
    to_state: Mapped[str] = mapped_column(String(24))
    actor: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(Text)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    trace_id: Mapped[str | None] = mapped_column(String(32), default=None)


class PendingQuery(Base):
    __tablename__ = "pending_queries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(40), index=True)
    query_type: Mapped[str] = mapped_column(String(40))
    fields: Mapped[dict[str, Any]] = mapped_column(default=dict)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    answer: Mapped[dict[str, Any]] = mapped_column(default=dict)


class RuleValue(Base):
    __tablename__ = "rule_values"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(default=dict)


class A2ATask(TaskMixin, Base):
    """The A2A SDK's task table, owned by our migrations so it lives in the sov schema."""

    __tablename__ = "tasks"
    __table_args__ = (
        Index("idx_tasks_owner_last_updated", "owner", "last_updated"),
        {"schema": SCHEMA},
    )


class OutboxEvent(OutboxMixin, Base):
    """Events waiting to be published to Redis Streams (`cg_common.outbox`)."""

    __tablename__ = "outbox"


class ProcessedEvent(ProcessedEventMixin, Base):
    """Stream events this service has handled, so a repeat is skipped (`cg_common.streams`)."""

    __tablename__ = "processed_events"
