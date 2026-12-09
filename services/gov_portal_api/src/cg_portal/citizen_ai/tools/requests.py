from typing import Any

from cg_portal.citizen_ai.requests import find_request, list_requests, request_view
from cg_portal.citizen_ai.tools.context import ToolContext


def _public(view: dict[str, Any]) -> dict[str, Any]:
    """A request as the assistant may quote it: no internal row ID, dates as text."""
    return {
        "ref": view["ref"],
        "kind": view["kind"],
        "title": view["title"],
        "state": view["state"],
        "waiting_on": view["waiting_on"],
        "status_message": view["status_message"],
        "detail": view["detail"],
        "last_change": view["updated_at"].isoformat(),
        "closed": view["closed_at"] is not None,
    }


def build_request_tools(ctx: ToolContext) -> list[Any]:
    """Tools for the citizen's requests that wait on someone: group safaris and refunds."""

    async def list_my_requests() -> dict[str, Any]:
        """List the citizen's open and recently closed requests (group safari permits and
        closure refunds), each with its state, who it waits on, and when it last changed."""
        ctx.trace.append({"name": "citizen.requests", "kind": "mcp_resource"})
        tasks = await list_requests(ctx.owner_ref)
        return {"requests": [_public(request_view(task)) for task in tasks]}

    async def check_request(ref: str) -> dict[str, Any]:
        """Look up one of the citizen's requests by its reference (a task ID or refund ID)."""
        ctx.trace.append({"name": "citizen.request", "kind": "mcp_resource"})
        task = await find_request(ctx.owner_ref, ref.strip())
        if task is None:
            return {"error": "NOT_FOUND", "message": "No request with that reference."}
        return _public(request_view(task))

    return [list_my_requests, check_request]
