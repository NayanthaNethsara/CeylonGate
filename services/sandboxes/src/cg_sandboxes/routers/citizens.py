from datetime import datetime
from typing import Literal

from cg_common.errors import CGError
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_sandboxes.common import reference
from cg_sandboxes.db import Session
from cg_sandboxes.models import CitizenAlert
from cg_sandboxes.repositories import CitizenRepository

router = APIRouter(prefix="/citizens", tags=["citizens"])


class CompanionOut(BaseModel):
    name: str
    nic_no: str
    relation: str


class CompanionIn(BaseModel):
    """Only the NIC is required. Name and relation are the citizen's own label
    for this person; the registry name is never looked up or returned, so the
    endpoint cannot be used to find out who owns a NIC."""

    nic_no: str = Field(pattern=r"^\s*(\d{9}[VvXx]|\d{12})\s*$")
    name: str = Field(default="", max_length=120)
    relation: str = Field(default="", max_length=32)


class CitizenPreferencesIn(BaseModel):
    preferred_language: Literal["si", "ta", "en"]


class CitizenOut(BaseModel):
    nic_no: str
    name: str
    phone: str
    preferred_language: str
    companions: list[CompanionOut] = Field(default_factory=list)


class AlertIn(BaseModel):
    department: Literal["railways", "wildlife", "portal"]
    severity: Literal["info", "warning", "urgent"] = "info"
    title: str = Field(min_length=2, max_length=120)
    message: str = Field(min_length=2, max_length=500)
    ref: str | None = None


class AlertOut(BaseModel):
    alert_id: str
    nic_no: str
    department: str
    severity: str
    title: str
    message: str
    ref: str | None
    acknowledged: bool
    created_at: datetime


@router.get("/{nic_no}", response_model=CitizenOut)
async def read_citizen(nic_no: str, session: Session) -> CitizenOut:
    citizen = await CitizenRepository(session).get_citizen(nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    return CitizenOut(
        nic_no=citizen.nic_no,
        name=citizen.name,
        phone=citizen.phone,
        preferred_language=citizen.preferred_language,
        companions=[CompanionOut(**item) for item in (citizen.companions or [])],
    )


@router.patch("/{nic_no}", response_model=CitizenOut)
async def update_citizen_preferences(
    nic_no: str, body: CitizenPreferencesIn, session: Session
) -> CitizenOut:
    repo = CitizenRepository(session)
    citizen = await repo.get_citizen(nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    citizen.preferred_language = body.preferred_language
    await repo.commit()
    return await read_citizen(nic_no, session)


@router.post("/{nic_no}/companions", response_model=CitizenOut, status_code=201)
async def add_companion(nic_no: str, body: CompanionIn, session: Session) -> CitizenOut:
    repo = CitizenRepository(session)
    citizen = await repo.get_citizen(nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    normalized_nic = body.nic_no.strip().upper()
    if normalized_nic == citizen.nic_no:
        raise CGError("VALIDATION_ERROR", "You are always included; add someone else's NIC")
    companions = list(citizen.companions or [])
    companions = [item for item in companions if item.get("nic_no") != normalized_nic]
    companions.append(
        {"name": body.name.strip(), "nic_no": normalized_nic, "relation": body.relation.strip()}
    )
    citizen.companions = companions
    await repo.commit()
    return await read_citizen(nic_no, session)


@router.get("/{nic_no}/alerts", response_model=list[AlertOut])
async def list_alerts(
    nic_no: str, session: Session, include_acknowledged: bool = False
) -> list[AlertOut]:
    rows = await CitizenRepository(session).list_alerts(
        nic_no.upper(), include_acknowledged=include_acknowledged
    )
    return [AlertOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("/{nic_no}/alerts", response_model=AlertOut, status_code=201)
async def create_alert(nic_no: str, body: AlertIn, session: Session) -> AlertOut:
    repo = CitizenRepository(session)
    citizen = await repo.get_citizen(nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    alert = CitizenAlert(
        alert_id=reference("ALT"),
        nic_no=citizen.nic_no,
        department=body.department,
        severity=body.severity,
        title=body.title,
        message=body.message,
        ref=body.ref,
    )
    repo.add_alert(alert)
    await repo.commit()
    return AlertOut.model_validate(alert, from_attributes=True)


@router.post("/{nic_no}/alerts/{alert_id}/ack", response_model=AlertOut)
async def acknowledge_alert(nic_no: str, alert_id: str, session: Session) -> AlertOut:
    repo = CitizenRepository(session)
    alert = await repo.get_alert(alert_id)
    if alert is None or alert.nic_no != nic_no.upper():
        raise CGError("NOT_FOUND", f"Alert {alert_id} not found")
    alert.acknowledged = True
    await repo.commit()
    return AlertOut.model_validate(alert, from_attributes=True)
