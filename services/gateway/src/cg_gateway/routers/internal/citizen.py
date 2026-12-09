from typing import Any, Literal

from cg_common.auth import Principal
from cg_common.web import ActingCitizen
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.invoke import invoke_tool
from cg_gateway.ministries import citizens

router = APIRouter(prefix="/citizen")


class CitizenToolIn(BaseModel):
    args: dict[str, Any] = Field(default_factory=dict)


@router.post("/tools/{tool}")
async def citizen_tool(tool: str, body: CitizenToolIn, citizen: ActingCitizen) -> dict[str, Any]:
    nic = citizen.id.strip().upper()
    principal = Principal(
        kind="user",
        subject=nic,
        user_ref=citizen.user_ref,
        assisted_by=citizen.assisted_by,
        scopes=set(),
        channel="citizen",
    )
    args = dict(body.args)
    if tool.endswith(("book_seats", "book_permit")) and not args.get("travellers"):
        args["travellers"] = [nic]
    return await invoke_tool(tool, args, principal)


@router.get("/profile")
async def citizen_record(citizen: ActingCitizen) -> dict[str, Any]:
    return await citizens.record(citizen.id)


@router.get("/alerts")
async def citizen_alerts(
    citizen: ActingCitizen, include_acknowledged: bool = False
) -> list[dict[str, Any]]:
    return await citizens.alerts(citizen.id, include_acknowledged)


@router.post("/alerts/{alert_id}/ack")
async def citizen_alert_ack(alert_id: str, citizen: ActingCitizen) -> dict[str, Any]:
    return await citizens.acknowledge_alert(citizen.id, alert_id)


class CitizenPreferencesIn(BaseModel):
    preferred_language: Literal["si", "ta", "en"]


@router.patch("/profile")
async def citizen_update_profile(
    body: CitizenPreferencesIn, citizen: ActingCitizen
) -> dict[str, Any]:
    return await citizens.update_preferences(citizen.id, body.preferred_language)


@router.post("/companions")
async def citizen_add_companion(body: dict[str, Any], citizen: ActingCitizen) -> dict[str, Any]:
    return await citizens.add_companion(citizen.id, body)
