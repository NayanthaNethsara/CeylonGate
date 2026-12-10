import json
from typing import Any

from fastapi import APIRouter, Request

from cg_hotel.errors import HotelError
from cg_hotel.planner import apply_booking_event, update_task_from_webhook
from cg_hotel.signing import verify_detached_signature

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks/ceylongate")
async def receive_webhook(request: Request) -> dict[str, Any]:
    body = await request.body()
    await verify_detached_signature(body, request.headers.get("x-cg-signature"))
    try:
        event = json.loads(body.decode())
    except ValueError as exc:
        raise HotelError("VALIDATION_ERROR", "Webhook body must be JSON") from exc
    data = event.get("data", {})
    task_id = data.get("task_id")
    updated = False
    if event.get("type") == "task.updated" and task_id:
        updated = update_task_from_webhook(
            str(task_id),
            str(data.get("state", "working")),
            data.get("status_message"),
        )
    if event.get("type") in ("booking.disrupted", "booking.restored", "refund.decided"):
        updated = apply_booking_event(str(event["type"]), data)
    return {"received": True, "event_type": event.get("type"), "updated": updated}
