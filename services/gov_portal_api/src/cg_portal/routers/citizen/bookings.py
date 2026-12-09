from typing import Any

from cg_common.errors import CGError
from cg_common.ids import user_ref
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai import open_refund_request
from cg_portal.citizen_ai.background import settle_booking
from cg_portal.clients import gateway
from cg_portal.routers.citizen.common import (
    call_citizen_tool,
    get_owned_booking,
    list_citizen_bookings,
)

router = APIRouter()


@router.get("/bookings")
async def bookings(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await list_citizen_bookings(nic)


class TrainRebookIn(BaseModel):
    new_run_id: str = Field(min_length=1, max_length=80)


@router.post("/bookings/{booking_id}/rebook")
async def rebook_train(booking_id: str, body: TrainRebookIn, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await get_owned_booking(nic, booking_id)
    if booking["service"] != "railways":
        raise CGError("VALIDATION_ERROR", "Only train bookings can be moved to another train run")
    result = await call_citizen_tool(
        nic,
        "railways.rebook_booking",
        {"booking_id": booking_id, "new_run_id": body.new_run_id.strip()},
    )
    await settle_booking(user_ref(nic), booking_id)
    return result


class SafariRescheduleIn(BaseModel):
    new_slot_id: str = Field(min_length=1, max_length=80)


@router.post("/bookings/{booking_id}/reschedule")
async def reschedule_safari(
    booking_id: str, body: SafariRescheduleIn, nic: CurrentCitizen
) -> dict[str, Any]:
    booking = await get_owned_booking(nic, booking_id)
    if booking["service"] != "wildlife":
        raise CGError("VALIDATION_ERROR", "Only safari permits can be rescheduled")
    result = await call_citizen_tool(
        nic,
        "wildlife.reschedule_permit",
        {"permit_no": booking["sandbox_ref"], "new_slot_id": body.new_slot_id.strip()},
    )
    await settle_booking(user_ref(nic), booking_id)
    return result


@router.post("/bookings/{booking_id}/cancel")
async def cancel(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await get_owned_booking(nic, booking_id)
    tool, args = (
        ("railways.cancel_booking", {"booking_id": booking_id})
        if booking["service"] == "railways"
        else ("wildlife.cancel_permit", {"permit_no": booking["sandbox_ref"]})
    )
    result = await call_citizen_tool(nic, tool, args)
    await settle_booking(user_ref(nic), booking_id)
    return result


@router.post("/bookings/{booking_id}/decline-alternative")
async def decline_alternative(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await get_owned_booking(nic, booking_id)
    if booking["service"] != "wildlife":
        raise CGError("VALIDATION_ERROR", "Only safari permits can be refunded after a closure")
    refund = await gateway(
        "POST",
        "/internal/wildlife/refunds",
        actor=citizen(nic),
        json={"permit_no": booking["sandbox_ref"], "reason": "Declined the alternative block"},
    )
    await open_refund_request(user_ref(nic), refund)
    await settle_booking(user_ref(nic), booking_id)
    return refund
