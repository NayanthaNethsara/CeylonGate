from typing import Any

from cg_common.auth import verify_token
from cg_common.errors import CGError
from cg_common.events import event_stream
from fastapi import APIRouter, Header, Request
from sse_starlette.sse import EventSourceResponse

router = APIRouter(tags=["events"])

PUBLIC_EVENTS = {"state.changed", "service.paused", "service.resumed"}


def visible_to_partner(event: dict[str, Any], partner_id: str) -> bool:
    if event["type"] in PUBLIC_EVENTS:
        return True
    return event.get("data", {}).get("partner_id") == partner_id


@router.get("/events")
async def partner_events(
    request: Request,
    access_token: str | None = None,
    last_event_id: str | None = Header(default=None),
) -> EventSourceResponse:
    header = request.headers.get("authorization", "")
    token = access_token or (header.split(" ", 1)[1] if " " in header else "")
    principal = await verify_token(token)
    if not principal.partner_id:
        raise CGError("FORBIDDEN", "Partner agents only; government views use the portal API")
    partner_id = principal.partner_id
    return EventSourceResponse(
        event_stream(request, last_event_id, lambda event: visible_to_partner(event, partner_id)),
        ping=15,
    )
