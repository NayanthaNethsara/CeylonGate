from collections.abc import AsyncIterator
from typing import Any

from cg_common.auth import verify_token
from cg_common.cache import get_cache
from cg_common.events import event_stream
from cg_common.web import bearer_token
from fastapi import APIRouter, Header, Request
from sse_starlette.sse import EventSourceResponse

from cg_gateway.db import Session
from cg_gateway.pipeline.checks import live_partner_agent

router = APIRouter(tags=["events"])

PUBLIC_EVENTS = {"state.changed", "service.paused", "service.resumed"}


def visible_to_partner(event: dict[str, Any], partner_id: str) -> bool:
    if event["type"] in PUBLIC_EVENTS:
        return True
    return event.get("data", {}).get("partner_id") == partner_id


@router.get("/events")
async def partner_events(
    request: Request,
    session: Session,
    authorization: str | None = Header(default=None),
    last_event_id: str | None = Header(default=None),
) -> EventSourceResponse:
    """Live events for a partner agent. The token goes in the Authorization header, not the URL."""
    principal = await verify_token(bearer_token(authorization))
    partner = await live_partner_agent(session, principal)
    partner_id = partner.id

    async def stream() -> AsyncIterator[dict[str, str]]:
        events = event_stream(request, last_event_id, lambda e: visible_to_partner(e, partner_id))
        async for item in events:
            if await get_cache().revocation_get(partner_id):
                return
            yield item

    return EventSourceResponse(stream(), ping=15)
