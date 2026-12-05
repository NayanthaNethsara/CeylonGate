"""Officer MCP endpoint: an officer's AI client connects here with their staff sign-in.

The portal checks the sign-in and the officer's operations permission, then forwards the MCP
request to the gateway's officer tools with the officer's signed identity. The gateway decides
which tools the officer's department may use and audits every change.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from cg_portal.access import Grant, requires
from cg_portal.clients import forward_to_gateway

router = APIRouter(tags=["officer mcp"])
Operator = Annotated[Grant, Depends(requires("publish_field_update"))]
FORWARDED = ("content-type", "accept", "mcp-protocol-version")


@router.post("/mcp/officer")
async def officer_mcp(request: Request, grant: Operator) -> Response:
    headers = {name: request.headers[name] for name in FORWARDED if name in request.headers}
    upstream = await forward_to_gateway(
        "/internal/mcp/", grant.actor, await request.body(), headers
    )
    return Response(
        upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type"),
    )
