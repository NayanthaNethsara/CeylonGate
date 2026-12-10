from datetime import date
from typing import Any

from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.telemetry import current_trace_id
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.ministries import railways, wildlife
from cg_gateway.models import Booking
from cg_gateway.pipeline import CallContext
from cg_gateway.services.operations import stage_refund_request


def _available_key(ctx: CallContext) -> str:
    return "available_citizen" if ctx.channel == "citizen" else "available_partner"


async def search_trains(_session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    runs = await railways.runs(
        origin=ctx.params.get("origin"),
        destination=ctx.params.get("destination"),
        on=ctx.params.get("date"),
        travel_class=ctx.params.get("class"),
    )
    pax = int(ctx.params.get("pax") or 1)
    key = _available_key(ctx)
    return {
        "runs": [
            {
                "run_id": run["run_id"],
                "train_no": run["train_no"],
                "name": run["name"],
                "origin": run["origin"],
                "destination": run["destination"],
                "stops": run.get("stops", []),
                "date": run["date"],
                "depart_time": run["depart_time"],
                "arrive_time": run["arrive_time"],
                "class": run["travel_class"],
                "fare_lkr": run.get("fare_lkr", 0),
                "status": run["status"],
                "delay_minutes": run.get("delay_minutes", 0),
                "platform": run.get("platform"),
                "cancel_reason": run.get("cancel_reason"),
                "available_for_you": run[key],
                "enough_for_party": run[key] >= pax,
            }
            for run in runs
        ]
    }


async def _owned_booking(
    session: AsyncSession, ctx: CallContext, booking: Booking | None
) -> Booking:
    owner_ok = booking is not None and (
        booking.partner_id == ctx.partner_id
        if ctx.channel == "partner"
        else ctx.principal is not None and booking.user_ref == ctx.principal.user_ref
    )
    if booking is None or not owner_ok:
        raise CGError("NOT_FOUND", "Booking not found")
    return booking


def _booking_owner(ctx: CallContext) -> str:
    if ctx.principal and ctx.principal.user_ref:
        return ctx.principal.user_ref
    return ctx.traveller_refs[0]


def _sandbox_idempotency_key(ctx: CallContext) -> str | None:
    if not ctx.idempotency_key:
        return None
    scope = ctx.partner_id or _booking_owner(ctx)
    return f"{scope}:{ctx.idempotency_key}"


async def book_seats(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    result = await railways.book(
        ctx.params["run_id"],
        ctx.traveller_ids,
        ctx.channel,
        idempotency_key=_sandbox_idempotency_key(ctx),
    )
    booking = Booking(
        id=new_id("bkg"),
        service="railways",
        sandbox_ref=result["pnr"],
        target=ctx.params["run_id"],
        service_date=ctx.params["service_date"],
        partner_id=ctx.partner_id,
        channel=ctx.channel,
        user_ref=_booking_owner(ctx),
        traveller_refs=ctx.traveller_refs,
        units=result["seats"],
        consent_id=ctx.consent.id if ctx.consent else None,
        assisted_by=ctx.principal.assisted_by if ctx.principal else None,
        trace_id=current_trace_id(),
    )
    session.add(booking)
    return {
        "ref": booking.id,
        "booking_id": booking.id,
        "pnr": result["pnr"],
        "run_id": result["run_id"],
        "seats": result["seats"],
        "coach": result.get("coach"),
        "seat_numbers": result.get("seat_numbers", []),
        "fare_lkr": result.get("fare_lkr", 0),
        "status": "booked",
    }


async def get_train_schedule(_session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    train_no = str(ctx.params["train_no"])
    return await railways.schedule(train_no)


async def get_booking(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await _owned_booking(
        session, ctx, await session.get(Booking, str(ctx.params["booking_id"]))
    )
    detail = await railways.booking(booking.sandbox_ref)
    return {
        "booking_id": booking.id,
        "pnr": detail["pnr"],
        "train_no": detail["train_no"],
        "train_name": detail["train_name"],
        "origin": detail["origin"],
        "destination": detail["destination"],
        "date": detail["date"],
        "depart_time": detail["depart_time"],
        "arrive_time": detail["arrive_time"],
        "class": detail["travel_class"],
        "seats": detail["seats"],
        "coach": detail["coach"],
        "seat_numbers": detail["seat_numbers"],
        "fare_lkr": detail["fare_lkr"],
        "status": detail["status"],
        "run_status": detail["run_status"],
        "delay_minutes": detail["delay_minutes"],
        "platform": detail["platform"],
    }


async def cancel_booking(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await _owned_booking(
        session, ctx, await session.get(Booking, str(ctx.params["booking_id"]))
    )
    return await _cancel(booking)


async def rebook_booking(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await _owned_booking(
        session, ctx, await session.get(Booking, str(ctx.params["booking_id"]))
    )
    new_run_id = str(ctx.params["new_run_id"])
    detail = await railways.rebook(booking.sandbox_ref, new_run_id)
    booking.target = new_run_id
    if detail.get("date"):
        booking.service_date = date.fromisoformat(str(detail["date"]))
    return {
        "ref": booking.id,
        "booking_id": booking.id,
        "pnr": detail["pnr"],
        "run_id": detail["run_id"],
        "coach": detail["coach"],
        "seat_numbers": detail["seat_numbers"],
        "fare_lkr": detail["fare_lkr"],
        "status": "rebooked",
    }


async def _cancel(booking: Booking) -> dict[str, Any]:
    if booking.service == "railways":
        await railways.cancel(booking.sandbox_ref)
    else:
        await wildlife.cancel_permit(booking.sandbox_ref)
    booking.status = "cancelled"
    return {"ref": booking.id, "booking_id": booking.id, "status": "cancelled"}


async def list_parks(_session: AsyncSession, _ctx: CallContext) -> dict[str, Any]:
    return {"parks": await wildlife.parks()}


async def get_park_status(_session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    park = ctx.params.get("park") or "yala"
    blocks = await wildlife.park_status(park, ctx.params.get("date"))
    return {"park": park, "blocks": blocks}


async def search_slots(_session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    slots = await wildlife.slots(
        park=ctx.params.get("park"), on=ctx.params.get("date"), block=ctx.params.get("block")
    )
    key = _available_key(ctx)
    return {
        "slots": [
            {
                "slot_id": slot["slot_id"],
                "block_id": slot["block_id"],
                "block_name": slot["block_name"],
                "block_status": slot["block_status"],
                "date": slot["date"],
                "session": slot["session"],
                "available_for_you": slot[key] if slot["block_status"] == "open" else 0,
            }
            for slot in slots
        ]
    }


async def book_permit(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    pax = int(ctx.params.get("pax") or len(ctx.traveller_ids))
    result = await wildlife.issue_permit(
        ctx.params["slot_id"],
        pax,
        ctx.traveller_ids,
        ctx.channel,
        idempotency_key=_sandbox_idempotency_key(ctx),
    )
    booking = Booking(
        id=new_id("bkg"),
        service="wildlife",
        sandbox_ref=result["permit_no"],
        target=ctx.params["slot_id"],
        service_date=ctx.params["service_date"],
        partner_id=ctx.partner_id,
        channel=ctx.channel,
        user_ref=_booking_owner(ctx),
        traveller_refs=ctx.traveller_refs,
        units=pax,
        consent_id=ctx.consent.id if ctx.consent else None,
        assisted_by=ctx.principal.assisted_by if ctx.principal else None,
        trace_id=current_trace_id(),
    )
    session.add(booking)
    return {
        "ref": booking.id,
        "booking_id": booking.id,
        "permit_no": result["permit_no"],
        "slot_id": result["slot_id"],
        "pax": pax,
        "fee_lkr": result.get("fee_lkr", 0),
        "status": "issued",
    }


async def get_permit(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await session.scalar(
        select(Booking).where(Booking.sandbox_ref == str(ctx.params["permit_no"]))
    )
    await _owned_booking(session, ctx, booking)
    assert booking is not None
    detail = await wildlife.permit(booking.sandbox_ref)
    return {"booking_id": booking.id, **detail}


async def reschedule_permit(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await session.scalar(
        select(Booking).where(Booking.sandbox_ref == str(ctx.params["permit_no"]))
    )
    await _owned_booking(session, ctx, booking)
    assert booking is not None
    new_slot_id = str(ctx.params["new_slot_id"])
    detail = await wildlife.reschedule_permit(booking.sandbox_ref, new_slot_id)
    booking.target = new_slot_id
    if detail.get("date"):
        booking.service_date = date.fromisoformat(str(detail["date"]))
    return {"ref": booking.id, "booking_id": booking.id, **detail, "status": "rescheduled"}


async def cancel_permit(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    booking = await session.scalar(
        select(Booking).where(Booking.sandbox_ref == str(ctx.params["permit_no"]))
    )
    return await _cancel(await _owned_booking(session, ctx, booking))


async def request_closure_refund(session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    """Ask for a refund on a permit whose block was closed on its date. The wildlife system
    accepts it only for an issued permit on a closed block; a warden then decides."""
    booking = await session.scalar(
        select(Booking).where(Booking.sandbox_ref == str(ctx.params["permit_no"]))
    )
    owned = await _owned_booking(session, ctx, booking)
    reason = str(ctx.params.get("reason") or "Block closed on the permit date").strip()[:300]
    refund = await wildlife.request_refund(owned.sandbox_ref, reason)
    stage_refund_request(session, refund, owned.channel)
    return {"ref": refund.get("refund_id"), "booking_id": owned.id, **refund}


async def simulate(_session: AsyncSession, ctx: CallContext) -> dict[str, Any]:
    reference = f"TEST-{new_id('sim')[-8:].upper()}"
    result: dict[str, Any] = {"ref": reference, "status": "simulated", "environment": "sandbox"}
    if ctx.action.name == "railways.book_seats":
        result |= {
            "pnr": reference,
            "run_id": ctx.params["run_id"],
            "seats": len(ctx.traveller_ids),
        }
    if ctx.action.name == "wildlife.book_permit":
        pax = int(ctx.params.get("pax") or len(ctx.traveller_ids))
        result |= {"permit_no": reference, "slot_id": ctx.params["slot_id"], "pax": pax}
    return result


TOOL_EXECUTORS = {
    "railways.search_trains": search_trains,
    "railways.get_train_schedule": get_train_schedule,
    "railways.get_booking": get_booking,
    "railways.book_seats": book_seats,
    "railways.rebook_booking": rebook_booking,
    "railways.cancel_booking": cancel_booking,
    "wildlife.list_parks": list_parks,
    "wildlife.get_park_status": get_park_status,
    "wildlife.search_slots": search_slots,
    "wildlife.get_permit": get_permit,
    "wildlife.book_permit": book_permit,
    "wildlife.reschedule_permit": reschedule_permit,
    "wildlife.cancel_permit": cancel_permit,
    "wildlife.request_closure_refund": request_closure_refund,
}


def resource_for(action: str, params: dict[str, Any]) -> str:
    for key in ("run_id", "slot_id", "booking_id", "train_no", "permit_no", "park"):
        if params.get(key):
            return str(params[key])
    if params.get("origin"):
        return f"{params.get('origin')}->{params.get('destination', '')}"
    return action
