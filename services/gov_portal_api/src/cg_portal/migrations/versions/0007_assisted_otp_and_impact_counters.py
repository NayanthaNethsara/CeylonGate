"""assisted otp attempts and impact counters

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-09 16:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "assisted_sessions",
        sa.Column("otp_attempts", sa.Integer(), nullable=False, server_default="0"),
        schema="portal",
    )
    op.alter_column("assisted_sessions", "otp_attempts", server_default=None, schema="portal")
    op.create_table(
        "impact_counters",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="portal",
    )


def downgrade() -> None:
    op.drop_table("impact_counters", schema="portal")
    op.drop_column("assisted_sessions", "otp_attempts", schema="portal")
