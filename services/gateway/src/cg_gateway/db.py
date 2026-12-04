from functools import lru_cache

from cg_common.db import Database, service_database, session_type
from sqlalchemy import text

from cg_gateway.models import SCHEMA

WEBHOOK_DELIVERY_COLUMNS = (
    ("payload", "JSON NOT NULL DEFAULT '{}'::json", "JSON NOT NULL DEFAULT '{}'"),
    (
        "status",
        "VARCHAR(16) NOT NULL DEFAULT 'delivered'",
        "VARCHAR(16) NOT NULL DEFAULT 'delivered'",
    ),
    ("max_attempts", "INTEGER NOT NULL DEFAULT 4", "INTEGER NOT NULL DEFAULT 4"),
    ("next_retry_at", "TIMESTAMPTZ", "DATETIME"),
    ("last_error", "TEXT", "TEXT"),
)
WEBHOOK_DELIVERY_COLUMNS = (
    ("payload", "JSON NOT NULL DEFAULT '{}'::json", "JSON NOT NULL DEFAULT '{}'"),
    ("status", "VARCHAR(16) NOT NULL DEFAULT 'delivered'", "VARCHAR(16) NOT NULL DEFAULT 'delivered'"),
    ("max_attempts", "INTEGER NOT NULL DEFAULT 4", "INTEGER NOT NULL DEFAULT 4"),
    ("next_retry_at", "TIMESTAMPTZ", "DATETIME"),
    ("last_error", "TEXT", "TEXT"),
)


@lru_cache
def get_database() -> Database:
    return service_database(SCHEMA)


async def ensure_webhook_delivery_columns(database: Database) -> None:
    """Backfill new WebhookDelivery columns on pre-existing Postgres/SQLite schemas."""
    async with database.engine.begin() as connection:
        if database.is_sqlite:
            rows = (await connection.execute(text("PRAGMA table_info(webhook_deliveries)"))).all()
            existing = {row[1] for row in rows}
            for name, _pg_type, sqlite_type in WEBHOOK_DELIVERY_COLUMNS:
                if name not in existing:
                    await connection.execute(
                        text(f"ALTER TABLE webhook_deliveries ADD COLUMN {name} {sqlite_type}")
                    )
            return
        for name, pg_type, _sqlite_type in WEBHOOK_DELIVERY_COLUMNS:
            await connection.execute(
                text(
                    f"ALTER TABLE {SCHEMA}.webhook_deliveries "
                    f"ADD COLUMN IF NOT EXISTS {name} {pg_type}"
                )
            )


Session = session_type(get_database)
