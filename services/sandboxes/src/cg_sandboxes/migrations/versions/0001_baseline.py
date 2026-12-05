"""baseline

Revision ID: 0001
Revises:
Create Date: 2026-12-05 18:00:37.909137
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
        "cit_alerts",
        sa.Column("alert_id", sa.String(length=32), nullable=False),
        sa.Column("nic_no", sa.String(length=16), nullable=False),
        sa.Column("department", sa.String(length=24), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("ref", sa.String(length=48), nullable=True),
        sa.Column("acknowledged", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("alert_id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_cit_alerts_nic_no"), "cit_alerts", ["nic_no"], unique=False, schema="sbx"
    )
    op.create_table(
        "cit_citizens",
        sa.Column("nic_no", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("preferred_language", sa.String(length=4), nullable=False),
        sa.Column("companions", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("nic_no"),
        schema="sbx",
    )
    op.create_table(
        "imm_etas",
        sa.Column("eta_no", sa.String(length=32), nullable=False),
        sa.Column("passport_no", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column("case_id", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("eta_no"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_imm_etas_passport_no"), "imm_etas", ["passport_no"], unique=False, schema="sbx"
    )
    op.create_table(
        "imm_travellers",
        sa.Column("passport_no", sa.String(length=32), nullable=False),
        sa.Column("nationality", sa.String(length=3), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("dob", sa.Date(), nullable=False),
        sa.Column("passport_expiry", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("passport_no"),
        schema="sbx",
    )
    op.create_table(
        "imm_visit_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("passport_no", sa.String(length=32), nullable=False),
        sa.Column("name_on_record", sa.String(length=160), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("exit_date", sa.Date(), nullable=False),
        sa.Column("compliant", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_imm_visit_history_passport_no"),
        "imm_visit_history",
        ["passport_no"],
        unique=False,
        schema="sbx",
    )
    op.create_table(
        "imm_watchlist",
        sa.Column("passport_no", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("passport_no"),
        schema="sbx",
    )
    op.create_table(
        "quota_settings",
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="sbx",
    )
    op.create_table(
        "rail_bookings",
        sa.Column("pnr", sa.String(length=24), nullable=False),
        sa.Column("run_id", sa.String(length=48), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.Column("coach", sa.String(length=8), nullable=False),
        sa.Column("seat_numbers", sa.JSON(), nullable=False),
        sa.Column("fare_lkr", sa.Integer(), nullable=False),
        sa.Column("traveller_ids", sa.JSON(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("pnr"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_rail_bookings_run_id"), "rail_bookings", ["run_id"], unique=False, schema="sbx"
    )
    op.create_table(
        "rail_runs",
        sa.Column("run_id", sa.String(length=48), nullable=False),
        sa.Column("train_no", sa.String(length=16), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("class", sa.String(length=16), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("citizen_quota", sa.Integer(), nullable=False),
        sa.Column("booked_partner", sa.Integer(), nullable=False),
        sa.Column("booked_citizen", sa.Integer(), nullable=False),
        sa.Column("carriages", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("delay_minutes", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("run_id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_rail_runs_date"), "rail_runs", ["date"], unique=False, schema="sbx"
    )
    op.create_index(
        op.f("ix_sbx_rail_runs_train_no"), "rail_runs", ["train_no"], unique=False, schema="sbx"
    )
    op.create_table(
        "rail_trains",
        sa.Column("train_no", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("origin", sa.String(length=60), nullable=False),
        sa.Column("destination", sa.String(length=60), nullable=False),
        sa.Column("stops", sa.JSON(), nullable=False),
        sa.Column("depart_time", sa.Time(), nullable=False),
        sa.Column("arrive_time", sa.Time(), nullable=False),
        sa.Column("classes", sa.JSON(), nullable=False),
        sa.Column("fares_lkr", sa.JSON(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("train_no"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_rail_trains_destination"),
        "rail_trains",
        ["destination"],
        unique=False,
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_rail_trains_origin"), "rail_trains", ["origin"], unique=False, schema="sbx"
    )
    op.create_table(
        "wl_blocks",
        sa.Column("block_id", sa.String(length=24), nullable=False),
        sa.Column("park_id", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("closed_from", sa.Date(), nullable=True),
        sa.Column("closed_to", sa.Date(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("block_id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_wl_blocks_park_id"), "wl_blocks", ["park_id"], unique=False, schema="sbx"
    )
    op.create_table(
        "wl_group_requests",
        sa.Column("request_id", sa.String(length=32), nullable=False),
        sa.Column("block_id", sa.String(length=24), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("jeeps", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("decided_start_time", sa.Time(), nullable=True),
        sa.Column("permit_nos", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("request_id"),
        schema="sbx",
    )
    op.create_table(
        "wl_parks",
        sa.Column("park_id", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("district", sa.String(length=40), nullable=False),
        sa.Column("entry_fee_citizen_lkr", sa.Integer(), nullable=False),
        sa.Column("entry_fee_foreign_lkr", sa.Integer(), nullable=False),
        sa.Column("jeep_fee_lkr", sa.Integer(), nullable=False),
        sa.Column("highlights", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("park_id"),
        schema="sbx",
    )
    op.create_table(
        "wl_permits",
        sa.Column("permit_no", sa.String(length=24), nullable=False),
        sa.Column("slot_id", sa.String(length=48), nullable=False),
        sa.Column("pax", sa.Integer(), nullable=False),
        sa.Column("fee_lkr", sa.Integer(), nullable=False),
        sa.Column("rescheduled_from", sa.String(length=48), nullable=True),
        sa.Column("traveller_ids", sa.JSON(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("permit_no"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_wl_permits_slot_id"), "wl_permits", ["slot_id"], unique=False, schema="sbx"
    )
    op.create_table(
        "wl_refunds",
        sa.Column("refund_id", sa.String(length=32), nullable=False),
        sa.Column("permit_no", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("approved_by", sa.String(length=40), nullable=True),
        sa.PrimaryKeyConstraint("refund_id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_wl_refunds_permit_no"), "wl_refunds", ["permit_no"], unique=False, schema="sbx"
    )
    op.create_table(
        "wl_slots",
        sa.Column("slot_id", sa.String(length=48), nullable=False),
        sa.Column("block_id", sa.String(length=24), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("session", sa.String(length=12), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("citizen_quota", sa.Integer(), nullable=False),
        sa.Column("booked_partner", sa.Integer(), nullable=False),
        sa.Column("booked_citizen", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("slot_id"),
        schema="sbx",
    )
    op.create_index(
        op.f("ix_sbx_wl_slots_block_id"), "wl_slots", ["block_id"], unique=False, schema="sbx"
    )
    op.create_index(op.f("ix_sbx_wl_slots_date"), "wl_slots", ["date"], unique=False, schema="sbx")


def downgrade() -> None:
    op.drop_index(op.f("ix_sbx_wl_slots_date"), table_name="wl_slots", schema="sbx")
    op.drop_index(op.f("ix_sbx_wl_slots_block_id"), table_name="wl_slots", schema="sbx")
    op.drop_table("wl_slots", schema="sbx")
    op.drop_index(op.f("ix_sbx_wl_refunds_permit_no"), table_name="wl_refunds", schema="sbx")
    op.drop_table("wl_refunds", schema="sbx")
    op.drop_index(op.f("ix_sbx_wl_permits_slot_id"), table_name="wl_permits", schema="sbx")
    op.drop_table("wl_permits", schema="sbx")
    op.drop_table("wl_parks", schema="sbx")
    op.drop_table("wl_group_requests", schema="sbx")
    op.drop_index(op.f("ix_sbx_wl_blocks_park_id"), table_name="wl_blocks", schema="sbx")
    op.drop_table("wl_blocks", schema="sbx")
    op.drop_index(op.f("ix_sbx_rail_trains_origin"), table_name="rail_trains", schema="sbx")
    op.drop_index(op.f("ix_sbx_rail_trains_destination"), table_name="rail_trains", schema="sbx")
    op.drop_table("rail_trains", schema="sbx")
    op.drop_index(op.f("ix_sbx_rail_runs_train_no"), table_name="rail_runs", schema="sbx")
    op.drop_index(op.f("ix_sbx_rail_runs_date"), table_name="rail_runs", schema="sbx")
    op.drop_table("rail_runs", schema="sbx")
    op.drop_index(op.f("ix_sbx_rail_bookings_run_id"), table_name="rail_bookings", schema="sbx")
    op.drop_table("rail_bookings", schema="sbx")
    op.drop_table("quota_settings", schema="sbx")
    op.drop_table("imm_watchlist", schema="sbx")
    op.drop_index(
        op.f("ix_sbx_imm_visit_history_passport_no"), table_name="imm_visit_history", schema="sbx"
    )
    op.drop_table("imm_visit_history", schema="sbx")
    op.drop_table("imm_travellers", schema="sbx")
    op.drop_index(op.f("ix_sbx_imm_etas_passport_no"), table_name="imm_etas", schema="sbx")
    op.drop_table("imm_etas", schema="sbx")
    op.drop_table("cit_citizens", schema="sbx")
    op.drop_index(op.f("ix_sbx_cit_alerts_nic_no"), table_name="cit_alerts", schema="sbx")
    op.drop_table("cit_alerts", schema="sbx")
