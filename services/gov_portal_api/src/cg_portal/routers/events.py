from cg_common.auth import verify_token
from cg_common.config import get_settings
from cg_common.events import event_stream
from fastapi import APIRouter, Header, Request
from sse_starlette.sse import EventSourceResponse

from cg_portal.access import permissions_for, staff_for
from cg_portal.db import get_database
from cg_portal.event_access import Viewer, visible_to_staff

router = APIRouter(tags=["events"])


@router.get("/events")
async def staff_events(
    request: Request,
    access_token: str,
    id_token: str | None = None,
    last_event_id: str | None = Header(default=None),
) -> EventSourceResponse:
    """Live events for signed-in staff, limited to what their role and department may see.

    Browsers cannot send headers with EventSource, so the token comes in the query string.
    """
    settings = get_settings()
    principal = await verify_token(access_token, id_token=id_token)
    principal.require_app(settings.wso2_staff_client_id or settings.wso2_ceylongate_client_id)
    async with get_database().session() as session:
        staff = await staff_for(session, principal)
        viewer = Viewer.of(staff, await permissions_for(session, staff))
    return EventSourceResponse(
        event_stream(request, last_event_id, lambda event: visible_to_staff(viewer, event)),
        ping=15,
    )
