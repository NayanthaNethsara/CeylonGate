from typing import Any

from cg_common.errors import CGError
from cg_common.web import ActingCitizen
from fastapi import APIRouter
from pydantic import BaseModel

from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session
from cg_gateway.models import A2ARoute
from cg_gateway.repositories import A2ARouteRepository, PartnerRepository
from cg_gateway.services.a2a_routing import (
    CITIZEN_SKILLS,
    SKILL_ACTIONS,
    data_part,
    notify_portal_a2a,
    open_task,
    relay_to_route,
    sync_route,
    with_gateway_metadata,
)
from cg_gateway.services.webhooks import deliver_signed

router = APIRouter()
updates_router = APIRouter()


class TaskUpdateIn(BaseModel):
    task_id: str
    partner_id: str
    skill: str
    case_id: str
    state: str
    status_message: str | None = None


@updates_router.post("/a2a/updates")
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
    rpc: dict[str, Any]


async def _citizen_route(session: Session, task_id: str, owner_id: str) -> A2ARoute:
    route = await A2ARouteRepository(session).get_route(task_id)
    if route is None or route.partner_id != owner_id:
        raise CGError("NOT_FOUND", "Task not found")
    return route


async def _audit_citizen(
    session: Session, owner_id: str, action: str, resource: str, skill: str
) -> None:
    await append_audit(
        session,
        actor_type="citizen",
        actor_id=owner_id,
        on_behalf_of=owner_id,
        action=action,
        resource=resource,
        outcome="allowed",
        details={"skill": skill},
    )


@router.post("/citizen/a2a")
async def citizen_a2a(
    body: CitizenA2AIn, citizen: ActingCitizen, session: Session
) -> dict[str, Any]:
    nic = citizen.id.strip().upper()
    owner_id = citizen.user_ref
    rpc = body.rpc
    method = rpc.get("method")
    params = rpc.get("params") or {}
    if method == "SendMessage":
        message = params.get("message") or {}
        task_id = message.get("taskId")
        if task_id:
            route = await _citizen_route(session, str(task_id), owner_id)
            forwarded = await relay_to_route(session, route, rpc)
            await _audit_citizen(session, owner_id, "a2a.reply", str(task_id), route.skill)
            return forwarded
        skill = str(data_part(message).get("skill", ""))
        if skill not in CITIZEN_SKILLS:
            raise CGError("FORBIDDEN", f"Skill {skill} is not available on the citizen channel")
        meta = {
            "partner_id": owner_id,
            "partner_name": "Citizen Portal",
            "consent_id": None,
            "skill": skill,
            "travellers": [{"token": owner_id, "document_no": nic}],
        }
        forwarded, task = await open_task(
            session,
            with_gateway_metadata(rpc, meta),
            owner_id=owner_id,
            skill=skill,
            consent_id=None,
            push_url=None,
        )
        resource = task["id"] if task else skill
        await _audit_citizen(session, owner_id, SKILL_ACTIONS[skill], resource, skill)
        return forwarded
    if method == "GetTask":
        task_id = str(params.get("id", ""))
        route = await _citizen_route(session, task_id, owner_id)
        forwarded = await relay_to_route(session, route, rpc)
        await _audit_citizen(session, owner_id, "a2a.get_task", task_id, route.skill)
        return forwarded
    raise CGError("VALIDATION_ERROR", f"Method {method} is not offered")


@router.get("/citizen/a2a/tasks")
async def citizen_a2a_tasks(citizen: ActingCitizen, session: Session) -> list[dict[str, Any]]:
    rows = await A2ARouteRepository(session).list_by_owner(citizen.user_ref)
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
