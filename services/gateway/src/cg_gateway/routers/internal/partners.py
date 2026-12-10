from datetime import UTC, datetime
from typing import Any

from cg_common.cache import get_cache
from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.web import ActingOfficer
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway import periods
from cg_gateway.audit_log import append_audit
from cg_gateway.db import Session
from cg_gateway.models import Partner, PartnerApplication
from cg_gateway.policy import policy_value
from cg_gateway.repositories import PartnerRepository
from cg_gateway.services.partner_urls import check_partner_url

router = APIRouter()


class ApplicationOut(BaseModel):
    id: str
    partner_name: str
    requested_scopes: list[str]
    contact: str
    purpose: str
    agent_card_url: str | None
    ai_summary: dict[str, Any]
    status: str
    partner_id: str | None
    created_at: datetime


@router.get("/applications", response_model=list[ApplicationOut])
async def list_applications(session: Session, status: str | None = None) -> list[ApplicationOut]:
    rows = await PartnerRepository(session).list_applications(status=status)
    return [ApplicationOut.model_validate(row, from_attributes=True) for row in rows]


class SummaryIn(BaseModel):
    ai_summary: dict[str, Any]


@router.put("/applications/{application_id}/summary", response_model=ApplicationOut)
async def store_summary(application_id: str, body: SummaryIn, session: Session) -> ApplicationOut:
    application = await _application(session, application_id)
    application.ai_summary = body.ai_summary
    await PartnerRepository(session).commit()
    return ApplicationOut.model_validate(application, from_attributes=True)


class ApproveIn(BaseModel):
    scopes: list[str] = Field(min_length=1)
    rate_limit_per_min: int | None = Field(default=None, ge=1, le=6000)
    agent_card_url: str | None = None


class RejectIn(BaseModel):
    note: str


async def _application(session: Session, application_id: str) -> PartnerApplication:
    application = await PartnerRepository(session).get_application(application_id)
    if application is None:
        raise CGError("NOT_FOUND", "Application not found")
    return application


@router.post("/applications/{application_id}/approve", response_model=ApplicationOut)
async def approve_application(
    application_id: str, body: ApproveIn, officer: ActingOfficer, session: Session
) -> ApplicationOut:
    repo = PartnerRepository(session)
    application = await _application(session, application_id)
    if application.status != "pending":
        raise CGError("CONFLICT", f"Application is already {application.status}")
    invalid = set(body.scopes) - set(application.requested_scopes)
    if invalid:
        raise CGError("VALIDATION_ERROR", f"Not requested: {', '.join(sorted(invalid))}")
    now = datetime.now(UTC)
    partner = await repo.get_partner(application.partner_id) if application.partner_id else None
    if partner is None:
        partner = Partner(id=f"ptr_{application.id[4:]}", name=application.partner_name)
        repo.add_partner(partner)
        application.partner_id = partner.id
    partner.status = "active"
    partner.scopes = sorted(body.scopes)
    partner.rate_limit_per_min = body.rate_limit_per_min or int(
        await policy_value(session, "partner.default_rate_limit")
    )
    agent_card_url = body.agent_card_url or application.agent_card_url
    if agent_card_url:
        await check_partner_url(agent_card_url)
    partner.agent_card_url = agent_card_url
    partner.approved_by = officer.id
    partner.approved_at = now
    application.status = "approved"
    application.decided_by = officer.id
    application.decided_at = now
    await repo.commit()
    await get_cache().revocation_set(partner.id, False)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="partner.approved",
        resource=partner.id,
        outcome="allowed",
        details={"scopes": partner.scopes, "rate_limit": partner.rate_limit_per_min},
    )
    await publish_event("partner.approved", {"partner_id": partner.id, "scopes": partner.scopes})
    return ApplicationOut.model_validate(application, from_attributes=True)


@router.post("/applications/{application_id}/reject", response_model=ApplicationOut)
async def reject_application(
    application_id: str, body: RejectIn, officer: ActingOfficer, session: Session
) -> ApplicationOut:
    application = await _application(session, application_id)
    if application.status != "pending":
        raise CGError("CONFLICT", f"Application is already {application.status}")
    application.status = "rejected"
    application.decided_by = officer.id
    application.decided_at = datetime.now(UTC)
    application.decision_note = body.note
    await PartnerRepository(session).commit()
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="partner.rejected",
        resource=application.id,
        outcome="allowed",
    )
    return ApplicationOut.model_validate(application, from_attributes=True)


class PartnerOut(BaseModel):
    id: str
    name: str
    status: str
    scopes: list[str]
    rate_limit_per_min: int
    calls_today: int
    fees_month_lkr: int


@router.get("/partners", response_model=list[PartnerOut])
async def list_partners(session: Session) -> list[PartnerOut]:
    repo = PartnerRepository(session)
    partners = await repo.list_partners_ordered()
    calls = await repo.count_calls_by_partner_since(periods.today_start())
    fees = await repo.sum_fees_by_partner_since(periods.month_start())
    return [
        PartnerOut(
            id=partner.id,
            name=partner.name,
            status=partner.status,
            scopes=partner.scopes,
            rate_limit_per_min=partner.rate_limit_per_min,
            calls_today=calls.get(partner.id, 0),
            fees_month_lkr=fees.get(partner.id, 0),
        )
        for partner in partners
    ]


@router.post("/partners/{partner_id}/revoke", response_model=PartnerOut)
async def revoke_partner(partner_id: str, officer: ActingOfficer, session: Session) -> PartnerOut:
    repo = PartnerRepository(session)
    partner = await repo.get_partner(partner_id)
    if partner is None:
        raise CGError("NOT_FOUND", "Partner not found")
    now = datetime.now(UTC)
    partner.status = "revoked"
    for consent in await repo.list_active_consents_for_partner(partner_id):
        consent.revoked_at = now
        consent.revoked_reason = "partner_revoked"
    await repo.commit()
    await get_cache().revocation_set(partner_id, True)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="partner.revoked",
        resource=partner_id,
        outcome="allowed",
    )
    await publish_event("partner.revoked", {"partner_id": partner_id})
    return await list_partners_by_id(session, partner_id)


@router.post("/partners/{partner_id}/reinstate", response_model=PartnerOut)
async def reinstate_partner(
    partner_id: str, officer: ActingOfficer, session: Session
) -> PartnerOut:
    repo = PartnerRepository(session)
    partner = await repo.get_partner(partner_id)
    if partner is None:
        raise CGError("NOT_FOUND", "Partner not found")
    partner.status = "active"
    await repo.commit()
    await get_cache().revocation_set(partner_id, False)
    await append_audit(
        session,
        actor_type="officer",
        actor_id=officer.id,
        action="partner.reinstated",
        resource=partner_id,
        outcome="allowed",
    )
    await publish_event("partner.approved", {"partner_id": partner_id})
    return await list_partners_by_id(session, partner_id)


async def list_partners_by_id(session: Session, partner_id: str) -> PartnerOut:
    return next(row for row in await list_partners(session) if row.id == partner_id)
