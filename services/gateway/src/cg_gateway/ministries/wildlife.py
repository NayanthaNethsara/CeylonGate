"""Department of Wildlife Conservation: parks, safari permits, group requests and refunds."""

from datetime import date, time
from typing import Any, Literal

from cg_gateway.ministries.client import call, query


async def _call(method: str, path: str, **kwargs: Any) -> Any:
    return await call("wildlife", method, f"/wildlife{path}", **kwargs)


async def parks() -> list[dict[str, Any]]:
    return await _call("GET", "/parks")


async def park_status(park: str, on: date | str | None = None) -> list[dict[str, Any]]:
    return await _call("GET", f"/parks/{park}/status", params=query(date=on))


async def set_block_status(
    block_id: str,
    status: Literal["open", "closed"],
    closed_from: date | None = None,
    closed_to: date | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    return await _call(
        "POST",
        f"/blocks/{block_id}/status",
        json={
            "status": status,
            "closed_from": closed_from.isoformat() if closed_from else None,
            "closed_to": closed_to.isoformat() if closed_to else None,
            "reason": reason,
        },
    )


async def slots(
    *, park: str | None = None, on: date | str | None = None, block: str | None = None
) -> list[dict[str, Any]]:
    return await _call("GET", "/slots", params=query(park=park, date=on, block=block))


async def permits(status: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
    return await _call("GET", "/permits", params=query(status=status, limit=limit))


async def issue_permit(
    slot_id: str,
    pax: int,
    travellers: list[str],
    channel: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "slot_id": slot_id,
        "pax": pax,
        "travellers": travellers,
        "channel": channel,
    }
    if idempotency_key:
        body["idempotency_key"] = idempotency_key
    return await _call("POST", "/permits", json=body)


async def affected_permits(block: str, date_from: date, date_to: date) -> dict[str, Any]:
    return await _call(
        "GET",
        "/permits/affected",
        params=query(block=block, date_from=date_from, date_to=date_to),
    )


async def permit(permit_no: str) -> dict[str, Any]:
    return await _call("GET", f"/permits/{permit_no}")


async def reschedule_permit(permit_no: str, new_slot_id: str) -> dict[str, Any]:
    return await _call(
        "POST", f"/permits/{permit_no}/reschedule", json={"new_slot_id": new_slot_id}
    )


async def cancel_permit(permit_no: str) -> dict[str, Any]:
    return await _call("DELETE", f"/permits/{permit_no}")


async def request_group(block_id: str, on: date, jeeps: int, start_time: time) -> dict[str, Any]:
    return await _call(
        "POST",
        "/group-requests",
        json={
            "block_id": block_id,
            "date": on.isoformat(),
            "jeeps": jeeps,
            "start_time": start_time.isoformat(),
        },
    )


async def group_request(request_id: str) -> dict[str, Any]:
    return await _call("GET", f"/group-requests/{request_id}")


async def decide_group_request(
    request_id: str,
    status: Literal["approved", "counter_offered", "accepted", "rejected"],
    decided_start_time: time | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"status": status}
    if decided_start_time is not None:
        body["decided_start_time"] = decided_start_time.isoformat()
    return await _call("PATCH", f"/group-requests/{request_id}", json=body)


async def refunds(status: str | None = None) -> list[dict[str, Any]]:
    return await _call("GET", "/refunds", params=query(status=status))


async def refund(refund_id: str) -> dict[str, Any]:
    return await _call("GET", f"/refunds/{refund_id}")


async def request_refund(permit_no: str, reason: str) -> dict[str, Any]:
    return await _call("POST", "/refunds", json={"permit_no": permit_no, "reason": reason})


async def decide_refund(
    refund_id: str, status: Literal["approved", "rejected"], decided_by: str
) -> dict[str, Any]:
    return await _call(
        "PATCH", f"/refunds/{refund_id}", json={"status": status, "approved_by": decided_by}
    )
