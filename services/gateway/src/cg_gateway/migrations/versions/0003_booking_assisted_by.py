"""booking assisted_by

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-10 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column("assisted_by", sa.String(length=40), nullable=True),
        schema="gw",
    )


def downgrade() -> None:
    op.drop_column("bookings", "assisted_by", schema="gw")
