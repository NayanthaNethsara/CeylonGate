from typing import Any

from cg_common.auth import Principal
from cg_common.ids import user_ref
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.invoke import invoke_tool
from cg_gateway.sandbox import sandbox_call

router = APIRouter()


class CitizenToolIn(BaseModel):
    nic: str
    args: dict[str, Any] = Field(default_factory=dict)


@router.post("/citizen/tools/{tool}")
async def citizen_tool(tool: str, body: CitizenToolIn) -> dict[str, Any]:
    nic = body.nic.strip().upper()
    principal = Principal(
        kind="user",
        subject=nic,
        user_ref=user_ref(nic),
        scopes=set(),
        channel="citizen",
        token_id=f"citizen:{nic}",
    )
    args = dict(body.args)
    if tool.endswith(("book_seats", "book_permit")) and not args.get("travellers"):
        args["travellers"] = [nic]
    return await invoke_tool(tool, args, principal)


@router.get("/citizens/{nic}")
async def citizen_record(nic: str) -> dict[str, Any]:
    return await sandbox_call("GET", f"/citizens/{nic.strip().upper()}")


@router.get("/citizens/{nic}/alerts")
async def citizen_alerts(nic: str, include_acknowledged: bool = False) -> list[dict[str, Any]]:
    return await sandbox_call(
        "GET",
        f"/citizens/{nic.strip().upper()}/alerts",
        params={"include_acknowledged": str(include_acknowledged).lower()},
    )


@router.post("/citizens/{nic}/alerts/{alert_id}/ack")
async def citizen_alert_ack(nic: str, alert_id: str) -> dict[str, Any]:
    return await sandbox_call("POST", f"/citizens/{nic.strip().upper()}/alerts/{alert_id}/ack")


@router.post("/citizens/{nic}/companions")
async def citizen_add_companion(nic: str, body: dict[str, Any]) -> dict[str, Any]:
    return await sandbox_call("POST", f"/citizens/{nic.strip().upper()}/companions", json=body)
