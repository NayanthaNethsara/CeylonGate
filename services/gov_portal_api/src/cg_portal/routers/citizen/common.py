from typing import Any

from cg_common.errors import CGError
from cg_common.ids import user_ref

from cg_portal.access import citizen
from cg_portal.clients import gateway


async def call_citizen_tool(nic: str, tool: str, args: dict[str, Any]) -> Any:
    return await gateway(
        "POST", f"/internal/citizen/tools/{tool}", actor=citizen(nic), json={"args": args}
    )


def build_citizen_travellers(nic: str, people: int, companion_nics: list[str]) -> list[str]:
    self_upper = nic.strip().upper()
    travellers: list[str] = [self_upper]
    for raw in companion_nics:
        cleaned = raw.strip().upper()
        if cleaned and cleaned not in travellers:
            travellers.append(cleaned)
    guest_index = 1
    while len(travellers) < people:
        travellers.append(f"{self_upper}-G{guest_index}")
        guest_index += 1
    return travellers[:people]


async def list_citizen_bookings(nic: str) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/bookings", params={"user_ref": user_ref(nic)})


async def get_owned_booking(nic: str, booking_id: str) -> dict[str, Any]:
    for booking in await list_citizen_bookings(nic):
        if booking["id"] == booking_id:
            return booking
    raise CGError("NOT_FOUND", "Booking not found")
