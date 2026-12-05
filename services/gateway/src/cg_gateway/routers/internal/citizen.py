from typing import Any

from cg_common.auth import Principal
from cg_common.web import ActingCitizen
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.invoke import invoke_tool
from cg_gateway.sandbox import sandbox_call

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
        scopes=set(),
        channel="citizen",
        token_id=f"citizen:{nic}",
    )
    args = dict(body.args)
    if tool.endswith(("book_seats", "book_permit")) and not args.get("travellers"):
        args["travellers"] = [nic]
    return await invoke_tool(tool, args, principal)


def _record(citizen: ActingCitizen) -> str:
    return f"/citizens/{citizen.id.strip().upper()}"


@router.get("/profile")
async def citizen_record(citizen: ActingCitizen) -> dict[str, Any]:
    return await sandbox_call("GET", _record(citizen))


@router.get("/alerts")
async def citizen_alerts(
    citizen: ActingCitizen, include_acknowledged: bool = False
) -> list[dict[str, Any]]:
    return await sandbox_call(
        "GET",
        f"{_record(citizen)}/alerts",
        params={"include_acknowledged": str(include_acknowledged).lower()},
    )


@router.post("/alerts/{alert_id}/ack")
async def citizen_alert_ack(alert_id: str, citizen: ActingCitizen) -> dict[str, Any]:
    return await sandbox_call("POST", f"{_record(citizen)}/alerts/{alert_id}/ack")


@router.post("/companions")
async def citizen_add_companion(body: dict[str, Any], citizen: ActingCitizen) -> dict[str, Any]:
    return await sandbox_call("POST", f"{_record(citizen)}/companions", json=body)
