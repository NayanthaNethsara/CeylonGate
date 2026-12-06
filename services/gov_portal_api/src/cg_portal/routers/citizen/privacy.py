from datetime import datetime
from typing import Any

from cg_common.ids import user_ref
from fastapi import APIRouter
from pydantic import BaseModel

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.clients import gateway

router = APIRouter()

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
