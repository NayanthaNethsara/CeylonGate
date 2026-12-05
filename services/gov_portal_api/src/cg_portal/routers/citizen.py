from datetime import datetime
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.ids import user_ref
from cg_common.web import internal_only
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai import (
    cancel_booking,
    citizen_turn,
    confirm_booking,
    handle_a2a_async_update,
)
from cg_portal.citizen_ai.notifications import list_mock_emails
from cg_portal.citizen_ai.persistence import get_session_view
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


@router.post("/sessions/{session_id}/pending/{booking_id}/confirm")
async def confirm_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await confirm_booking(nic, session_id, booking_id)


@router.post("/sessions/{session_id}/pending/{booking_id}/cancel", status_code=204)
async def cancel_pending(session_id: str, booking_id: str, nic: CurrentCitizen) -> None:
    await cancel_booking(nic, session_id, booking_id)


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await get_session_view(nic, session_id)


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


@router.get("/me")
async def me(nic: CurrentCitizen) -> dict[str, Any]:
    record = await gateway("GET", "/internal/citizen/profile", actor=citizen(nic))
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


@router.post("/bookings/{booking_id}/cancel")
async def cancel(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    tool, args = (
        ("railways.cancel_booking", {"booking_id": booking_id})
        if booking["service"] == "railways"
        else ("wildlife.cancel_permit", {"permit_no": booking["sandbox_ref"]})
    )
    return await gateway(
        "POST", f"/internal/citizen/tools/{tool}", actor=citizen(nic), json={"args": args}
    )


@router.post("/bookings/{booking_id}/decline-alternative")
async def decline_alternative(booking_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    booking = await _own_booking(nic, booking_id)
    if booking["service"] != "wildlife":
        raise CGError("VALIDATION_ERROR", "Only safari permits can be refunded after a closure")
    return await gateway(
        "POST",
        "/internal/wildlife/refunds",
        actor=citizen(nic),
        json={
            "body": {
                "permit_no": booking["sandbox_ref"],
                "reason": "Declined the alternative block",
            },
        },
    )


class DataLogEntry(BaseModel):
    ts: datetime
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
