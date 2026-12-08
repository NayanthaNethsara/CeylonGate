from typing import Any, Literal

from cg_common.ids import user_ref
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_portal.access import CurrentCitizen, citizen
from cg_portal.citizen_ai.persistence import update_memory_language
from cg_portal.clients import gateway

router = APIRouter()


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


class CompanionIn(BaseModel):
    nic_no: str = Field(pattern=r"^\s*(\d{9}[VvXx]|\d{12})\s*$")
    name: str = Field(default="", max_length=80)
    relation: str = Field(default="", max_length=40)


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
