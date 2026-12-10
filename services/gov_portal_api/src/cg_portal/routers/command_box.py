from datetime import date
from typing import Annotated, Any

from cg_common.web import enforce_rate_limit
from fastapi import APIRouter, Depends, Query

from cg_portal import clock
from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.officer_ai import officer_turn
from cg_portal.services.command_box import (
    ConfirmIn,
    ConversationSummary,
    InterpretIn,
    ManualBlockStatusIn,
    StateChangeOut,
    TrainStatusOut,
    apply_manual_block_status,
    build_train_statuses,
    cancel_draft,
    confirm_draft,
    get_conversation,
    interpret_command,
    list_conversations,
    list_history,
)

router = APIRouter(prefix="/command-box", tags=["command box"])
Publish = Annotated[Grant, Depends(requires("publish_field_update"))]


@router.post("/interpret", response_model=StateChangeOut)
async def interpret(body: InterpretIn, grant: Publish, session: Session) -> StateChangeOut:
    await enforce_rate_limit(f"officer_ai:{grant.staff.id}", 30, 60)
    return await interpret_command(session, grant, body, today=clock.today(), run_fn=officer_turn)


@router.post("/{change_id}/confirm", response_model=StateChangeOut)
async def confirm(
    change_id: str, body: ConfirmIn, grant: Publish, session: Session
) -> StateChangeOut:
    return await confirm_draft(session, change_id, body, grant, today=clock.today())


@router.post("/{change_id}/cancel", response_model=StateChangeOut)
async def cancel(change_id: str, grant: Publish, session: Session) -> StateChangeOut:
    return await cancel_draft(session, change_id, grant)


@router.get("/conversations", response_model=list[ConversationSummary])
async def conversations(grant: Publish, session: Session) -> list[ConversationSummary]:
    """The officer's own field-update conversations, latest first."""
    return await list_conversations(session, grant)


@router.get("/conversations/{conversation_id}", response_model=list[StateChangeOut])
async def conversation(
    conversation_id: str, grant: Publish, session: Session
) -> list[StateChangeOut]:
    """Every message of one conversation with what the assistant drafted for it."""
    return await get_conversation(session, conversation_id, grant, today=clock.today())


@router.get("/history", response_model=list[StateChangeOut])
async def history(grant: Publish, session: Session) -> list[StateChangeOut]:
    return await list_history(session, grant)


@router.get("/park-status")
async def park_status(grant: Publish) -> list[dict[str, Any]]:
    grant.require_wildlife()
    return await gateway("GET", f"/internal/wildlife/parks/{grant.park}/status")


@router.get("/park-slots")
async def park_slots(
    grant: Publish,
    day: Annotated[date | None, Query(alias="date")] = None,
    block: str | None = None,
) -> list[dict[str, Any]]:
    grant.require_wildlife()
    params = {"park": grant.park, "date": (day or clock.today()).isoformat()}
    if block:
        grant.require_block(block)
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


@router.get("/effect")
async def change_effect(
    grant: Publish,
    target: str,
    date_from: date,
    date_to: date | None = None,
) -> dict[str, Any]:
    """Who a closure, cancellation or delay would reach, before the officer confirms it: the
    bookings on those dates, by channel. Their holders are told when the change is made."""
    if target.isdigit():
        grant.require_department("railways")
        service = "railways"
    else:
        grant.require_wildlife()
        grant.require_block(target)
        service = "wildlife"
    return await gateway(
        "GET",
        "/internal/state-changes/effect",
        params={
            "service": service,
            "target": target,
            "date_from": date_from.isoformat(),
            "date_to": (date_to or date_from).isoformat(),
        },
    )


@router.get("/train-status", response_model=list[TrainStatusOut])
async def train_status(_grant: Publish) -> list[TrainStatusOut]:
    return await build_train_statuses(today=clock.today())
