"""assisted sessions

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-09 16:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assisted_sessions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("staff_id", sa.String(length=40), nullable=False),
        sa.Column("citizen_nic_sealed", sa.Text(), nullable=False),
        sa.Column("citizen_user_ref", sa.String(length=40), nullable=False),
        sa.Column("citizen_name", sa.String(length=120), nullable=False),
        sa.Column("verification_method", sa.String(length=16), nullable=False),
        sa.Column("otp_hash", sa.String(length=64), nullable=True),
        sa.Column("otp_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("in_person_reason", sa.Text(), nullable=True),
        sa.Column("flagged_for_review", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("chat_session_id", sa.String(length=64), nullable=True),
        sa.Column("receipts", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_assisted_sessions_citizen_user_ref"),
        "assisted_sessions",
        ["citizen_user_ref"],
        unique=False,
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_assisted_sessions_staff_id"),
        "assisted_sessions",
        ["staff_id"],
        unique=False,
        schema="portal",
    )
    op.execute(
        "INSERT INTO portal.role_permissions (role, permission, scope_rule, qualifier) VALUES "
        "('warden', 'assist_citizen', 'own_department', NULL), "
        "('immigration_officer', 'assist_citizen', 'own_department', NULL), "
        "('railways_supervisor', 'assist_citizen', 'own_department', NULL) "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    op.execute("DELETE FROM portal.role_permissions WHERE permission = 'assist_citizen'")
    op.drop_index(
        op.f("ix_portal_assisted_sessions_staff_id"),
        table_name="assisted_sessions",
        schema="portal",
    )
    op.drop_index(
        op.f("ix_portal_assisted_sessions_citizen_user_ref"),
        table_name="assisted_sessions",
        schema="portal",
    )
    op.drop_table("assisted_sessions", schema="portal")
