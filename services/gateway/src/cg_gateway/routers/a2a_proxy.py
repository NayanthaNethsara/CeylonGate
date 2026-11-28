from datetime import UTC, datetime
from typing import Any

import httpx
from cg_common.auth import Principal, verify_token
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.telemetry import current_trace_id
from cg_common.web import InternalOnly
from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session, get_database
from cg_gateway.metering import record_fee
from cg_gateway.models import A2ARoute, Partner
from cg_gateway.pipeline import ACTIONS, CallContext, run_pipeline
from cg_gateway.pipeline.checks import live_key, require_resource_audience, resolve_partner_id
from cg_gateway.routers.partner_portal import deliver_signed

router = APIRouter(tags=["a2a"])

SKILL_ACTIONS = {
    "eta_application": "immigration.eta_application",
    "group_permit_request": "wildlife.group_permit_request",
}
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


def use_sovereign_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


async def _forward(body: dict[str, Any]) -> dict[str, Any]:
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


def _rpc_error(rpc_id: Any, error: CGError) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "error": {
            "code": -32000,
            "message": error.message,
            "data": error.to_body(current_trace_id())["error"],
        },
    }


def _data_part(message: dict[str, Any]) -> dict[str, Any]:
    for part in message.get("parts", []):
        if isinstance(part.get("data"), dict):
            return part["data"]
    raise CGError("VALIDATION_ERROR", "Send the request as a data part")


def _task(rpc: dict[str, Any]) -> dict[str, Any] | None:
    result = rpc.get("result")
    if not isinstance(result, dict):
        return None
    task = result.get("task", result)
    return task if isinstance(task, dict) and "status" in task else None


async def sync_route(
    session: AsyncSession,
    route: A2ARoute,
    state: str,
    message: str | None,
) -> None:
    route.status = state
    route.status_message = message
    if state in ("completed", "rejected", "failed"):
        route.completed_at = datetime.now(UTC)
    billable = state == "completed" and not route.billed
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


def _status_text(task: dict[str, Any]) -> str | None:
    for part in task.get("status", {}).get("message", {}).get("parts", []):
        if "text" in part:
            return str(part["text"])
    return None


async def _owned_route(session: AsyncSession, task_id: str, principal: Principal) -> A2ARoute:
    require_resource_audience(principal)
    await resolve_partner_id(session, principal)
    if not principal.partner_id:
        raise CGError("FORBIDDEN", "This token is not issued to a registered partner")
    await live_key(session, principal)
    route = await session.get(A2ARoute, task_id)
    if route is None or route.partner_id != principal.partner_id:
        raise CGError("NOT_FOUND", "Task not found")
    partner = await session.get(Partner, route.partner_id)
    if partner is None or partner.status != "active":
        raise CGError("PARTNER_REVOKED", "This partner's access has been switched off")
    return route


async def _new_task(
    session: AsyncSession,
    principal: Principal | None,
    body: dict[str, Any],
    consent: str | None,
    environment: str,
) -> dict[str, Any]:
    message = body["params"]["message"]
    data = _data_part(message)
    action_name = SKILL_ACTIONS.get(str(data.get("skill")))
    if action_name is None:
        raise CGError(
            "VALIDATION_ERROR", "Unknown skill; use eta_application or group_permit_request"
        )
    organiser = data.get("organiser")
    tokens = [str(token) for token in data.get("travellers") or ([organiser] if organiser else [])]
    params = {
        "travellers": tokens,
        "pax": max(1, len(tokens)),
        "block_id": data.get("block"),
        "date": data.get("date"),
    }
    ctx = CallContext(
        principal=principal,
        action=ACTIONS[action_name],
        resource=str(data.get("skill")),
        params=params,
        consent_id=consent,
        environment=environment,
    )

    async def execute(inner: AsyncSession, call: CallContext) -> dict[str, Any]:
        partner = call.partner
        assert partner is not None
        meta = {
            "partner_id": partner.id,
            "partner_name": partner.name,
            "consent_id": call.consent_id,
            "skill": data.get("skill"),
            "travellers": [
                {"token": token, "document_no": document}
                for token, document in zip(tokens, call.traveller_ids, strict=True)
            ],
        }
        forwarded = {
            **body,
            "params": {**body["params"], "message": {**message, "metadata": {"cg": meta}}},
        }
        rpc = await _forward(forwarded)
        task = _task(rpc)
        if task is None:
            return {"ref": None, "rpc": rpc}
        route = A2ARoute(
            task_id=task["id"],
            partner_id=partner.id,
            consent_id=call.consent_id,
            skill=str(data.get("skill")),
            status="submitted",
            push_url=partner.webhook_url,
        )
        inner.add(route)
        await inner.commit()
        await sync_route(
            inner, route, STATE_NAMES.get(task["status"]["state"], "working"), _status_text(task)
        )
        return {"ref": task["id"], "rpc": rpc}

    result = await run_pipeline(session, ctx, execute)
    return result["rpc"]


async def _follow_up(
    session: AsyncSession, principal: Principal, body: dict[str, Any], task_id: str, action: str
) -> dict[str, Any]:
    route = await _owned_route(session, task_id, principal)
    params = dict(body.get("params", {}))
    if "message" in params:
        message = {key: value for key, value in params["message"].items() if key != "metadata"}
        message["metadata"] = {"cg": {"partner_id": route.partner_id}}
        params["message"] = message
    rpc = await _forward({**body, "params": params})
    task = _task(rpc)
    if task is not None:
        await sync_route(
            session,
            route,
            STATE_NAMES.get(task["status"]["state"], route.status),
            _status_text(task),
        )
    await append_audit(
        session,
        actor_type="partner_agent",
        actor_id=route.partner_id,
        on_behalf_of=principal.user_ref,
        action=action,
        resource=task_id,
        outcome="allowed",
        details={"skill": route.skill},
    )
    return rpc


@router.post("/a2a/sovereign")
async def a2a_sovereign(request: Request) -> dict[str, Any]:
    body = await request.json()
    rpc_id = body.get("id")
    method = body.get("method")
    header = request.headers.get("authorization", "")
    try:
        principal = (
            await verify_token(header.split(" ", 1)[1].strip())
            if header.lower().startswith("bearer ")
            else None
        )
    except CGError:
        principal = None
    async with get_database().session() as session:
        try:
            if method == "SendMessage":
                message = body.get("params", {}).get("message", {})
                task_id = message.get("taskId")
                if task_id:
                    if principal is None:
                        raise CGError("UNAUTHENTICATED", "Bearer token required")
                    return await _follow_up(session, principal, body, task_id, "a2a.reply")
                return await _new_task(
                    session,
                    principal,
                    body,
                    request.headers.get("x-cg-consent"),
                    request.headers.get("x-cg-environment", "production"),
                )
            if method == "GetTask":
                if principal is None:
                    raise CGError("UNAUTHENTICATED", "Bearer token required")
                task_id = str(body.get("params", {}).get("id", ""))
                return await _follow_up(session, principal, body, task_id, "a2a.get_task")
            raise CGError("VALIDATION_ERROR", f"Method {method} is not offered")
        except CGError as error:
            return _rpc_error(rpc_id, error)


@router.get("/.well-known/agent-card.json")
async def agent_card() -> dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=settings.sovereign_agent_url, timeout=10.0, transport=_transport
    ) as client:
        response = await client.get("/.well-known/agent-card.json")
    if not response.is_success:
        raise CGError("UPSTREAM_ERROR", "Agent card unavailable")
    return response.json()


class TaskUpdateIn(BaseModel):
    task_id: str
    partner_id: str
    skill: str
    case_id: str
    state: str
    status_message: str | None = None


@router.post("/internal/a2a/updates", dependencies=[InternalOnly])
async def task_update(body: TaskUpdateIn, session: Session) -> dict[str, Any]:
    route = await session.get(A2ARoute, body.task_id)
    if route is None or route.partner_id != body.partner_id:
        raise CGError("NOT_FOUND", "Task route not found")
    await sync_route(session, route, body.state, body.status_message)
    partner = await session.get(Partner, route.partner_id)
    delivered = None
    if partner is not None and partner.webhook_url:
        delivery = await deliver_signed(
            session,
            partner,
            "task.updated",
            {"task_id": body.task_id, "state": body.state, "status_message": body.status_message},
        )
        delivered = delivery.status_code
    await append_audit(
        session,
        actor_type="system",
        actor_id="sovereign-agent",
        action="a2a.task_updated",
        resource=body.task_id,
        outcome="allowed",
        details={"state": body.state, "case_id": body.case_id, "skill": body.skill},
    )
    return {"task_id": body.task_id, "state": body.state, "push_status": delivered}
