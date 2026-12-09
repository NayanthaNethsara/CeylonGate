import asyncio
from datetime import UTC, datetime
from typing import Any

from cg_common.audit import GENESIS_HASH, ChainReport, row_hash, verify_chain
from cg_common.ids import new_id
from cg_common.telemetry import current_trace_id
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import AuditEntry

_append_lock = asyncio.Lock()
AUDIT_LOCK_KEY = 4_242_001


def entry_dict(entry: AuditEntry) -> dict[str, Any]:
    return {
        "seq": entry.seq,
        "id": entry.id,
        "ts": entry.ts,
        "actor_type": entry.actor_type,
        "actor_id": entry.actor_id,
        "on_behalf_of": entry.on_behalf_of,
        "action": entry.action,
        "resource": entry.resource,
        "outcome": entry.outcome,
        "details": entry.details,
        "trace_id": entry.trace_id,
        "prev_hash": entry.prev_hash,
        "row_hash": entry.row_hash,
    }


async def append_audit(
    session: AsyncSession,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource: str,
    outcome: str,
    on_behalf_of: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditEntry:
    async with _append_lock:
        if session.bind and session.bind.dialect.name == "postgresql":
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": AUDIT_LOCK_KEY})
        last = await session.scalar(select(AuditEntry).order_by(AuditEntry.seq.desc()).limit(1))
        entry = AuditEntry(
            seq=(last.seq + 1) if last else 1,
            id=new_id("aud"),
            ts=datetime.now(UTC).replace(microsecond=0),
            actor_type=actor_type,
            actor_id=actor_id,
            on_behalf_of=on_behalf_of,
            action=action,
            resource=resource,
            outcome=outcome,
            details=details or {},
            trace_id=current_trace_id(),
            prev_hash=last.row_hash if last else GENESIS_HASH,
            row_hash="",
        )
        entry.row_hash = row_hash(entry.prev_hash, entry_dict(entry))
        session.add(entry)
        if commit:
            await session.commit()
        else:
            await session.flush()
        return entry


async def verify_audit(session: AsyncSession) -> ChainReport:
    rows = await session.scalars(select(AuditEntry).order_by(AuditEntry.seq))
    return verify_chain(entry_dict(row) for row in rows)
