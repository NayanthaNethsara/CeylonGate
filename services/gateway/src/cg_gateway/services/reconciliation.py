"""Cross-service reconciliation between ministry sandboxes and `gw.bookings`."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.ministries import railways, wildlife
from cg_gateway.models import AuditEntry, Booking

logger = logging.getLogger(__name__)
RECONCILE_INTERVAL_SECONDS = 300
GRACE_SECONDS = 90
RECONCILE_FETCH_LIMIT = 1000


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


async def _already_reported_refs(session: AsyncSession) -> set[str]:
    rows = await session.scalars(
        select(AuditEntry.details).where(AuditEntry.action == "reconciliation.bookings")
    )
    reported: set[str] = set()
    for details in rows:
        if not isinstance(details, dict):
            continue
        for item in details.get("missing_in_gateway") or []:
            if isinstance(item, dict) and item.get("ref"):
                reported.add(str(item["ref"]))
    return reported


async def reconcile_bookings(
    session: AsyncSession,
    *,
    grace_seconds: int = GRACE_SECONDS,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compare sandbox rail bookings and wildlife permits against `gw.bookings`, heal status drift,
    and audit newly detected orphaned sandbox bookings once outside the in-flight grace window."""
    moment = now or datetime.now(UTC)
    cutoff = moment - timedelta(seconds=max(0, grace_seconds))
    rail_rows = await railways.bookings(limit=RECONCILE_FETCH_LIMIT)
    permit_rows = await wildlife.permits(limit=RECONCILE_FETCH_LIMIT)

    governed: list[tuple[str, str, str, datetime | None]] = []
    for item in rail_rows:
        if item.get("channel") in ("partner", "citizen"):
            governed.append(
                (
                    str(item["pnr"]),
                    "railways",
                    str(item.get("status") or ""),
                    _parse_ts(item.get("created_at")),
                )
            )
    for item in permit_rows:
        if item.get("channel") in ("partner", "citizen") and not item.get("group_request"):
            governed.append(
                (
                    str(item["permit_no"]),
                    "wildlife",
                    str(item.get("status") or ""),
                    _parse_ts(item.get("created_at")),
                )
            )

    if not governed:
        return {"checked": 0, "missing_in_gateway": 0, "status_healed": 0}

    refs = [ref for ref, _, _, _ in governed]
    existing = {
        row.sandbox_ref: row
        for row in await session.scalars(select(Booking).where(Booking.sandbox_ref.in_(refs)))
    }
    reported = await _already_reported_refs(session)

    missing_in_gateway: list[dict[str, str]] = []
    status_healed: list[str] = []
    for ref, service, sbx_status, created_at in governed:
        row = existing.get(ref)
        if row is None:
            # Skip newly created sandbox rows that may belong to a gateway request still in flight.
            if grace_seconds > 0 and (created_at is None or created_at > cutoff):
                continue
            if ref in reported:
                continue
            missing_in_gateway.append({"ref": ref, "service": service, "status": sbx_status})
            continue
        if sbx_status in ("cancelled", "refunded") and row.status == "booked":
            row.status = "cancelled"
            status_healed.append(ref)

    if missing_in_gateway or status_healed:
        await append_audit(
            session,
            actor_type="system",
            actor_id="gateway-reconciler",
            action="reconciliation.bookings",
            resource="bookings",
            outcome="allowed",
            details={
                "checked": len(governed),
                "missing_in_gateway": missing_in_gateway,
                "status_healed": status_healed,
            },
            commit=False,
        )
        await session.commit()
        logger.warning(
            "booking reconciliation: missing=%d healed=%d",
            len(missing_in_gateway),
            len(status_healed),
        )

    return {
        "checked": len(governed),
        "missing_in_gateway": len(missing_in_gateway),
        "status_healed": len(status_healed),
    }
