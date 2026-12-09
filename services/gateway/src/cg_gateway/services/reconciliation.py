"""Cross-service reconciliation between ministry sandboxes and `gw.bookings`."""

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.ministries import railways, wildlife
from cg_gateway.models import Booking

logger = logging.getLogger(__name__)
RECONCILE_INTERVAL_SECONDS = 300


async def reconcile_bookings(session: AsyncSession) -> dict[str, Any]:
    """Compare sandbox rail bookings and wildlife permits against `gw.bookings`, heal status drift,
    and audit any orphaned sandbox bookings."""
    rail_rows = await railways.bookings()
    permit_rows = await wildlife.permits()

    governed: list[tuple[str, str, str]] = []
    for item in rail_rows:
        if item.get("channel") in ("partner", "citizen"):
            governed.append((str(item["pnr"]), "railways", str(item.get("status") or "")))
    for item in permit_rows:
        if item.get("channel") in ("partner", "citizen") and not item.get("group_request"):
            governed.append((str(item["permit_no"]), "wildlife", str(item.get("status") or "")))

    if not governed:
        return {"checked": 0, "missing_in_gateway": 0, "status_healed": 0}

    refs = [ref for ref, _, _ in governed]
    existing = {
        row.sandbox_ref: row
        for row in await session.scalars(select(Booking).where(Booking.sandbox_ref.in_(refs)))
    }

    missing_in_gateway: list[dict[str, str]] = []
    status_healed: list[str] = []
    for ref, service, sbx_status in governed:
        row = existing.get(ref)
        if row is None:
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
