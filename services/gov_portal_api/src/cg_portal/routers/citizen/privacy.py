from datetime import datetime
from typing import Any, Literal

from cg_common.ids import user_ref
from fastapi import APIRouter, Query
from pydantic import BaseModel

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.clients import gateway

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
    # Business names come from the citizen's own consents, so no partner
    # directory lookup is needed and only businesses they dealt with are named.
    consents = await gateway("GET", "/internal/consents", params={"user_ref": owner})
    partner_names = {c["partner_id"]: c["partner_name"] for c in consents if c.get("partner_id")}

    page = rows[:limit]
    entries = []
    for row in page:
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
    has_more = len(rows) > limit
    return DataLogPage(entries=entries, next_before=page[-1]["seq"] if has_more and page else None)


@router.get("/consents")
async def consents(nic: CurrentCitizen) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/consents", params={"user_ref": user_ref(nic)})


@router.post("/consents/{consent_id}/withdraw")
async def withdraw(consent_id: str, nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", f"/internal/consents/{consent_id}/withdraw", actor=citizen(nic))


@router.post("/consents/withdraw-all")
async def withdraw_all(nic: CurrentCitizen) -> dict[str, Any]:
    return await gateway("POST", "/internal/consents/withdraw-all", actor=citizen(nic))
