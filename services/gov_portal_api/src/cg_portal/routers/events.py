import json
from collections.abc import AsyncIterator

from cg_common.auth import verify_token
from cg_common.cache import get_cache
from cg_common.events import EVENTS_CHANNEL
from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from cg_portal.access import staff_for
from cg_portal.db import get_database

router = APIRouter(tags=["events"])


@router.get("/events")
async def staff_events(request: Request, access_token: str) -> EventSourceResponse:
    principal = await verify_token(access_token)
    async with get_database().session() as session:
        await staff_for(session, principal)

    async def stream() -> AsyncIterator[dict[str, str]]:
        async for event in get_cache().subscribe(EVENTS_CHANNEL):
            if await request.is_disconnected():
                break
            yield {"event": event["type"], "data": json.dumps(event, default=str)}

    return EventSourceResponse(stream(), ping=15)
