"""Officer changes to ministry systems, shared by the internal routes and the officer MCP tools.

Each change calls the ministry adapter, then audits it and announces it on the event stream.
"""

from datetime import date
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.internal import Actor
from cg_common.outbox import add_event
from cg_common.parks import park_office
from cg_common.web import require_officer_department
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.ministries import railways, wildlife
from cg_gateway.models import Booking, OutboxEvent, Partner
from cg_gateway.repositories import AuditRepository
from cg_gateway.services.actions import record_action
from cg_gateway.services.webhooks import deliver_queued, enqueue_signed

StateAction = Literal["close_block", "open_block", "cancel_run", "restore_run", "delay_run"]
ACTIONS_BY_SERVICE = {
    "wildlife": {"close_block", "open_block"},
    "railways": {"cancel_run", "restore_run", "delay_run"},
}
TASKS_STREAM = "cg.tasks"
# What a partner can do next about a booking a change hit, by service.
PARTNER_NEXT_STEPS = {
    "wildlife": ["wildlife.reschedule_permit", "wildlife.request_closure_refund"],
    "railways": ["railways.rebook_booking", "railways.cancel_booking"],
}
TRAIN_STATUS = {"cancel_run": "cancelled", "delay_run": "delayed", "restore_run": "running"}


class StateChangeIn(BaseModel):
    service: Literal["wildlife", "railways"]
    action: StateAction
    target: str
    from_date: date | None = None
    to_date: date | None = None
    delay_minutes: int = 0
    reason: str | None = None


async def affected(service: str, target: str, date_from: date, date_to: date) -> Any:
    """The bookings or permits a closure or cancellation would touch."""
    if service == "railways":
        return await railways.affected_bookings(target, date_from, date_to)
    return await wildlife.affected_permits(target, date_from, date_to)


def require_park_office(officer: Actor, block_id: str | None) -> None:
    """A warden acts only for the park their office runs."""
    if block_id is None or officer.office != park_office(block_id):
        raise CGError("FORBIDDEN", "This park is run by another office")


async def _apply(change: StateChangeIn) -> Any:
    if change.service == "wildlife":
        closing = change.action == "close_block"
        return await wildlife.set_block_status(
            change.target,
            "closed" if closing else "open",
            closed_from=change.from_date if closing else None,
            closed_to=change.to_date if closing else None,
            reason=change.reason if closing else None,
        )
    if change.from_date is None:
        raise CGError("VALIDATION_ERROR", "A train change needs a start date")
    return await railways.set_train_status(
        change.target,
        TRAIN_STATUS[change.action],
        change.from_date,
        change.to_date or change.from_date,
        delay_minutes=change.delay_minutes if change.action == "delay_run" else 0,
        reason=change.reason,
    )


def _disruption(change: StateChangeIn, booking: Booking) -> dict[str, Any]:
    return {
        "booking_id": booking.id,
        "service": change.service,
        "action": change.action,
        "ref": booking.sandbox_ref,
        "target": change.target,
        "service_date": booking.service_date.isoformat(),
        "units": booking.units,
        "reason": change.reason,
    }


async def _tell_holders(session: AsyncSession, change: StateChangeIn, effect: Any) -> list[str]:
    """Tell whoever holds each booking the change hits, whichever channel it came through.

    A citizen's booking becomes a `booking.disrupted` event for the portal, which prepares their
    choices. A partner's booking becomes a signed `booking.disrupted` webhook to that partner,
    staged in this transaction and retried until delivered, so a partner agent can act for its
    guest. The public `state.changed` feed is only for live dashboards. Returns the staged
    webhook deliveries, to send once the change commits."""
    refs = (effect or {}).get("permit_nos" if change.service == "wildlife" else "pnrs") or []
    if not refs:
        return []
    hit = await session.scalars(
        select(Booking).where(
            Booking.service == change.service,
            Booking.sandbox_ref.in_(refs),
            Booking.channel.in_(("citizen", "partner")),
            Booking.status != "cancelled",
        )
    )
    deliveries: list[str] = []
    partners: dict[str, Partner | None] = {}
    for booking in hit:
        data = _disruption(change, booking)
        if booking.channel == "citizen":
            add_event(
                session,
                OutboxEvent,
                stream=TASKS_STREAM,
                type="booking.disrupted",
                subject=booking.id,
                data={"user_ref": booking.user_ref, "assisted_by": booking.assisted_by, **data},
            )
            continue
        if booking.partner_id is None:
            continue
        if booking.partner_id not in partners:
            partners[booking.partner_id] = await session.get(Partner, booking.partner_id)
        partner = partners[booking.partner_id]
        if partner is None or not partner.webhook_url:
            continue
        delivery = enqueue_signed(
            session,
            partner,
            "booking.disrupted",
            {**data, "next_steps": PARTNER_NEXT_STEPS[change.service]},
        )
        deliveries.append(delivery.id)
    return deliveries


async def change_state(
    session: AsyncSession, officer: Actor, change: StateChangeIn
) -> dict[str, Any]:
    """Close or open a park block, or cancel, delay or restore a train."""
    if change.action not in ACTIONS_BY_SERVICE[change.service]:
        raise CGError("VALIDATION_ERROR", f"{change.action} is not a {change.service} change")
    require_officer_department(officer, change.service)
    if change.service == "wildlife":
        require_park_office(officer, change.target)
    result = await _apply(change)
    effect = None
    deliveries: list[str] = []
    if change.action in ("close_block", "cancel_run") and change.from_date:
        effect = await affected(
            change.service, change.target, change.from_date, change.to_date or change.from_date
        )
        deliveries = await _tell_holders(session, change, effect)
    await record_action(
        session,
        officer,
        f"state.{change.action}",
        change.target,
        details={
            "from": change.from_date.isoformat() if change.from_date else None,
            "to": change.to_date.isoformat() if change.to_date else None,
            "reason": change.reason,
        },
        event="state.changed",
        event_data={
            "service": change.service,
            "action": change.action,
            "target": change.target,
            "from": str(change.from_date),
            "to": str(change.to_date),
            "reason": change.reason,
        },
    )
    # The audit entry committed the staged webhooks; the retry job covers any send that fails.
    for delivery_id in deliveries:
        await deliver_queued(delivery_id)
    key = "train" if change.service == "railways" else "block"
    return {key: result, "affected": effect}


async def add_carriage(
    session: AsyncSession, officer: Actor, run_id: str, seats: int
) -> dict[str, Any]:
    require_officer_department(officer, "railways")
    run = await railways.add_carriage(run_id, seats)
    await record_action(
        session,
        officer,
        "state.add_carriage",
        run_id,
        details={"seats": seats},
        event="state.changed",
        event_data={"service": "railways", "action": "add_carriage", "target": run_id},
    )
    return run


async def decide_refund(
    session: AsyncSession,
    officer: Actor,
    refund_id: str,
    status: Literal["approved", "rejected"],
    note: str | None = None,
) -> dict[str, Any]:
    note = note.strip() if note else None
    if status == "rejected" and not note:
        raise CGError(
            "VALIDATION_ERROR", "Say why the refund is rejected; the permit holder is told"
        )
    require_park_office(officer, (await wildlife.refund(refund_id)).get("block_id"))
    refund = await wildlife.decide_refund(refund_id, status, decided_by=officer.id)
    # Tell whoever holds the permit: a citizen through the portal, a partner by signed webhook.
    # Both commit with the audit entry below.
    holders = await AuditRepository(session).list_bookings_by_ref("wildlife", refund["permit_no"])
    decided = {
        "refund_id": refund_id,
        "permit_no": refund["permit_no"],
        "status": status,
        "note": note,
    }
    deliveries: list[str] = []
    for owner in {row.user_ref for row in holders if row.user_ref and row.channel == "citizen"}:
        add_event(
            session,
            OutboxEvent,
            stream=TASKS_STREAM,
            type="refund.decided",
            subject=refund_id,
            data={"user_ref": owner, **decided},
        )
    for partner_id in {row.partner_id for row in holders if row.channel == "partner"}:
        partner = await session.get(Partner, partner_id) if partner_id else None
        if partner is not None and partner.webhook_url:
            deliveries.append(enqueue_signed(session, partner, "refund.decided", decided).id)
    await record_action(
        session,
        officer,
        f"wildlife.refund.{status}",
        refund_id,
        details={"permit_no": refund["permit_no"], "note": note},
    )
    for delivery_id in deliveries:
        await deliver_queued(delivery_id)
    return refund
