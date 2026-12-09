"""Department of Railways: trains, runs and seat bookings."""

from datetime import date
from typing import Any

from cg_gateway.ministries.client import call, query


async def _call(method: str, path: str, **kwargs: Any) -> Any:
    return await call("railways", method, f"/railways{path}", **kwargs)


async def summary() -> dict[str, Any]:
    return await _call("GET", "/summary")


async def catalogue() -> list[dict[str, Any]]:
    return await _call("GET", "/catalog")


async def schedule(train_no: str) -> dict[str, Any]:
    return await _call("GET", f"/trains/{train_no}")


async def create_train(train: dict[str, Any]) -> dict[str, Any]:
    return await _call("POST", "/trains", json=train)


async def update_train(train_no: str, changes: dict[str, Any]) -> dict[str, Any]:
    return await _call("PATCH", f"/trains/{train_no}", json=changes)


async def retire_train(train_no: str) -> dict[str, Any]:
    return await _call("DELETE", f"/trains/{train_no}")


async def set_train_status(
    train_no: str,
    status: str,
    date_from: date,
    date_to: date,
    delay_minutes: int = 0,
    reason: str | None = None,
) -> dict[str, Any]:
    return await _call(
        "POST",
        f"/trains/{train_no}/status",
        json={
            "status": status,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "delay_minutes": delay_minutes,
            "reason": reason,
        },
    )


async def runs(
    *,
    origin: str | None = None,
    destination: str | None = None,
    on: date | str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    train_no: str | None = None,
    travel_class: str | None = None,
) -> list[dict[str, Any]]:
    params = query(
        origin=origin,
        destination=destination,
        date=on,
        date_from=date_from,
        date_to=date_to,
        train_no=train_no,
    )
    if travel_class:
        params["class"] = travel_class
    return await _call("GET", "/trains", params=params)


async def run(run_id: str) -> dict[str, Any]:
    return await _call("GET", f"/runs/{run_id}")


async def update_run(run_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    return await _call("PATCH", f"/runs/{run_id}", json=changes)


async def add_carriage(run_id: str, seats: int) -> dict[str, Any]:
    return await _call("POST", f"/runs/{run_id}/carriages", json={"seats": seats})


async def generate_runs(date_from: str, date_to: str, train_no: str | None) -> dict[str, Any]:
    body = {"date_from": date_from, "date_to": date_to}
    if train_no:
        body["train_no"] = train_no
    return await _call("POST", "/runs/generate", json=body)


async def affected_bookings(train_no: str, date_from: date, date_to: date) -> dict[str, Any]:
    return await _call(
        "GET",
        "/bookings/affected",
        params=query(train_no=train_no, date_from=date_from, date_to=date_to),
    )


async def bookings(
    *,
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    params = query(train_no=train_no, status=status, channel=channel, pnr=pnr, limit=limit)
    return await _call("GET", "/bookings", params=params)


async def book(
    run_id: str,
    travellers: list[str],
    channel: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"run_id": run_id, "travellers": travellers, "channel": channel}
    if idempotency_key:
        body["idempotency_key"] = idempotency_key
    return await _call("POST", "/bookings", json=body)


async def booking(pnr: str) -> dict[str, Any]:
    return await _call("GET", f"/bookings/{pnr}")


async def check_in(pnr: str) -> dict[str, Any]:
    return await _call("POST", f"/bookings/{pnr}/check-in")


async def rebook(pnr: str, new_run_id: str) -> dict[str, Any]:
    return await _call("POST", f"/bookings/{pnr}/rebook", json={"new_run_id": new_run_id})


async def cancel(pnr: str) -> dict[str, Any]:
    return await _call("DELETE", f"/bookings/{pnr}")
