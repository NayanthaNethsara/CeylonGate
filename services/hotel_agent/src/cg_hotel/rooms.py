import secrets
from dataclasses import dataclass
from threading import Lock
from typing import Literal

from pydantic import TypeAdapter

from cg_hotel import store
from cg_hotel.catalog import PROPERTIES

PROPERTY_NAME = PROPERTIES["colombo"].name
KEEP_SECONDS = 120 * 86_400


@dataclass
class RoomBooking:
    booking_ref: str
    property_name: str
    guest_name: str
    check_in: str
    check_out: str
    guest_count: int
    status: Literal["held", "confirmed", "released"] = "held"
    owner: str = ""
    rooms: int = 1


_lock = Lock()
_bookings: dict[str, RoomBooking] = {}
_adapter = TypeAdapter(RoomBooking)


def reset_rooms() -> None:
    with _lock:
        _bookings.clear()


def load_rooms() -> None:
    with _lock:
        for booking in store.load_all("room", _adapter, KEEP_SECONDS):
            _bookings[booking.booking_ref] = booking


def _save(booking: RoomBooking) -> None:
    store.save("room", booking.booking_ref, booking.owner, booking, _adapter)


def hold_rooms(
    guest_name: str,
    check_in: str,
    check_out: str,
    guest_count: int,
    property_id: str = "colombo",
    owner: str = "",
    rooms: int = 1,
) -> RoomBooking:
    hotel = PROPERTIES[property_id]
    booking = RoomBooking(
        booking_ref=f"{hotel.ref_prefix}-{secrets.token_hex(3)[:5].upper()}",
        property_name=hotel.name,
        guest_name=guest_name,
        check_in=check_in,
        check_out=check_out,
        guest_count=guest_count,
        owner=owner,
        rooms=rooms,
    )
    with _lock:
        _bookings[booking.booking_ref] = booking
    _save(booking)
    return booking


def confirm_booking(booking_ref: str) -> RoomBooking | None:
    with _lock:
        booking = _bookings.get(booking_ref)
        if booking is not None and booking.status == "held":
            booking.status = "confirmed"
    if booking is not None:
        _save(booking)
    return booking


def release_hold(booking_ref: str) -> None:
    with _lock:
        booking = _bookings.get(booking_ref)
        if booking is None or booking.status != "held":
            return
        booking.status = "released"
    _save(booking)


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
