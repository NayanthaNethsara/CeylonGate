from functools import lru_cache

from cg_common.db import Database, service_database, session_type
from sqlalchemy import text

from cg_gateway.models import SCHEMA

WEBHOOK_DELIVERY_COLUMNS = (
    ("payload", "JSON NOT NULL DEFAULT '{}'::json"),
    ("status", "VARCHAR(16) NOT NULL DEFAULT 'delivered'"),
    ("max_attempts", "INTEGER NOT NULL DEFAULT 4"),
    ("next_retry_at", "TIMESTAMPTZ"),
    ("last_error", "TEXT"),
)


@lru_cache
def get_database() -> Database:
    return service_database(SCHEMA)


async def ensure_webhook_delivery_columns(database: Database) -> None:
    """Backfill new WebhookDelivery columns on pre-existing PostgreSQL schemas."""
    async with database.engine.begin() as connection:
        for name, pg_type in WEBHOOK_DELIVERY_COLUMNS:
            await connection.execute(
                text(
                    f"ALTER TABLE {SCHEMA}.webhook_deliveries "
                    f"ADD COLUMN IF NOT EXISTS {name} {pg_type}"
                )
            )


Session = session_type(get_database)
