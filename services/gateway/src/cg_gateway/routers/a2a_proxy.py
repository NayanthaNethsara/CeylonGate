from typing import Any

from cg_common.auth import Principal, verify_token
from cg_common.errors import CGError
from cg_common.ids import user_ref
from cg_common.web import InternalOnly
from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session, get_database
from cg_gateway.models import A2ARoute
from cg_gateway.pipeline import ACTIONS, CallContext, run_pipeline
from cg_gateway.pipeline.checks import live_key, require_resource_audience, resolve_partner_id
from cg_gateway.repositories import A2ARouteRepository, PartnerRepository
from cg_gateway.services.a2a_routing import (
    CITIZEN_SKILLS,
    SKILL_ACTIONS,
    STATE_NAMES,
    data_part,
    extract_task,
    fetch_agent_card,
    forward_sovereign,
    notify_portal_a2a,
    rpc_error,
    status_text,
    sync_route,
    use_portal_transport,
    use_sovereign_transport,
)
from cg_gateway.services.webhooks import deliver_signed

router = APIRouter(tags=["a2a"])


async def _owned_route(session: AsyncSession, task_id: str, principal: Principal) -> A2ARoute:
    require_resource_audience(principal)
    await resolve_partner_id(session, principal)
    if not principal.partner_id:
        raise CGError("FORBIDDEN", "This token is not issued to a registered partner")
    await live_key(session, principal)
    route = await A2ARouteRepository(session).get_route(task_id)
    if route is None or route.partner_id != principal.partner_id:
        raise CGError("NOT_FOUND", "Task not found")
    partner = await PartnerRepository(session).get_partner(route.partner_id)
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
    data = data_part(message)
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
        rpc = await forward_sovereign(forwarded)
        task = extract_task(rpc)
        if task is None:
            return {"ref": None, "rpc": rpc}
        inner_repo = A2ARouteRepository(inner)
        route = A2ARoute(
            task_id=task["id"],
            partner_id=partner.id,
            consent_id=call.consent_id,
            skill=str(data.get("skill")),
            status="submitted",
            push_url=partner.webhook_url,
        )
        inner_repo.add_route(route)
        await inner_repo.commit()
        await sync_route(
            inner, route, STATE_NAMES.get(task["status"]["state"], "working"), status_text(task)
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
    rpc = await forward_sovereign({**body, "params": params})
    task = extract_task(rpc)
    if task is not None:
        await sync_route(
            session,
            route,
            STATE_NAMES.get(task["status"]["state"], route.status),
            status_text(task),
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
            return rpc_error(rpc_id, error)


@router.get("/.well-known/agent-card.json")
async def agent_card() -> dict[str, Any]:
    return await fetch_agent_card()


class TaskUpdateIn(BaseModel):
    task_id: str
    partner_id: str
    skill: str
    case_id: str
    state: str
    status_message: str | None = None


@router.post("/internal/a2a/updates", dependencies=[InternalOnly])
async def task_update(body: TaskUpdateIn, session: Session) -> dict[str, Any]:
    route = await A2ARouteRepository(session).get_route(body.task_id)
    if route is None or route.partner_id != body.partner_id:
        raise CGError("NOT_FOUND", "Task route not found")
    await sync_route(session, route, body.state, body.status_message)
    delivered = None
    if route.partner_id.startswith("usr_"):
        delivered = await notify_portal_a2a(
            {
                "user_ref": route.partner_id,
                "task_id": body.task_id,
                "skill": body.skill,
                "case_id": body.case_id,
                "state": body.state,
                "status_message": body.status_message,
            }
        )
    else:
        partner = await PartnerRepository(session).get_partner(route.partner_id)
        if partner is not None and partner.webhook_url:
            delivery = await deliver_signed(
                session,
                partner,
                "task.updated",
                {
                    "task_id": body.task_id,
                    "state": body.state,
                    "status_message": body.status_message,
                },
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


class CitizenA2AIn(BaseModel):
    nic: str
    rpc: dict[str, Any]


@router.post("/internal/citizen/a2a", dependencies=[InternalOnly])
async def citizen_a2a(body: CitizenA2AIn, session: Session) -> dict[str, Any]:
    nic = body.nic.strip().upper()
    owner_id = user_ref(nic)
    rpc = body.rpc
    method = rpc.get("method")
    if method == "SendMessage":
        params = dict(rpc.get("params") or {})
        message = dict(params.get("message") or {})
        task_id = message.get("taskId")
        if not task_id:
            data = data_part(message)
            skill = str(data.get("skill", ""))
            if skill not in CITIZEN_SKILLS:
                raise CGError("FORBIDDEN", f"Skill {skill} is not available on the citizen channel")
            meta = {
                "partner_id": owner_id,
                "partner_name": "Citizen Portal",
                "consent_id": None,
                "skill": skill,
                "travellers": [{"token": owner_id, "document_no": nic}],
            }
            forwarded = {
                **rpc,
                "params": {**params, "message": {**message, "metadata": {"cg": meta}}},
            }
            forwarded_rpc = await forward_sovereign(forwarded)
            task = extract_task(forwarded_rpc)
            if task is not None:
                route_repo = A2ARouteRepository(session)
                route = A2ARoute(
                    task_id=task["id"],
                    partner_id=owner_id,
                    consent_id=None,
                    skill=skill,
                    status="submitted",
                    push_url=None,
                )
                route_repo.add_route(route)
                await route_repo.commit()
                await sync_route(
                    session,
                    route,
                    STATE_NAMES.get(task["status"]["state"], "working"),
                    status_text(task),
                )
            await append_audit(
                session,
                actor_type="citizen",
                actor_id=owner_id,
                on_behalf_of=owner_id,
                action=SKILL_ACTIONS[skill],
                resource=task["id"] if task else skill,
                outcome="allowed",
                details={"skill": skill},
            )
            return forwarded_rpc
        route = await A2ARouteRepository(session).get_route(str(task_id))
        if route is None or route.partner_id != owner_id:
            raise CGError("NOT_FOUND", "Task not found")
        clean_message = {key: value for key, value in message.items() if key != "metadata"}
        clean_message["metadata"] = {"cg": {"partner_id": owner_id}}
        forwarded_rpc = await forward_sovereign(
            {**rpc, "params": {**params, "message": clean_message}}
        )
        task = extract_task(forwarded_rpc)
        if task is not None:
            await sync_route(
                session,
                route,
                STATE_NAMES.get(task["status"]["state"], route.status),
                status_text(task),
            )
        await append_audit(
            session,
            actor_type="citizen",
            actor_id=owner_id,
            on_behalf_of=owner_id,
            action="a2a.reply",
            resource=str(task_id),
            outcome="allowed",
            details={"skill": route.skill},
        )
        return forwarded_rpc
    if method == "GetTask":
        task_id = str((rpc.get("params") or {}).get("id", ""))
        route = await A2ARouteRepository(session).get_route(task_id)
        if route is None or route.partner_id != owner_id:
            raise CGError("NOT_FOUND", "Task not found")
        forwarded_rpc = await forward_sovereign(rpc)
        task = extract_task(forwarded_rpc)
        if task is not None:
            await sync_route(
                session,
                route,
                STATE_NAMES.get(task["status"]["state"], route.status),
                status_text(task),
            )
        await append_audit(
            session,
            actor_type="citizen",
            actor_id=owner_id,
            on_behalf_of=owner_id,
            action="a2a.get_task",
            resource=task_id,
            outcome="allowed",
            details={"skill": route.skill},
        )
        return forwarded_rpc
    raise CGError("VALIDATION_ERROR", f"Method {method} is not offered")


@router.get("/internal/citizen/a2a/tasks", dependencies=[InternalOnly])
async def citizen_a2a_tasks(nic: str, session: Session) -> list[dict[str, Any]]:
    owner_id = user_ref(nic.strip().upper())
    rows = await A2ARouteRepository(session).list_by_owner(owner_id)
    return [
        {
            "task_id": row.task_id,
            "skill": row.skill,
            "status": row.status,
            "status_message": row.status_message,
            "created_at": row.created_at,
            "completed_at": row.completed_at,
        }
        for row in rows
    ]


__all__ = ["router", "use_portal_transport", "use_sovereign_transport"]
