from datetime import date, datetime
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.ids import user_ref
from cg_common.web import internal_only
from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai import (
    cancel_booking,
    citizen_turn,
    confirm_booking,
    handle_a2a_async_update,
    reply_group_safari_request,
    submit_group_safari_request,
    transcribe_citizen_audio,
)
from cg_portal.citizen_ai.notifications import list_mock_emails
from cg_portal.citizen_ai.persistence import (
    delete_session,
    get_or_create_memory,
    get_session_view,
    list_sessions,
    update_memory_language,
)
from cg_portal.citizen_ai.tools.context import A2A_STATE_LABELS, call_citizen_a2a, parse_a2a_task
from cg_portal.clients import gateway

router = APIRouter(prefix="/citizen", tags=["citizen"])
internal_router = APIRouter(
    prefix="/internal/citizen", tags=["citizen-internal"], dependencies=[internal_only("gateway")]
)

PLAIN_ACTIONS = {
    "railways.book_seats": "Railways booked train seats for you",
    "railways.cancel_booking": "Railways cancelled a train booking",
    "railways.rebook_booking": "Railways rebooked your train seats",
    "wildlife.book_permit": "Wildlife issued your safari permit",
    "wildlife.cancel_permit": "Wildlife cancelled a permit",
    "wildlife.reschedule_permit": "Wildlife rescheduled your safari permit",
    "wildlife.group_permit_request": "Sent a group safari request to the wildlife warden",
    "wildlife.refund": "Wildlife recorded a closure refund",
    "a2a.reply": "Replied to a government officer request",
    "a2a.get_task": "Checked status of a government officer request",
    "consent.granted": "You allowed a business to act for you",
    "consent.withdrawn": "You withdrew a business's permission",
    "consent.withdrawn_all": "You withdrew all business permissions",
    "consent.denied": "You declined a business's request",
}


class TurnIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Literal["si", "ta", "en"] = "en"
    session_id: str | None = None


class PendingOut(BaseModel):
    id: str
    tool: str
    summary: str


class TurnOut(BaseModel):
    reply: str
    session_id: str
    tool_trace: list[dict[str, str]]
    pending: list[PendingOut]


@router.post("/turn", response_model=TurnOut)
async def turn(body: TurnIn, nic: CurrentCitizen) -> TurnOut:
    reply, session_id, trace, pending = await citizen_turn(
        nic, body.message, body.language, body.session_id
    )
    return TurnOut(
        reply=reply,
        session_id=session_id,
        tool_trace=trace,
        pending=[PendingOut(id=item.id, tool=item.tool, summary=item.summary) for item in pending],
    )


class VoiceTranscribeIn(BaseModel):
    audio_base64: str = Field(min_length=1)
    mime_type: str = Field(default="audio/webm", max_length=100)
    language: Literal["si", "ta", "en"] = "en"


class VoiceTranscribeOut(BaseModel):
    transcript: str
    detected_language: Literal["si", "ta", "en"]


@router.post("/voice/transcribe", response_model=VoiceTranscribeOut)
async def voice_transcribe(body: VoiceTranscribeIn, _nic: CurrentCitizen) -> VoiceTranscribeOut:
    result = await transcribe_citizen_audio(body.audio_base64, body.mime_type, body.language)
    return VoiceTranscribeOut(
        transcript=result.transcript,
        detected_language=result.detected_language,
    )


@router.post("/sessions/{session_id}/pending/{booking_id}/confirm")
async def confirm_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await confirm_booking(nic, session_id, booking_id)


@router.post("/sessions/{session_id}/pending/{booking_id}/cancel", status_code=204)
async def cancel_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> None:
    await cancel_booking(nic, session_id, booking_id)


@router.get("/sessions")
async def sessions(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await list_sessions(nic)


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await get_session_view(nic, session_id)


@router.delete("/sessions/{session_id}", status_code=204)
async def remove_session(session_id: str, nic: CurrentCitizen) -> None:
    await delete_session(nic, session_id)


@router.get("/notifications")
async def notifications(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await list_mock_emails(user_ref(nic))


class CitizenA2AUpdateIn(BaseModel):
    user_ref: str
    task_id: str
    skill: str
    case_id: str
    state: str
    status_message: str | None = None


@internal_router.post("/a2a-update")
async def a2a_update(body: CitizenA2AUpdateIn) -> dict[str, Any]:
    return await handle_a2a_async_update(
        body.user_ref,
        body.task_id,
        body.skill,
        body.case_id,
        body.state,
        body.status_message,
    )


class CitizenPreferencesIn(BaseModel):
    preferred_language: Literal["si", "ta", "en"]


@router.get("/me")
async def me(nic: CurrentCitizen) -> dict[str, Any]:
    record = await gateway("GET", "/internal/citizen/profile", actor=citizen(nic))
    return {
        "nic": nic,
        "name": record["name"],
        "preferred_language": record["preferred_language"],
        "companions": record.get("companions", []),
    }


@router.patch("/me")
async def update_me(body: CitizenPreferencesIn, nic: CurrentCitizen) -> dict[str, Any]:
    record = await gateway(
        "PATCH",
        "/internal/citizen/profile",
        actor=citizen(nic),
        json={"preferred_language": body.preferred_language},
    )
    await update_memory_language(user_ref(nic), body.preferred_language)
    return {
        "nic": nic,
        "name": record["name"],
        "preferred_language": record["preferred_language"],
        "companions": record.get("companions", []),
    }


@router.get("/alerts")
async def alerts(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/citizen/alerts", actor=citizen(nic))


@router.post("/alerts/{alert_id}/ack")
async def acknowledge_alert(alert_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", f"/internal/citizen/alerts/{alert_id}/ack", actor=citizen(nic))


async def _call_citizen_tool(nic: str, tool: str, args: dict[str, Any]) -> Any:
    return await gateway(
        "POST", f"/internal/citizen/tools/{tool}", actor=citizen(nic), json={"args": args}
    )


def _citizen_travellers(nic: str, people: int, companion_nics: list[str]) -> list[str]:
    self_upper = nic.strip().upper()
    travellers: list[str] = [self_upper]
    for raw in companion_nics:
        cleaned = raw.strip().upper()
        if cleaned and cleaned not in travellers:
            travellers.append(cleaned)
    guest_index = 1
    while len(travellers) < people:
        travellers.append(f"{self_upper}-G{guest_index}")
        guest_index += 1
    return travellers[:people]


class CompanionIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    nic_no: str = Field(min_length=5, max_length=20)
    relation: str = Field(min_length=2, max_length=40)


@router.post("/companions")
async def add_companion(body: CompanionIn, nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/citizen/companions",
        actor=citizen(nic),
        json={
            "name": body.name.strip(),
            "nic_no": body.nic_no.strip().upper(),
            "relation": body.relation.strip(),
        },
    )


@router.get("/trains/search")
async def search_trains(
    nic: CurrentCitizen,
    origin: str | None = None,
    destination: str | None = None,
    day: Annotated[date | None, Query(alias="date")] = None,
    pax: Annotated[int, Query(ge=1, le=6)] = 1,
    travel_class: Annotated[
        Literal["first", "second", "observation"] | None, Query(alias="class")
    ] = None,
) -> list[dict[str, Any]]:
    args: dict[str, Any] = {"pax": pax}
    if origin and origin.strip():
        args["origin"] = origin.strip()
    if destination and destination.strip():
        args["destination"] = destination.strip()
    if day is not None:
        args["date"] = day.isoformat()
    if travel_class is not None:
        args["class"] = travel_class
    result = await _call_citizen_tool(nic, "railways.search_trains", args)
    return list(result.get("runs", [])) if isinstance(result, dict) else []


@router.get("/trains/{train_no}")
async def train_schedule(train_no: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await _call_citizen_tool(
        nic, "railways.get_train_schedule", {"train_no": train_no.strip()}
    )


class TrainBookIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    people: int = Field(default=1, ge=1, le=6)
    companion_nics: list[str] = Field(default_factory=list)


@router.post("/trains/book")
async def book_train_seats(body: TrainBookIn, nic: CurrentCitizen) -> dict[str, Any]:
    travellers = _citizen_travellers(nic, body.people, body.companion_nics)
    return await _call_citizen_tool(
        nic,
        "railways.book_seats",
        {"run_id": body.run_id.strip(), "travellers": travellers},
    )


@router.get("/parks")
async def list_parks(nic: CurrentCitizen) -> list[dict[str, Any]]:
    result = await _call_citizen_tool(nic, "wildlife.list_parks", {})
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
    result = await _call_citizen_tool(nic, "wildlife.get_park_status", args)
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
    result = await _call_citizen_tool(nic, "wildlife.search_slots", args)
    return list(result.get("slots", [])) if isinstance(result, dict) else []


class SafariBookIn(BaseModel):
    slot_id: str = Field(min_length=1, max_length=80)
    people: int = Field(default=1, ge=1, le=6)
    companion_nics: list[str] = Field(default_factory=list)


@router.post("/wildlife/book")
async def book_safari_permit(body: SafariBookIn, nic: CurrentCitizen) -> dict[str, Any]:
    travellers = _citizen_travellers(nic, body.people, body.companion_nics)
    return await _call_citizen_tool(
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
    memory = await get_or_create_memory(owner_ref)
    mem_by_task = {
        str(item["task_id"]): item
        for item in (memory.active_requests or [])
        if isinstance(item, dict) and item.get("task_id")
    }
    results: list[dict[str, Any]] = []
    for task in tasks if isinstance(tasks, list) else []:
        if task.get("skill") != "group_permit_request":
            continue
        task_id = str(task.get("task_id", ""))
        mem_entry = mem_by_task.get(task_id, {})
        raw_state = str(task.get("status") or mem_entry.get("state") or "")
        state = A2A_STATE_LABELS.get(raw_state, raw_state.lower() or "working")
        start_time = mem_entry.get("start_time")
        permit_nos = list(mem_entry.get("permit_nos") or [])
        status_message = str(task.get("status_message") or mem_entry.get("status_message") or "")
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
async def park_status(_nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/wildlife/parks/yala/status")


@router.get("/bookings")
async def bookings(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/bookings", params={"user_ref": user_ref(nic)})


async def _own_booking(nic: str, booking_id: str) -> dict[str, Any]:
    for booking in await bookings(nic):
        if booking["id"] == booking_id:
            return booking
    raise CGError("NOT_FOUND", "Booking not found")


class TrainRebookIn(BaseModel):
    new_run_id: str = Field(min_length=1, max_length=80)


@router.post("/bookings/{booking_id}/rebook")
async def rebook_train(
    booking_id: str, body: TrainRebookIn, nic: CurrentCitizen
) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    if booking["service"] != "railways":
        raise CGError("VALIDATION_ERROR", "Only train bookings can be moved to another train run")
    return await _call_citizen_tool(
        nic,
        "railways.rebook_booking",
        {"booking_id": booking_id, "new_run_id": body.new_run_id.strip()},
    )


class SafariRescheduleIn(BaseModel):
    new_slot_id: str = Field(min_length=1, max_length=80)


@router.post("/bookings/{booking_id}/reschedule")
async def reschedule_safari(
    booking_id: str, body: SafariRescheduleIn, nic: CurrentCitizen
) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    if booking["service"] != "wildlife":
        raise CGError("VALIDATION_ERROR", "Only safari permits can be rescheduled")
    return await _call_citizen_tool(
        nic,
        "wildlife.reschedule_permit",
        {"permit_no": booking["sandbox_ref"], "new_slot_id": body.new_slot_id.strip()},
    )


@router.post("/bookings/{booking_id}/cancel")
async def cancel(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    tool, args = (
        ("railways.cancel_booking", {"booking_id": booking_id})
        if booking["service"] == "railways"
        else ("wildlife.cancel_permit", {"permit_no": booking["sandbox_ref"]})
    )
    return await _call_citizen_tool(nic, tool, args)


@router.post("/bookings/{booking_id}/decline-alternative")
async def decline_alternative(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    if booking["service"] != "wildlife":
        raise CGError("VALIDATION_ERROR", "Only safari permits can be refunded after a closure")
    return await gateway(
        "POST",
        "/internal/wildlife/refunds",
        actor=citizen(nic),
        json={"permit_no": booking["sandbox_ref"], "reason": "Declined the alternative block"},
    )


class DataLogEntry(BaseModel):
    ts: datetime
    action: str = ""
    what: str
    outcome: str


@router.get("/data-log", response_model=list[DataLogEntry])
async def data_log(nic: CurrentCitizen) -> list[DataLogEntry]:
    rows = await gateway(
        "GET", "/internal/audit", params={"on_behalf_of": user_ref(nic), "limit": 100}
    )
    return [
        DataLogEntry(
            ts=row["ts"],
            action=row["action"],
            what=PLAIN_ACTIONS.get(row["action"], row["action"]),
            outcome="done" if row["outcome"] == "allowed" else "refused",
        )
        for row in rows
    ]


@router.get("/consents")
async def consents(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/consents", params={"user_ref": user_ref(nic)})


@router.post("/consents/{consent_id}/withdraw")
async def withdraw(consent_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", f"/internal/consents/{consent_id}/withdraw", actor=citizen(nic))


@router.post("/consents/withdraw-all")
async def withdraw_all(nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", "/internal/consents/withdraw-all", actor=citizen(nic))
