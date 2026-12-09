import json
import secrets
from typing import Any

from cg_common.cache import get_cache
from cg_common.errors import CGError
from cg_common.events import event_stream
from fastapi import APIRouter, Header, Query, Request
from sse_starlette.sse import EventSourceResponse

from cg_portal.access import CurrentStaff, permissions_for
from cg_portal.db import Session
from cg_portal.event_access import Viewer, visible_to_staff
from cg_portal.models import Staff

router = APIRouter(tags=["events"])

SSE_TICKET_TTL_SECONDS = 30
SSE_TICKET_PREFIX = "sse:ticket:"


@router.post("/events/ticket")
async def issue_event_ticket(staff: CurrentStaff) -> dict[str, Any]:
    """Issue a short-lived, single-use ticket so browsers do not put bearer tokens in EventSource URLs."""
    ticket = secrets.token_urlsafe(32)
    payload = json.dumps({"staff_id": staff.id})
    await get_cache().client().set(
        f"{SSE_TICKET_PREFIX}{ticket}", payload, ex=SSE_TICKET_TTL_SECONDS
    )
    return {"ticket": ticket, "expires_in": SSE_TICKET_TTL_SECONDS}


@router.get("/events")
async def staff_events(
    request: Request,
    session: Session,
    ticket: str = Query(min_length=1),
    last_event_id: str | None = Header(default=None),
) -> EventSourceResponse:
    """Live events for signed-in staff, limited to what their role and department may see.

    Browsers cannot send headers with EventSource, so authentication uses a single-use ticket
    from POST /events/ticket instead of placing the access token in the query string.
    """
    raw = await get_cache().client().getdel(f"{SSE_TICKET_PREFIX}{ticket}")
    if raw is None:
        raise CGError("UNAUTHENTICATED", "Invalid or expired event stream ticket")
    staff = await session.get(Staff, json.loads(raw)["staff_id"])
    if staff is None or staff.status == "suspended":
        raise CGError("FORBIDDEN", "Staff account is not active")
    viewer = Viewer.of(staff, await permissions_for(session, staff))
    return EventSourceResponse(
        event_stream(request, last_event_id, lambda event: visible_to_staff(viewer, event)),
        ping=15,
    )
