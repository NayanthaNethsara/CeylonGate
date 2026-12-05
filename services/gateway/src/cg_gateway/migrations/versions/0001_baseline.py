"""baseline

Revision ID: 0001
Revises:
Create Date: 2026-12-05 18:00:38.696377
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
        "a2a_routes",
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("consent_id", sa.String(length=40), nullable=True),
        sa.Column("skill", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("status_message", sa.Text(), nullable=True),
        sa.Column("push_url", sa.Text(), nullable=True),
        sa.Column("billed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("task_id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_a2a_routes_partner_id"), "a2a_routes", ["partner_id"], unique=False, schema="gw"
    )
    op.create_table(
        "audit_log",
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_type", sa.String(length=20), nullable=False),
        sa.Column("actor_id", sa.String(length=80), nullable=False),
        sa.Column("on_behalf_of", sa.String(length=48), nullable=True),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("resource", sa.String(length=120), nullable=False),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.Column("prev_hash", sa.String(length=64), nullable=False),
        sa.Column("row_hash", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("seq"),
        sa.UniqueConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_audit_log_action"), "audit_log", ["action"], unique=False, schema="gw"
    )
    op.create_index(
        op.f("ix_gw_audit_log_on_behalf_of"),
        "audit_log",
        ["on_behalf_of"],
        unique=False,
        schema="gw",
    )
    op.create_table(
        "bookings",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("service", sa.String(length=16), nullable=False),
        sa.Column("sandbox_ref", sa.String(length=40), nullable=False),
        sa.Column("target", sa.String(length=60), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=True),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("user_ref", sa.String(length=48), nullable=False),
        sa.Column("traveller_refs", sa.JSON(), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column("consent_id", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_bookings_partner_id"), "bookings", ["partner_id"], unique=False, schema="gw"
    )
    op.create_index(
        op.f("ix_gw_bookings_sandbox_ref"), "bookings", ["sandbox_ref"], unique=False, schema="gw"
    )
    op.create_index(
        op.f("ix_gw_bookings_user_ref"), "bookings", ["user_ref"], unique=False, schema="gw"
    )
    op.create_table(
        "consent_requests",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("user_ref", sa.String(length=48), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("travellers_enc", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_consent_requests_partner_id"),
        "consent_requests",
        ["partner_id"],
        unique=False,
        schema="gw",
    )
    op.create_table(
        "consents",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("request_id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("user_ref", sa.String(length=48), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("limits", sa.JSON(), nullable=False),
        sa.Column("used", sa.JSON(), nullable=False),
        sa.Column("travellers_enc", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(length=40), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_consents_partner_id"), "consents", ["partner_id"], unique=False, schema="gw"
    )
    op.create_index(
        op.f("ix_gw_consents_request_id"), "consents", ["request_id"], unique=False, schema="gw"
    )
    op.create_index(
        op.f("ix_gw_consents_user_ref"), "consents", ["user_ref"], unique=False, schema="gw"
    )
    op.create_table(
        "idempotency_keys",
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("response", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="gw",
    )
    op.create_table(
        "meter_events",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=True),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("service", sa.String(length=16), nullable=False),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("fee_lkr", sa.Integer(), nullable=False),
        sa.Column("ref_id", sa.String(length=48), nullable=True),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_meter_events_partner_id"),
        "meter_events",
        ["partner_id"],
        unique=False,
        schema="gw",
    )
    op.create_table(
        "partner_applications",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_name", sa.String(length=120), nullable=False),
        sa.Column("requested_scopes", sa.JSON(), nullable=False),
        sa.Column("contact", sa.String(length=160), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("agent_card_url", sa.Text(), nullable=True),
        sa.Column("ai_summary", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=True),
        sa.Column("decided_by", sa.String(length=40), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_table(
        "partner_credentials",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("client_id", sa.String(length=80), nullable=False),
        sa.Column("secret_hash", sa.String(length=64), nullable=True),
        sa.Column("previous_secret_hash", sa.String(length=64), nullable=True),
        sa.Column("previous_valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("ip_allowlist", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_partner_credentials_partner_id"),
        "partner_credentials",
        ["partner_id"],
        unique=False,
        schema="gw",
    )
    op.create_table(
        "partner_users",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("wso2_user_id", sa.String(length=80), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_partner_users_partner_id"),
        "partner_users",
        ["partner_id"],
        unique=False,
        schema="gw",
    )
    op.create_table(
        "partners",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("wso2_client_id", sa.String(length=80), nullable=True),
        sa.Column("agent_card_url", sa.Text(), nullable=True),
        sa.Column("webhook_url", sa.Text(), nullable=True),
        sa.Column("webhook_events", sa.JSON(), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("rate_limit_per_min", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_by", sa.String(length=40), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_table(
        "policy_values",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="gw",
    )
    op.create_table(
        "service_catalogue",
        sa.Column("service_id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("owner_department", sa.String(length=20), nullable=False),
        sa.Column("exposure", sa.String(length=8), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("human_decision_rule", sa.Text(), nullable=False),
        sa.Column("fee_note", sa.String(length=60), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("disabled_reason", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.String(length=40), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("service_id"),
        schema="gw",
    )
    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("partner_id", sa.String(length=40), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trace_id", sa.String(length=32), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema="gw",
    )
    op.create_index(
        op.f("ix_gw_webhook_deliveries_partner_id"),
        "webhook_deliveries",
        ["partner_id"],
        unique=False,
        schema="gw",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_gw_webhook_deliveries_partner_id"), table_name="webhook_deliveries", schema="gw"
    )
    op.drop_table("webhook_deliveries", schema="gw")
    op.drop_table("service_catalogue", schema="gw")
    op.drop_table("policy_values", schema="gw")
    op.drop_table("partners", schema="gw")
    op.drop_index(op.f("ix_gw_partner_users_partner_id"), table_name="partner_users", schema="gw")
    op.drop_table("partner_users", schema="gw")
    op.drop_index(
        op.f("ix_gw_partner_credentials_partner_id"), table_name="partner_credentials", schema="gw"
    )
    op.drop_table("partner_credentials", schema="gw")
    op.drop_table("partner_applications", schema="gw")
    op.drop_index(op.f("ix_gw_meter_events_partner_id"), table_name="meter_events", schema="gw")
    op.drop_table("meter_events", schema="gw")
    op.drop_table("idempotency_keys", schema="gw")
    op.drop_index(op.f("ix_gw_consents_user_ref"), table_name="consents", schema="gw")
    op.drop_index(op.f("ix_gw_consents_request_id"), table_name="consents", schema="gw")
    op.drop_index(op.f("ix_gw_consents_partner_id"), table_name="consents", schema="gw")
    op.drop_table("consents", schema="gw")
    op.drop_index(
        op.f("ix_gw_consent_requests_partner_id"), table_name="consent_requests", schema="gw"
    )
    op.drop_table("consent_requests", schema="gw")
    op.drop_index(op.f("ix_gw_bookings_user_ref"), table_name="bookings", schema="gw")
    op.drop_index(op.f("ix_gw_bookings_sandbox_ref"), table_name="bookings", schema="gw")
    op.drop_index(op.f("ix_gw_bookings_partner_id"), table_name="bookings", schema="gw")
    op.drop_table("bookings", schema="gw")
    op.drop_index(op.f("ix_gw_audit_log_on_behalf_of"), table_name="audit_log", schema="gw")
    op.drop_index(op.f("ix_gw_audit_log_action"), table_name="audit_log", schema="gw")
    op.drop_table("audit_log", schema="gw")
    op.drop_index(op.f("ix_gw_a2a_routes_partner_id"), table_name="a2a_routes", schema="gw")
    op.drop_table("a2a_routes", schema="gw")
