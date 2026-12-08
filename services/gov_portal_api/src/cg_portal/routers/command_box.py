from datetime import date
from typing import Annotated, Any

from cg_common.errors import CGError
from cg_common.structured import generate_structured
from cg_common.web import enforce_rate_limit
from fastapi import APIRouter, Depends, Query

from cg_portal import clock
from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.services.command_box import (
    ConfirmIn,
    InterpretIn,
    ManualBlockStatusIn,
    StateChangeOut,
    TrainStatusOut,
    apply_manual_block_status,
    build_train_statuses,
    cancel_draft,
    confirm_draft,
    interpret_command,
    list_history,
)

router = APIRouter(prefix="/command-box", tags=["command box"])
Publish = Annotated[Grant, Depends(requires("publish_field_update"))]


@router.post("/interpret", response_model=StateChangeOut)
async def interpret(body: InterpretIn, grant: Publish, session: Session) -> StateChangeOut:
    await enforce_rate_limit(f"officer_ai:{grant.staff.id}", 30, 60)
    return await interpret_command(
        session, grant, body, today=clock.today(), generate_fn=generate_structured
    )


@router.post("/{change_id}/confirm", response_model=StateChangeOut)
async def confirm(
    change_id: str, body: ConfirmIn, grant: Publish, session: Session
) -> StateChangeOut:
    return await confirm_draft(session, change_id, body, grant, today=clock.today())


@router.post("/{change_id}/cancel", response_model=StateChangeOut)
async def cancel(change_id: str, grant: Publish, session: Session) -> StateChangeOut:
    return await cancel_draft(session, change_id, grant)


@router.get("/history", response_model=list[StateChangeOut])
async def history(grant: Publish, session: Session) -> list[StateChangeOut]:
    return await list_history(session, grant)


@router.get("/park-status")
async def park_status(_grant: Publish) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/wildlife/parks/yala/status")


@router.get("/park-slots")
async def park_slots(
    grant: Publish,
    day: Annotated[date | None, Query(alias="date")] = None,
    block: str | None = None,
) -> list[dict[str, Any]]:
    if grant.staff.department_id != "wildlife":
        raise CGError("FORBIDDEN", "Park slots are available to wildlife staff only")
    params = {"park": "yala", "date": (day or clock.today()).isoformat()}
    if block:
        params["block"] = block
    return await gateway("GET", "/internal/wildlife/slots", params=params)


@router.post("/blocks/{block_id}/status")
async def set_block_status(
    block_id: str,
    body: ManualBlockStatusIn,
    grant: Publish,
    session: Session,
) -> dict[str, Any]:
    return await apply_manual_block_status(session, block_id, body, grant, today=clock.today())


@router.get("/train-status", response_model=list[TrainStatusOut])
async def train_status(_grant: Publish) -> list[TrainStatusOut]:
    return await build_train_statuses(today=clock.today())
