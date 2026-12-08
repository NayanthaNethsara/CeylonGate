from typing import Any

import httpx

from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError

_transport: httpx.AsyncBaseTransport | None = None


def use_uber_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


def enabled() -> bool:
    settings = get_settings()
    return bool(settings.uber_url and settings.uber_partner_key)


def transfer_request(run_id: str, guests: int) -> str:
    """The guest's station transfer in Uber's own words, from the booked run."""
    train_no, *date_parts = run_id.split("-")
    day = "-".join(date_parts[:3])
    pickup = get_settings().uber_pickup
    riders = max(1, min(guests, 6))
    return (
        f"Drop us at Kandy station for train {train_no} on {day} for {riders} people, "
        f"pick us up from {pickup}"
    )


async def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(
            base_url=settings.uber_url, timeout=30.0, transport=_transport
        ) as client:
            response = await client.request(
                method, path, json=body, headers={"X-Partner-Key": settings.uber_partner_key}
            )
    except httpx.HTTPError as exc:
        raise HotelError("UPSTREAM_ERROR", "Uber is not reachable") from exc
    if not response.is_success:
        try:
            message = response.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = response.text or f"HTTP {response.status_code}"
        raise HotelError("UPSTREAM_ERROR", f"Uber: {message}")
    return dict(response.json())


async def book_transfer(run_id: str, guests: int, rider: str) -> dict[str, Any]:
    """Books on the guest's own Uber account (their sign-in email), so it shows in their app."""
    body = {"message": transfer_request(run_id, guests), "rider": rider}
    return await _call("POST", "/api/partner/rides", body)


async def read_transfer(ride_id: str) -> dict[str, Any]:
    return await _call("GET", f"/api/partner/rides/{ride_id}")


def summary(ride: dict[str, Any]) -> str:
    pickup = ride.get("pickup_at") or "no pickup"
    train = ride.get("train") or {}
    train_text = f" for train {train['train_no']} at {train['depart_time']}" if train else ""
    return (
        f"Uber pickup {pickup} from {ride['pickup']} to {ride['drop_off']}{train_text} "
        f"· {ride['status']} · LKR {ride['fare_lkr']:,}"
    )
