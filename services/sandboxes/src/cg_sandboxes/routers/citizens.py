from datetime import datetime
from typing import Literal

from cg_common.errors import CGError
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_sandboxes.common import reference
from cg_sandboxes.db import Session
from cg_sandboxes.models import Citizen, CitizenAlert

router = APIRouter(prefix="/citizens", tags=["citizens"], dependencies=[InternalOnly])


class CompanionOut(BaseModel):
    name: str
    nic_no: str
    relation: str


class CompanionIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    nic_no: str = Field(min_length=5, max_length=16)
    relation: str = Field(min_length=2, max_length=32)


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
    citizen = await session.get(Citizen, nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    return CitizenOut(
        nic_no=citizen.nic_no,
        name=citizen.name,
        phone=citizen.phone,
        preferred_language=citizen.preferred_language,
        companions=[CompanionOut(**item) for item in (citizen.companions or [])],
    )


@router.post("/{nic_no}/companions", response_model=CitizenOut, status_code=201)
async def add_companion(nic_no: str, body: CompanionIn, session: Session) -> CitizenOut:
    citizen = await session.get(Citizen, nic_no.upper())
    if citizen is None:
        raise CGError("NOT_FOUND", "No citizen record for this NIC")
    companions = list(citizen.companions or [])
    normalized_nic = body.nic_no.strip().upper()
    companions = [item for item in companions if item.get("nic_no") != normalized_nic]
    companions.append(
        {"name": body.name.strip(), "nic_no": normalized_nic, "relation": body.relation.strip()}
    )
    citizen.companions = companions
    await session.commit()
    return await read_citizen(nic_no, session)


@router.get("/{nic_no}/alerts", response_model=list[AlertOut])
async def list_alerts(
    nic_no: str, session: Session, include_acknowledged: bool = False
) -> list[AlertOut]:
    query = select(CitizenAlert).where(CitizenAlert.nic_no == nic_no.upper())
    if not include_acknowledged:
        query = query.where(CitizenAlert.acknowledged.is_(False))
    rows = await session.scalars(query.order_by(CitizenAlert.created_at.desc()))
    return [AlertOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("/{nic_no}/alerts", response_model=AlertOut, status_code=201)
async def create_alert(nic_no: str, body: AlertIn, session: Session) -> AlertOut:
    citizen = await session.get(Citizen, nic_no.upper())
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
    session.add(alert)
    await session.commit()
    return AlertOut.model_validate(alert, from_attributes=True)


@router.post("/{nic_no}/alerts/{alert_id}/ack", response_model=AlertOut)
async def acknowledge_alert(nic_no: str, alert_id: str, session: Session) -> AlertOut:
    alert = await session.get(CitizenAlert, alert_id)
    if alert is None or alert.nic_no != nic_no.upper():
        raise CGError("NOT_FOUND", f"Alert {alert_id} not found")
    alert.acknowledged = True
    await session.commit()
    return AlertOut.model_validate(alert, from_attributes=True)
