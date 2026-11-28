from dataclasses import dataclass
from threading import Lock
from typing import Literal

from cg_common.ids import new_id

PROPERTY_NAME = "Cinnamon Life Colombo"


@dataclass
class RoomBooking:
    booking_ref: str
    property_name: str
    guest_name: str
    check_in: str
    check_out: str
    guest_count: int
    status: Literal["held", "confirmed"] = "held"


_lock = Lock()
_bookings: dict[str, RoomBooking] = {}


def reset_rooms() -> None:
    with _lock:
        _bookings.clear()


def hold_rooms(guest_name: str, check_in: str, check_out: str, guest_count: int) -> RoomBooking:
    ref = f"CL-{new_id('rm')[-5:].upper()}"
    booking = RoomBooking(
        booking_ref=ref,
        property_name=PROPERTY_NAME,
        guest_name=guest_name,
        check_in=check_in,
        check_out=check_out,
        guest_count=guest_count,
        status="held",
    )
    with _lock:
        _bookings[ref] = booking
    return booking


def confirm_booking(booking_ref: str) -> RoomBooking | None:
    with _lock:
        booking = _bookings.get(booking_ref)
        if booking is not None:
            booking.status = "confirmed"
        return booking


def find_booking_for_query(booking_ref: str | None = None) -> dict[str, object]:
    with _lock:
        booking = _bookings.get(booking_ref) if booking_ref else None
        if booking is None and _bookings:
            booking = list(_bookings.values())[-1]
    if booking is None:
        return {
            "property_name": PROPERTY_NAME,
            "booking_ref": "CL-DEFAULT",
            "check_in": "",
            "check_out": "",
            "guest_count": 1,
        }
    return {
        "property_name": booking.property_name,
        "booking_ref": booking.booking_ref,
        "check_in": booking.check_in,
        "check_out": booking.check_out,
        "guest_count": booking.guest_count,
    }
