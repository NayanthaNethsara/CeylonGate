"""field update conversations

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-09 22:00:00.000000

An officer's field-update messages are grouped into conversations, so a later message can
refine the draft and the conversation is kept as history.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "state_changes",
        sa.Column("conversation_id", sa.String(length=40), nullable=True),
        schema="portal",
    )
    op.create_index(
        op.f("ix_portal_state_changes_conversation_id"),
        "state_changes",
        ["conversation_id"],
        schema="portal",
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_portal_state_changes_conversation_id"), "state_changes", schema="portal")
    op.drop_column("state_changes", "conversation_id", schema="portal")
