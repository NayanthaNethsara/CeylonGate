from datetime import date
from typing import Annotated, Any

from cg_common.errors import CGError
from cg_common.ids import user_ref
from cg_common.parks import PARK_OFFICES
from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai import reply_group_safari_request, submit_group_safari_request
from cg_portal.citizen_ai.requests import GROUP_PERMIT, requests_by_ref
from cg_portal.citizen_ai.tools.context import A2A_STATE_LABELS, call_citizen_a2a, parse_a2a_task
from cg_portal.clients import gateway
from cg_portal.routers.citizen.common import build_citizen_travellers, call_citizen_tool

router = APIRouter()


@router.get("/parks")
async def list_parks(nic: CurrentCitizen) -> list[dict[str, Any]]:
    result = await call_citizen_tool(nic, "wildlife.list_parks", {})
    return list(result.get("parks", [])) if isinstance(result, dict) else []


@router.get("/parks/{park}/status")
async def park_status_detail(
    park: str,
    nic: CurrentCitizen,
    day: Annotated[date | None, Query(alias="date")] = None,
) -> list[dict[str, Any]]:
    args: dict[str, Any] = {"park": park.strip().lower()}
    if day is not None:
        args["date"] = day.isoformat()
    result = await call_citizen_tool(nic, "wildlife.get_park_status", args)
    return list(result.get("blocks", [])) if isinstance(result, dict) else []


@router.get("/wildlife/slots")
async def search_safari_slots(
    nic: CurrentCitizen,
    day: Annotated[date, Query(alias="date")],
    park: str = "yala",
    block: str | None = None,
) -> list[dict[str, Any]]:
    args: dict[str, Any] = {"park": park.strip().lower(), "date": day.isoformat()}
    if block and block.strip():
        args["block"] = block.strip()
    result = await call_citizen_tool(nic, "wildlife.search_slots", args)
    return list(result.get("slots", [])) if isinstance(result, dict) else []


class SafariBookIn(BaseModel):
    slot_id: str = Field(min_length=1, max_length=80)
    people: int = Field(default=1, ge=1, le=6)
    companion_nics: list[str] = Field(default_factory=list)


@router.post("/wildlife/book")
async def book_safari_permit(body: SafariBookIn, nic: CurrentCitizen) -> dict[str, Any]:
    travellers = build_citizen_travellers(nic, body.people, body.companion_nics)
    return await call_citizen_tool(
        nic,
        "wildlife.book_permit",
        {"slot_id": body.slot_id.strip(), "pax": body.people, "travellers": travellers},
    )


class GroupSafariRequestIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    block_id: str = Field(min_length=1, max_length=60)
    day: date = Field(alias="date")
    jeeps: int = Field(ge=1, le=40)
    preferred_start: str = Field(default="06:00", pattern=r"^\d{2}:\d{2}$")


class GroupSafariReplyIn(BaseModel):
    accept: bool


@router.get("/wildlife/group-requests")
async def list_group_safari_requests(nic: CurrentCitizen) -> list[dict[str, Any]]:
    owner_ref = user_ref(nic)
    tasks = await gateway("GET", "/internal/citizen/a2a/tasks", actor=citizen(nic))
    known = await requests_by_ref(owner_ref, GROUP_PERMIT)
    results: list[dict[str, Any]] = []
    for task in tasks if isinstance(tasks, list) else []:
        if task.get("skill") != "group_permit_request":
            continue
        task_id = str(task.get("task_id", ""))
        record = known.get(task_id)
        detail = (record.detail if record else None) or {}
        raw_state = str(task.get("status") or (record.state if record else "") or "")
        state = A2A_STATE_LABELS.get(raw_state, raw_state.lower() or "working")
        start_time = detail.get("start_time")
        permit_nos = list(detail.get("permit_nos") or [])
        status_message = str(
            task.get("status_message") or (record.status_message if record else "") or ""
        )
        if state == "input-required" and not start_time and task_id:
            live = parse_a2a_task(
                await call_citizen_a2a(
                    nic, {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": task_id}}
                )
            )
            input_req = live.get("input_request") or {}
            start_time = input_req.get("start_time") or start_time
            status_message = live.get("message") or status_message
        results.append(
            {
                "task_id": task_id,
                "state": state,
                "status_message": status_message,
                "start_time": start_time,
                "permit_nos": permit_nos,
                "created_at": task.get("created_at"),
                "completed_at": task.get("completed_at"),
            }
        )
    return results


@router.post("/wildlife/group-requests")
async def create_group_safari_request(
    body: GroupSafariRequestIn, nic: CurrentCitizen
) -> dict[str, Any]:
    return await submit_group_safari_request(
        nic,
        block_id=body.block_id,
        on_date=body.day.isoformat(),
        jeeps=body.jeeps,
        preferred_start=body.preferred_start,
    )


@router.post("/wildlife/group-requests/{task_id}/reply")
async def reply_group_safari(
    task_id: str, body: GroupSafariReplyIn, nic: CurrentCitizen
) -> dict[str, Any]:
    return await reply_group_safari_request(nic, task_id=task_id, accept=body.accept)


@router.get("/park-status")
async def park_status(_nic: CurrentCitizen, park: str = "yala") -> list[dict[str, Any]]:
    if park not in PARK_OFFICES:
        raise CGError("VALIDATION_ERROR", f"Unknown park: {park}")
    return await gateway("GET", f"/internal/wildlife/parks/{park}/status")
