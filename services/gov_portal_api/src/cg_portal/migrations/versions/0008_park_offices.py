"""park offices for every national park

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-09 20:00:00.000000

Each park is run by its own field office (see cg_common.parks). Yala had one; this adds the
offices for the other parks so wardens can be placed there. Only data changes.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OFFICES = [
    ("off_udawalawe", "Udawalawe"),
    ("off_wilpattu", "Wilpattu"),
    ("off_horton", "Horton Plains"),
]


def upgrade() -> None:
    bind = op.get_bind()
    has_wildlife = bind.execute(
        sa.text("SELECT 1 FROM portal.departments WHERE id = 'wildlife'")
    ).first()
    if has_wildlife is None:
        return  # An empty database: the seed adds every office.
    for office_id, name in OFFICES:
        bind.execute(
            sa.text(
                "INSERT INTO portal.offices (id, department_id, name) "
                "VALUES (:id, 'wildlife', :name) ON CONFLICT (id) DO NOTHING"
            ),
            {"id": office_id, "name": name},
        )


def downgrade() -> None:
    bind = op.get_bind()
    for office_id, _name in OFFICES:
        bind.execute(
            sa.text(
                "DELETE FROM portal.offices WHERE id = :id "
                "AND NOT EXISTS (SELECT 1 FROM portal.staff WHERE office_id = :id)"
            ),
            {"id": office_id},
        )
