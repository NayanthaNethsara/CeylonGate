from typing import Any

from cg_common.auth import Principal, verify_token
from cg_common.errors import CGError
from fastapi import APIRouter, Request
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.db import get_database
from cg_gateway.models import A2ARoute
from cg_gateway.pipeline import ACTIONS, CallContext, run_pipeline
from cg_gateway.pipeline.checks import live_key, require_resource_audience, resolve_partner_id
from cg_gateway.repositories import A2ARouteRepository, PartnerRepository
from cg_gateway.services.a2a_routing import (
    SKILL_ACTIONS,
    data_part,
    fetch_agent_card,
    open_task,
    relay_to_route,
    rpc_error,
    with_gateway_metadata,
)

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
    data = data_part(body["params"]["message"])
    skill = str(data.get("skill"))
    action_name = SKILL_ACTIONS.get(skill)
    if action_name is None:
        raise CGError(
            "VALIDATION_ERROR", "Unknown skill; use eta_application or group_permit_request"
        )
    organiser = data.get("organiser")
    tokens = [str(token) for token in data.get("travellers") or ([organiser] if organiser else [])]
    ctx = CallContext(
        principal=principal,
        action=ACTIONS[action_name],
        resource=skill,
        params={
            "travellers": tokens,
            "pax": max(1, len(tokens)),
            "block_id": data.get("block"),
            "date": data.get("date"),
        },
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
            "skill": skill,
            "travellers": [
                {"token": token, "document_no": document}
                for token, document in zip(tokens, call.traveller_ids, strict=True)
            ],
        }
        rpc, task = await open_task(
            inner,
            with_gateway_metadata(body, meta),
            owner_id=partner.id,
            skill=skill,
            consent_id=call.consent_id,
            push_url=partner.webhook_url,
        )
        return {"ref": task["id"] if task else None, "rpc": rpc}

    result = await run_pipeline(session, ctx, execute)
    return result["rpc"]


async def _follow_up(
    session: AsyncSession, principal: Principal, body: dict[str, Any], task_id: str, action: str
) -> dict[str, Any]:
    route = await _owned_route(session, task_id, principal)
    rpc = await relay_to_route(session, route, body)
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


async def _optional_principal(request: Request) -> Principal | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    try:
        return await verify_token(header.split(" ", 1)[1].strip())
    except CGError:
        return None


@router.post("/a2a/sovereign")
async def a2a_sovereign(request: Request) -> dict[str, Any]:
    body = await request.json()
    rpc_id = body.get("id")
    method = body.get("method")
    principal = await _optional_principal(request)
    async with get_database().session() as session:
        try:
            if method == "SendMessage":
                task_id = body.get("params", {}).get("message", {}).get("taskId")
                if not task_id:
                    return await _new_task(
                        session,
                        principal,
                        body,
                        request.headers.get("x-cg-consent"),
                        request.headers.get("x-cg-environment", "production"),
                    )
                if principal is None:
                    raise CGError("UNAUTHENTICATED", "Bearer token required")
                return await _follow_up(session, principal, body, task_id, "a2a.reply")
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
