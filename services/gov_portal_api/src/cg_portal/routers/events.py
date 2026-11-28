from cg_common.auth import verify_token
from cg_common.config import get_settings
from cg_common.events import event_stream
from fastapi import APIRouter, Header, Request
from sse_starlette.sse import EventSourceResponse

from cg_portal.access import staff_for
from cg_portal.db import get_database

router = APIRouter(tags=["events"])


@router.get("/events")
async def staff_events(
    request: Request,
    access_token: str,
    id_token: str | None = None,
    last_event_id: str | None = Header(default=None),
) -> EventSourceResponse:
    settings = get_settings()
    principal = await verify_token(access_token, id_token=id_token)
    principal.require_app(settings.wso2_staff_client_id or settings.wso2_ceylongate_client_id)
    async with get_database().session() as session:
        await staff_for(session, principal)
    return EventSourceResponse(event_stream(request, last_event_id, lambda _event: True), ping=15)
