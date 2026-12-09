"""booking idempotency keys

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09 16:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rail_bookings",
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_rail_bookings_idempotency_key"),
        "rail_bookings",
        ["idempotency_key"],
        unique=True,
        schema="sbx",
    )
    op.add_column(
        "wl_permits",
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_wl_permits_idempotency_key"),
        "wl_permits",
        ["idempotency_key"],
        unique=True,
        schema="sbx",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_sbx_wl_permits_idempotency_key"), table_name="wl_permits", schema="sbx"
    )
    op.drop_column("wl_permits", "idempotency_key", schema="sbx")
    op.drop_index(
        op.f("ix_sbx_rail_bookings_idempotency_key"), table_name="rail_bookings", schema="sbx"
    )
    op.drop_column("rail_bookings", "idempotency_key", schema="sbx")
