from datetime import UTC, datetime
from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.telemetry import current_trace_id
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.metering import record_fee
from cg_gateway.models import A2ARoute
from cg_gateway.repositories import A2ARouteRepository

SKILL_ACTIONS = {
    "eta_application": "immigration.eta_application",
    "group_permit_request": "wildlife.group_permit_request",
}
CITIZEN_SKILLS = {"group_permit_request"}
STATE_NAMES = {
    "TASK_STATE_SUBMITTED": "submitted",
    "TASK_STATE_WORKING": "working",
    "TASK_STATE_INPUT_REQUIRED": "input-required",
    "TASK_STATE_COMPLETED": "completed",
    "TASK_STATE_REJECTED": "rejected",
    "TASK_STATE_FAILED": "failed",
}

A2A_VERSION = "1.0"
_transport: httpx.AsyncBaseTransport | None = None
_portal_transport: httpx.AsyncBaseTransport | None = None


def use_sovereign_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Inject a custom httpx transport for sovereign agent calls in tests."""
    global _transport
    _transport = transport


def use_portal_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Inject a custom httpx transport for gov portal callbacks in tests."""
    global _portal_transport
    _portal_transport = transport


async def forward_sovereign(body: dict[str, Any]) -> dict[str, Any]:
    """Forward a JSON-RPC request to the sovereign agent over the internal network."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(
            base_url=settings.sovereign_agent_url, timeout=60.0, transport=_transport
        ) as client:
            response = await client.post(
                "/a2a",
                json=body,
                headers={
                    "X-Internal-Token": settings.internal_service_token,
                    "A2A-Version": A2A_VERSION,
                },
            )
    except httpx.HTTPError as exc:
        raise CGError("UPSTREAM_ERROR", "The government agent did not respond") from exc
    if not response.is_success:
        raise CGError("UPSTREAM_ERROR", f"Government agent error {response.status_code}")
    return response.json()


async def fetch_agent_card() -> dict[str, Any]:
    """Retrieve the sovereign agent's public A2A agent card."""
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=settings.sovereign_agent_url, timeout=10.0, transport=_transport
    ) as client:
        response = await client.get("/.well-known/agent-card.json")
    if not response.is_success:
        raise CGError("UPSTREAM_ERROR", "Agent card unavailable")
    return response.json()


async def notify_portal_a2a(payload: dict[str, Any]) -> int | None:
    """Push a citizen A2A task update to the government portal API."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(
            base_url=settings.gov_portal_api_url, timeout=10.0, transport=_portal_transport
        ) as client:
            response = await client.post(
                "/internal/citizen/a2a-update",
                json=payload,
                headers={"X-Internal-Token": settings.internal_service_token},
            )
            return response.status_code
    except httpx.HTTPError:
        return None


def rpc_error(rpc_id: Any, error: CGError) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "error": {
            "code": -32000,
            "message": error.message,
            "data": error.to_body(current_trace_id())["error"],
        },
    }


def data_part(message: dict[str, Any]) -> dict[str, Any]:
    for part in message.get("parts", []):
        if isinstance(part.get("data"), dict):
            return part["data"]
    raise CGError("VALIDATION_ERROR", "Send the request as a data part")


def extract_task(rpc: dict[str, Any]) -> dict[str, Any] | None:
    result = rpc.get("result")
    if not isinstance(result, dict):
        return None
    task = result.get("task", result)
    return task if isinstance(task, dict) and "status" in task else None


def status_text(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        if "text" in part:
            return str(part["text"])
    return None


def with_gateway_metadata(rpc: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    """Replace any caller metadata on the RPC message with the gateway's own `cg` block."""
    params = dict(rpc.get("params") or {})
    if "message" in params:
        message = {key: value for key, value in params["message"].items() if key != "metadata"}
        params["message"] = {**message, "metadata": {"cg": meta}}
    return {**rpc, "params": params}


async def open_task(
    session: AsyncSession,
    rpc: dict[str, Any],
    *,
    owner_id: str,
    skill: str,
    consent_id: str | None,
    push_url: str | None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Forward a new task to the sovereign agent and record the route that owns it."""
    forwarded = await forward_sovereign(rpc)
    task = extract_task(forwarded)
    if task is not None:
        route = A2ARoute(
            task_id=task["id"],
            partner_id=owner_id,
            consent_id=consent_id,
            skill=skill,
            status="submitted",
            push_url=push_url,
        )
        repo = A2ARouteRepository(session)
        repo.add_route(route)
        await repo.commit()
        await sync_route(
            session, route, STATE_NAMES.get(task["status"]["state"], "working"), status_text(task)
        )
    return forwarded, task


async def relay_to_route(
    session: AsyncSession, route: A2ARoute, rpc: dict[str, Any]
) -> dict[str, Any]:
    """Forward a follow-up call on an existing task and sync the route's state."""
    forwarded = await forward_sovereign(
        with_gateway_metadata(rpc, {"partner_id": route.partner_id})
    )
    task = extract_task(forwarded)
    if task is not None:
        await sync_route(
            session,
            route,
            STATE_NAMES.get(task["status"]["state"], route.status),
            status_text(task),
        )
    return forwarded


async def sync_route(
    session: AsyncSession,
    route: A2ARoute,
    state: str,
    message: str | None,
) -> None:
    """Persist A2A route state, record completion fees, and publish SSE events."""
    route.status = state
    route.status_message = message
    if state in ("completed", "rejected", "failed"):
        route.completed_at = datetime.now(UTC)
    billable = state == "completed" and not route.billed and not route.partner_id.startswith("usr_")
    if billable:
        route.billed = True
    await session.commit()
    if billable:
        await record_fee(
            session,
            partner_id=route.partner_id,
            channel="partner",
            action=SKILL_ACTIONS[route.skill],
            ref_id=route.task_id,
        )
    await publish_event(
        "case.updated",
        {
            "partner_id": route.partner_id,
            "task_id": route.task_id,
            "state": state,
            "skill": route.skill,
        },
    )
