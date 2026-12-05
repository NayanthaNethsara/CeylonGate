"""baseline

Revision ID: 0001
Revises:
Create Date: 2026-12-05 18:00:39.475427
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "case_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.String(length=40), nullable=False),
        sa.Column("from_state", sa.String(length=24), nullable=True),
        sa.Column("to_state", sa.String(length=24), nullable=False),
        sa.Column("actor", sa.String(length=40), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="sov",
    )
    op.create_index(
        op.f("ix_sov_case_events_case_id"), "case_events", ["case_id"], unique=False, schema="sov"
    )
    op.create_table(
        "cases",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("a2a_task_id", sa.String(length=64), nullable=False),
        sa.Column("context_id", sa.String(length=64), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("partner_name", sa.String(length=120), nullable=False),
        sa.Column("consent_id", sa.String(length=40), nullable=True),
        sa.Column("skill", sa.String(length=40), nullable=False),
        sa.Column("state", sa.String(length=24), nullable=False),
        sa.Column("request", sa.JSON(), nullable=False),
        sa.Column("travellers", sa.JSON(), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=False),
        sa.Column("brief", sa.JSON(), nullable=False),
        sa.Column("recommendation", sa.String(length=16), nullable=True),
        sa.Column("decision", sa.String(length=16), nullable=True),
        sa.Column("decided_by", sa.String(length=40), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("override", sa.Boolean(), nullable=True),
        sa.Column("officer_question", sa.Text(), nullable=True),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("a2a_task_id"),
        schema="sov",
    )
    op.create_index(
        op.f("ix_sov_cases_partner_id"), "cases", ["partner_id"], unique=False, schema="sov"
    )
    op.create_index(op.f("ix_sov_cases_state"), "cases", ["state"], unique=False, schema="sov")
    op.create_table(
        "pending_queries",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("case_id", sa.String(length=40), nullable=False),
        sa.Column("query_type", sa.String(length=40), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("answer", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="sov",
    )
    op.create_index(
        op.f("ix_sov_pending_queries_case_id"),
        "pending_queries",
        ["case_id"],
        unique=False,
        schema="sov",
    )
    op.create_table(
        "rule_values",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="sov",
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("context_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("owner", sa.String(length=255), nullable=True),
        sa.Column("last_updated", sa.DateTime(), nullable=True),
        sa.Column("status", sa.JSON(), nullable=False),
        sa.Column("artifacts", sa.JSON(), nullable=True),
        sa.Column("history", sa.JSON(), nullable=True),
        sa.Column("protocol_version", sa.String(length=16), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="sov",
    )
    op.create_index(
        "idx_tasks_owner_last_updated",
        "tasks",
        ["owner", "last_updated"],
        unique=False,
        schema="sov",
    )
    op.create_index(op.f("ix_sov_tasks_id"), "tasks", ["id"], unique=False, schema="sov")


def downgrade() -> None:
    op.drop_index(op.f("ix_sov_tasks_id"), table_name="tasks", schema="sov")
    op.drop_index("idx_tasks_owner_last_updated", table_name="tasks", schema="sov")
    op.drop_table("tasks", schema="sov")
    op.drop_table("rule_values", schema="sov")
    op.drop_index(
        op.f("ix_sov_pending_queries_case_id"), table_name="pending_queries", schema="sov"
    )
    op.drop_table("pending_queries", schema="sov")
    op.drop_index(op.f("ix_sov_cases_state"), table_name="cases", schema="sov")
    op.drop_index(op.f("ix_sov_cases_partner_id"), table_name="cases", schema="sov")
    op.drop_table("cases", schema="sov")
    op.drop_index(op.f("ix_sov_case_events_case_id"), table_name="case_events", schema="sov")
    op.drop_table("case_events", schema="sov")
