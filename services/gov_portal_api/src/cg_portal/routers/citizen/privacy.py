from datetime import UTC, datetime
from typing import Any, Literal

from cg_common.ids import user_ref
from fastapi import APIRouter, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai.requests import request_view
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.models import (
    CitizenMemory,
    CitizenMessage,
    CitizenNotification,
    CitizenSession,
    CitizenTask,
)
from cg_portal.routers.citizen.common import list_citizen_bookings

router = APIRouter()

PLAIN_ACTIONS = {
    "railways.book_seats": "Booked train seats",
    "railways.cancel_booking": "Cancelled a train booking",
    "railways.rebook_booking": "Moved a train booking to another train",
    "railways.get_booking": "Viewed a train booking",
    "railways.list_bookings": "Viewed your train bookings",
    "railways.booking.checked_in": "Checked you in for a train",
    "railways.booking.cancelled": "Cancelled a train booking",
    "railways.booking.counter_created": "Booked train seats at a station counter",
    "wildlife.book_permit": "Issued a safari permit",
    "wildlife.cancel_permit": "Cancelled a safari permit",
    "wildlife.reschedule_permit": "Rescheduled a safari permit",
    "wildlife.get_permit": "Viewed a safari permit",
    "wildlife.group_permit_request": "Requested a group safari",
    "wildlife.group_permit_requests": "Viewed your group safari requests",
    "wildlife.group_request.filed": "Filed a group safari request",
    "wildlife.refund": "Recorded a refund for a park closure",
    "wildlife.refund.requested": "Requested a refund",
    "wildlife.decide_refund": "Decided on a refund",
    "immigration.eta_application": "Submitted an ETA application",
    "immigration.eta.issued": "Issued an ETA",
    "a2a.reply": "Replied to an officer's request",
    "a2a.get_task": "Checked an officer's request",
    "a2a.group_permit_reply": "Replied to a group safari offer",
    "a2a.group_permit_request": "Sent a group safari request to a warden",
    "consent.requested": "Asked for your permission",
    "consent.granted": "You allowed a business to act for you",
    "consent.withdrawn": "You withdrew a business's permission",
    "consent.withdrawn_all": "You withdrew all business permissions",
    "consent.denied": "You declined a business's request",
    "citizen.add_companion": "Saved a travel companion",
}

# Public catalogue lookups (timetables, park lists) and the citizen viewing their
# own pages do not touch anyone's personal records, so they are left out of the
# citizen's activity log. They stay in the full audit trail for auditors.
NOT_PERSONAL_ACTIONS = (
    "railways.search_trains",
    "railways.get_train_schedule",
    "railways.list_runs",
    "railways.summary",
    "wildlife.list_parks",
    "wildlife.search_slots",
    "wildlife.get_park_status",
    "wildlife.park_status",
    "citizen.alerts",
    "citizen.bookings",
    "citizen.consents",
    "citizen.data_log",
    "citizen.profile",
    "citizen.voice.transcribe",
    "citizen.ack_alert",
)

ACTOR_KINDS: dict[str, Literal["you", "business", "officer", "system"]] = {
    "user": "you",
    "citizen": "you",
    "partner_agent": "business",
    "partner_user": "business",
    "officer": "officer",
    "system": "system",
}

ACTOR_FILTERS: dict[str, list[str]] = {
    "you": ["user", "citizen"],
    "business": ["partner_agent", "partner_user"],
    "government": ["officer", "system"],
}

REFERENCE_KEYS = ("pnr", "permit_no", "booking_id", "eta_ref", "ref", "task_id")

PAGE_SIZE = 30


class DataLogEntry(BaseModel):
    seq: int
    ts: datetime
    action: str
    what: str
    outcome: Literal["done", "refused"]
    refusal_code: str | None = None
    actor_kind: Literal["you", "business", "officer", "system"]
    actor_name: str | None = None
    department: Literal["railways", "wildlife", "immigration", "ceylongate"]
    reference: str | None = None


class DataLogPage(BaseModel):
    entries: list[DataLogEntry]
    next_before: int | None


def _department(action: str) -> Literal["railways", "wildlife", "immigration", "ceylongate"]:
    prefix = action.split(".", 1)[0]
    if prefix in ("railways", "wildlife", "immigration"):
        return prefix  # type: ignore[return-value]
    return "ceylongate"


def _reference(details: dict[str, Any]) -> str | None:
    for key in REFERENCE_KEYS:
        value = details.get(key)
        if isinstance(value, str) and value:
            return value
    for nested in ("result", "args"):
        inner = details.get(nested)
        if isinstance(inner, dict):
            found = _reference(inner)
            if found:
                return found
    return None


def _format_data_log_entries(
    rows: list[dict[str, Any]], consents: list[dict[str, Any]]
) -> list[DataLogEntry]:
    # Business names come from the citizen's own consents, so no partner
    # directory lookup is needed and only businesses they dealt with are named.
    partner_names = {c["partner_id"]: c["partner_name"] for c in consents if c.get("partner_id")}
    entries = []
    for row in rows:
        kind = ACTOR_KINDS.get(row["actor_type"], "system")
        outcome = str(row["outcome"])
        refused = outcome.startswith("refused")
        entries.append(
            DataLogEntry(
                seq=row["seq"],
                ts=row["ts"],
                action=row["action"],
                what=PLAIN_ACTIONS.get(row["action"], row["action"]),
                outcome="refused" if refused else "done",
                refusal_code=outcome.split(":", 1)[1] if refused and ":" in outcome else None,
                actor_kind=kind,
                actor_name=partner_names.get(row["actor_id"]) if kind == "business" else None,
                department=_department(row["action"]),
                reference=_reference(row.get("details") or {}),
            )
        )
    return entries


@router.get("/data-log", response_model=DataLogPage)
async def data_log(
    nic: CurrentCitizen,
    actor: Literal["all", "you", "business", "government"] = "all",
    before: int | None = None,
    limit: int = Query(default=PAGE_SIZE, ge=1, le=100),
) -> DataLogPage:
    owner = user_ref(nic)
    params: dict[str, Any] = {
        "on_behalf_of": owner,
        "limit": limit + 1,
        "exclude_actions": ",".join(NOT_PERSONAL_ACTIONS),
    }
    if before is not None:
        params["before_seq"] = before
    if actor != "all":
        params["actor_types"] = ",".join(ACTOR_FILTERS[actor])
    rows = await gateway("GET", "/internal/audit", params=params)
    consents = await gateway("GET", "/internal/consents", params={"user_ref": owner})

    page = rows[:limit]
    entries = _format_data_log_entries(page, consents)
    has_more = len(rows) > limit
    return DataLogPage(entries=entries, next_before=page[-1]["seq"] if has_more and page else None)


EXPORT_LIMIT = 500


@router.get("/export")
async def export_my_data(nic: CurrentCitizen, session: Session) -> JSONResponse:
    """Right of access export under Sri Lanka PDPA No. 9 of 2022."""
    owner = user_ref(nic)
    profile = await gateway("GET", "/internal/citizen/profile", actor=citizen(nic))
    bookings = await list_citizen_bookings(nic)
    consents_list = await gateway("GET", "/internal/consents", params={"user_ref": owner})
    audit_raw = await gateway(
        "GET",
        "/internal/audit",
        params={
            "on_behalf_of": owner,
            "limit": EXPORT_LIMIT + 1,
            "exclude_actions": ",".join(NOT_PERSONAL_ACTIONS),
        },
    )
    audit_truncated = len(audit_raw) > EXPORT_LIMIT
    audit_rows = audit_raw[:EXPORT_LIMIT]
    tasks = list(
        await session.scalars(
            select(CitizenTask)
            .where(CitizenTask.user_ref == owner)
            .order_by(CitizenTask.created_at.desc())
        )
    )
    notifications_raw = list(
        await session.scalars(
            select(CitizenNotification)
            .where(CitizenNotification.user_ref == owner)
            .order_by(CitizenNotification.created_at.desc())
            .limit(EXPORT_LIMIT + 1)
        )
    )
    notifications_truncated = len(notifications_raw) > EXPORT_LIMIT
    notifications = notifications_raw[:EXPORT_LIMIT]
    sessions = list(
        await session.scalars(
            select(CitizenSession)
            .where(CitizenSession.user_ref == owner)
            .order_by(CitizenSession.created_at.desc())
        )
    )
    messages_by_session: dict[str, list[dict[str, Any]]] = {row.id: [] for row in sessions}
    if sessions:
        msgs = await session.scalars(
            select(CitizenMessage)
            .where(CitizenMessage.session_id.in_(list(messages_by_session)))
            .order_by(CitizenMessage.id.asc())
        )
        for msg in msgs:
            messages_by_session[msg.session_id].append(
                {
                    "id": msg.id,
                    "role": msg.role,
                    "content": msg.content,
                    "tool_trace": msg.tool_trace,
                    "created_at": msg.created_at,
                }
            )
    memory = await session.get(CitizenMemory, owner)
    payload = {
        "exported_at": datetime.now(UTC).isoformat(),
        "schema_version": "1.0",
        "legal_basis": "Personal Data Protection Act No. 9 of 2022 (Sri Lanka) - Right of Access",
        "profile": profile,
        "bookings": bookings,
        "consents": consents_list,
        "requests": [request_view(task) for task in tasks],
        "notifications": [
            {
                "id": item.id,
                "channel": item.channel,
                "recipient_label": item.recipient_label,
                "subject": item.subject,
                "body": item.body,
                "event_type": item.event_type,
                "ref_id": item.ref_id,
                "created_at": item.created_at,
            }
            for item in notifications
        ],
        "chats": [
            {
                "session_id": row.id,
                "language": row.language,
                "summary": row.summary,
                "created_at": row.created_at,
                "last_seen_at": row.last_seen_at,
                "expires_at": row.expires_at,
                "messages": messages_by_session.get(row.id, []),
            }
            for row in sessions
        ],
        "assistant_memory": (
            {
                "preferred_language": memory.preferred_language,
                "companion_aliases": memory.companion_aliases,
                "trip_facts": memory.trip_facts,
                "updated_at": memory.updated_at,
            }
            if memory is not None
            else None
        ),
        "activity_log": [
            entry.model_dump(mode="json")
            for entry in _format_data_log_entries(audit_rows, consents_list)
        ],
        "limits": {
            "notifications": EXPORT_LIMIT,
            "activity_log": EXPORT_LIMIT,
        },
        "truncated": {
            "notifications": notifications_truncated,
            "activity_log": audit_truncated,
        },
    }
    return JSONResponse(
        content=jsonable_encoder(payload),
        headers={"Content-Disposition": 'attachment; filename="ceylongate-my-data.json"'},
    )


@router.get("/consents")
async def consents(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/consents", params={"user_ref": user_ref(nic)})


@router.post("/consents/{consent_id}/withdraw")
async def withdraw(consent_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", f"/internal/consents/{consent_id}/withdraw", actor=citizen(nic))


@router.post("/consents/withdraw-all")
async def withdraw_all(nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", "/internal/consents/withdraw-all", actor=citizen(nic))
