"""baseline

Revision ID: 0001
Revises:
Create Date: 2026-12-05 18:00:40.174300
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
        "citizen_email_outbox",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("user_ref", sa.String(length=40), nullable=False),
        sa.Column("recipient_label", sa.String(length=120), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("ref_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_citizen_email_outbox_user_ref"),
        "citizen_email_outbox",
        ["user_ref"],
        unique=False,
        schema="portal",
    )
    op.create_table(
        "citizen_memories",
        sa.Column("user_ref", sa.String(length=40), nullable=False),
        sa.Column("preferred_language", sa.String(length=4), nullable=False),
        sa.Column("companion_aliases", sa.JSON(), nullable=False),
        sa.Column("active_requests", sa.JSON(), nullable=False),
        sa.Column("trip_facts", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("user_ref"),
        schema="portal",
    )
    op.create_table(
        "citizen_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tool_trace", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_citizen_messages_session_id"),
        "citizen_messages",
        ["session_id"],
        unique=False,
        schema="portal",
    )
    op.create_table(
        "citizen_pending_actions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("user_ref", sa.String(length=40), nullable=False),
        sa.Column("tool", sa.String(length=60), nullable=False),
        sa.Column("sealed_args", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_citizen_pending_actions_session_id"),
        "citizen_pending_actions",
        ["session_id"],
        unique=False,
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_citizen_pending_actions_user_ref"),
        "citizen_pending_actions",
        ["user_ref"],
        unique=False,
        schema="portal",
    )
    op.create_table(
        "citizen_sessions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_ref", sa.String(length=40), nullable=False),
        sa.Column("language", sa.String(length=4), nullable=False),
        sa.Column("sealed_vault", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("summarized_up_to_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_citizen_sessions_user_ref"),
        "citizen_sessions",
        ["user_ref"],
        unique=False,
        schema="portal",
    )
    op.create_table(
        "departments",
        sa.Column("id", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_table(
        "offices",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("department_id", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_table(
        "policy_changes",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("old_value", sa.JSON(), nullable=False),
        sa.Column("new_value", sa.JSON(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("proposed_by", sa.String(length=40), nullable=False),
        sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("applied", sa.Boolean(), nullable=False),
        sa.Column("decided_by", sa.String(length=40), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "decided_by IS NULL OR decided_by <> proposed_by", name="ck_policy_two_person"
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_table(
        "policy_values",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("set_by_change_id", sa.String(length=40), nullable=True),
        sa.PrimaryKeyConstraint("key"),
        schema="portal",
    )
    op.create_table(
        "role_permissions",
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("permission", sa.String(length=40), nullable=False),
        sa.Column("scope_rule", sa.String(length=20), nullable=False),
        sa.Column("qualifier", sa.String(length=20), nullable=True),
        sa.PrimaryKeyConstraint("role", "permission"),
        schema="portal",
    )
    op.create_table(
        "roles",
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("role"),
        schema="portal",
    )
    op.create_table(
        "staff",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("department_id", sa.String(length=20), nullable=False),
        sa.Column("office_id", sa.String(length=40), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("wso2_user_id", sa.String(length=80), nullable=True),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invited_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        schema="portal",
    )
    op.create_table(
        "state_changes",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("officer_id", sa.String(length=40), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=4), nullable=False),
        sa.Column("parsed", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_table(
        "suggestions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("target", sa.String(length=60), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("ai_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("decided_by", sa.String(length=40), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("target"),
        schema="portal",
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("done_by", sa.String(length=40), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )


def downgrade() -> None:
    op.drop_table("tasks", schema="portal")
    op.drop_table("suggestions", schema="portal")
    op.drop_table("state_changes", schema="portal")
    op.drop_table("staff", schema="portal")
    op.drop_table("roles", schema="portal")
    op.drop_table("role_permissions", schema="portal")
    op.drop_table("policy_values", schema="portal")
    op.drop_table("policy_changes", schema="portal")
    op.drop_table("offices", schema="portal")
    op.drop_table("departments", schema="portal")
    op.drop_index(
        op.f("ix_portal_citizen_sessions_user_ref"), table_name="citizen_sessions", schema="portal"
    )
    op.drop_table("citizen_sessions", schema="portal")
    op.drop_index(
        op.f("ix_portal_citizen_pending_actions_user_ref"),
        table_name="citizen_pending_actions",
        schema="portal",
    )
    op.drop_index(
        op.f("ix_portal_citizen_pending_actions_session_id"),
        table_name="citizen_pending_actions",
        schema="portal",
    )
    op.drop_table("citizen_pending_actions", schema="portal")
    op.drop_index(
        op.f("ix_portal_citizen_messages_session_id"),
        table_name="citizen_messages",
        schema="portal",
    )
    op.drop_table("citizen_messages", schema="portal")
    op.drop_table("citizen_memories", schema="portal")
    op.drop_index(
        op.f("ix_portal_citizen_email_outbox_user_ref"),
        table_name="citizen_email_outbox",
        schema="portal",
    )
    op.drop_table("citizen_email_outbox", schema="portal")
