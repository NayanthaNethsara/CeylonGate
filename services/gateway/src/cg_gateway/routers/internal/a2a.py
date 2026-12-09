from typing import Any

from cg_common.errors import CGError
from cg_common.web import ActingCitizen
from fastapi import APIRouter
from pydantic import BaseModel

from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session
from cg_gateway.models import A2ARoute
from cg_gateway.repositories import A2ARouteRepository
from cg_gateway.services.a2a_routing import (
    CITIZEN_SKILLS,
    SKILL_ACTIONS,
    data_part,
    open_task,
    relay_to_route,
    with_gateway_metadata,
)

router = APIRouter()


class CitizenA2AIn(BaseModel):
    rpc: dict[str, Any]


async def _citizen_route(session: Session, task_id: str, owner_id: str) -> A2ARoute:
    route = await A2ARouteRepository(session).get_route(task_id)
    if route is None or route.partner_id != owner_id:
        raise CGError("NOT_FOUND", "Task not found")
    return route


async def _audit_citizen(
    session: Session,
    owner_id: str,
    action: str,
    resource: str,
    skill: str,
    *,
    assisted_by: str | None = None,
) -> None:
    details: dict[str, Any] = {"skill": skill}
    if assisted_by:
        details["assisted_by"] = assisted_by
    await append_audit(
        session,
        actor_type="officer" if assisted_by else "citizen",
        actor_id=assisted_by or owner_id,
        on_behalf_of=owner_id,
        action=action,
        resource=resource,
        outcome="allowed",
        details=details,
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
            await _audit_citizen(
                session,
                owner_id,
                "a2a.reply",
                str(task_id),
                route.skill,
                assisted_by=citizen.assisted_by,
            )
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
        await _audit_citizen(
            session,
            owner_id,
            SKILL_ACTIONS[skill],
            resource,
            skill,
            assisted_by=citizen.assisted_by,
        )
        return forwarded
    if method == "GetTask":
        task_id = str(params.get("id", ""))
        route = await _citizen_route(session, task_id, owner_id)
        forwarded = await relay_to_route(session, route, rpc)
        await _audit_citizen(
            session,
            owner_id,
            "a2a.get_task",
            task_id,
            route.skill,
            assisted_by=citizen.assisted_by,
        )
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
