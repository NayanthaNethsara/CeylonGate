from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.ids import new_id
from cg_common.sealing import seal, unseal
from cg_common.web import CurrentPrincipal
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_gateway.audit_log import append_audit
from cg_gateway.crypto import traveller_token
from cg_gateway.db import Session
from cg_gateway.models import Consent, ConsentRequest, Partner
from cg_gateway.pipeline import ACTIONS
from cg_gateway.pipeline.checks import live_key, resolve_partner_id
from cg_gateway.policy import policy_value
from cg_gateway.repositories import ConsentRepository, PartnerRepository

router = APIRouter(prefix="/consents", tags=["consents"])

ITEM_OWNERS = {
    "railways": "Sri Lanka Railways",
    "wildlife": "Department of Wildlife Conservation",
    "immigration": "Department of Immigration and Emigration",
}


class TravellerIn(BaseModel):
    document_no: str = Field(description="Passport number or NIC, held by government only")
    name: str


class ConsentItemIn(BaseModel):
    action: Literal[
        "railways.book_seats",
        "wildlife.book_permit",
        "immigration.eta_application",
        "wildlife.group_permit_request",
    ]
    label: str
    detail: str
    pax: int = Field(ge=1, le=12)
    run_id: str | None = None
    slot_id: str | None = None
    block_id: str | None = None
    date: str | None = None
    max_amount_lkr: int | None = None


class ConsentRequestIn(BaseModel):
    purpose: str
    items: list[ConsentItemIn] = Field(min_length=1, max_length=8)
    travellers: list[TravellerIn] = Field(min_length=1, max_length=12)


class TravellerTokenOut(BaseModel):
    token: str
    name: str


class ConsentRequestCreated(BaseModel):
    consent_request_id: str
    consent_url: str
    traveller_tokens: list[TravellerTokenOut]


class ConsentItemView(BaseModel):
    label: str
    detail: str
    owner: str


class ConsentRequestView(BaseModel):
    id: str
    status: str
    partner_name: str
    partner_since: datetime | None
    purpose: str
    lifetime_minutes: int
    items: list[ConsentItemView]
    travellers: list[str] | None = None
    consent_id: str | None = None
    expires_at: datetime | None = None


async def _partner_for(session: Session, principal: Any) -> Partner:
    if principal.kind == "user" or not await resolve_partner_id(session, principal):
        raise CGError("FORBIDDEN", "Only partner agents can request consent")
    await live_key(session, principal)
    partner = (
        await PartnerRepository(session).get_partner(principal.partner_id)
        if principal.partner_id
        else None
    )
    if partner is None or partner.status != "active":
        raise CGError("PARTNER_PENDING", "Only active partners can request consent")
    return partner


@router.post("/requests", response_model=ConsentRequestCreated, status_code=201)
async def create_request(
    body: ConsentRequestIn, principal: CurrentPrincipal, session: Session
) -> ConsentRequestCreated:
    partner = await _partner_for(session, principal)
    for item in body.items:
        if ACTIONS[item.action].scope not in partner.scopes:
            raise CGError("SCOPE_MISSING", f"Partner is not granted {ACTIONS[item.action].scope}")
    tokens = {
        traveller_token(): {"id": traveller.document_no.strip().upper(), "name": traveller.name}
        for traveller in body.travellers
    }
    repo = ConsentRepository(session)
    request = ConsentRequest(
        id=new_id("cnr"),
        partner_id=partner.id,
        user_ref=principal.user_ref if principal.kind == "obo" else None,
        purpose=body.purpose,
        items=[item.model_dump(exclude_none=True) for item in body.items],
        travellers_enc={"sealed": seal(tokens)},
    )
    repo.add_request(request)
    await repo.commit()
    await publish_event(
        "consent.requested", {"partner_id": partner.id, "consent_request_id": request.id}
    )
    return ConsentRequestCreated(
        consent_request_id=request.id,
        consent_url=f"{get_settings().gov_web_url}/consent/{request.id}",
        traveller_tokens=[
            TravellerTokenOut(token=token, name=value["name"]) for token, value in tokens.items()
        ],
    )


async def _load(session: Session, request_id: str) -> ConsentRequest:
    request = await ConsentRepository(session).get_request(request_id)
    if request is None:
        raise CGError("NOT_FOUND", "Consent request not found")
    return request


@router.get("/requests/{request_id}", response_model=ConsentRequestView)
async def read_request(
    request_id: str, principal: CurrentPrincipal, session: Session
) -> ConsentRequestView:
    request = await _load(session, request_id)
    partner = await PartnerRepository(session).get_partner(request.partner_id)
    assert partner is not None
    await resolve_partner_id(session, principal)
    is_partner = principal.kind != "user" and principal.partner_id == request.partner_id
    is_guest = (
        principal.kind == "user"
        and principal.issued_to(get_settings().wso2_ceylongate_client_id)
        and request.user_ref in (None, principal.user_ref)
    )
    if not (is_partner or is_guest):
        raise CGError("FORBIDDEN", "Not your consent request")
    consent = None
    if request.status == "approved":
        consent = await ConsentRepository(session).get_consent_by_request_id(request.id)
    travellers = None
    if is_guest:
        travellers = [value["name"] for value in unseal(request.travellers_enc["sealed"]).values()]
    return ConsentRequestView(
        id=request.id,
        status=request.status,
        partner_name=partner.name,
        partner_since=partner.approved_at,
        purpose=request.purpose,
        lifetime_minutes=int(await policy_value(session, "consent.lifetime_minutes")),
        items=[
            ConsentItemView(
                label=item["label"],
                detail=item["detail"],
                owner=ITEM_OWNERS[item["action"].split(".")[0]],
            )
            for item in request.items
        ],
        travellers=travellers,
        consent_id=consent.id if consent is not None else None,
        expires_at=consent.expires_at if consent is not None else None,
    )


def _require_guest(principal: Any, request: ConsentRequest) -> str:
    if principal.kind != "user" or not principal.user_ref:
        raise CGError("FORBIDDEN", "The guest must sign in to answer this request")
    principal.require_app(get_settings().wso2_ceylongate_client_id)
    if request.user_ref not in (None, principal.user_ref):
        raise CGError("FORBIDDEN", "This request was made for another guest")
    return principal.user_ref


@router.post("/requests/{request_id}/approve", response_model=ConsentRequestView)
async def approve_request(
    request_id: str, principal: CurrentPrincipal, session: Session
) -> ConsentRequestView:
    request = await _load(session, request_id)
    guest = _require_guest(principal, request)
    if request.status != "pending":
        raise CGError("CONFLICT", f"This request is already {request.status}")
    lifetime = int(await policy_value(session, "consent.lifetime_minutes"))
    consent = Consent(
        id=new_id("cns"),
        request_id=request.id,
        partner_id=request.partner_id,
        user_ref=guest,
        scopes=sorted({ACTIONS[item["action"]].scope for item in request.items}),
        purpose=request.purpose,
        limits=request.items,
        used={},
        travellers_enc=request.travellers_enc,
        expires_at=datetime.now(UTC) + timedelta(minutes=lifetime),
    )
    request.status = "approved"
    request.user_ref = guest
    repo = ConsentRepository(session)
    repo.add_consent(consent)
    await repo.commit()
    await append_audit(
        session,
        actor_type="user",
        actor_id=guest,
        on_behalf_of=guest,
        action="consent.granted",
        resource=consent.id,
        outcome="allowed",
        details={"partner_id": request.partner_id, "scopes": consent.scopes},
    )
    await publish_event(
        "consent.granted",
        {
            "partner_id": request.partner_id,
            "consent_request_id": request.id,
            "consent_id": consent.id,
        },
    )
    return await read_request(request_id, principal, session)


@router.post("/requests/{request_id}/deny", response_model=ConsentRequestView)
async def deny_request(
    request_id: str, principal: CurrentPrincipal, session: Session
) -> ConsentRequestView:
    request = await _load(session, request_id)
    guest = _require_guest(principal, request)
    if request.status != "pending":
        raise CGError("CONFLICT", f"This request is already {request.status}")
    request.status = "denied"
    request.user_ref = guest
    await ConsentRepository(session).commit()
    await append_audit(
        session,
        actor_type="user",
        actor_id=guest,
        on_behalf_of=guest,
        action="consent.denied",
        resource=request.id,
        outcome="allowed",
        details={"partner_id": request.partner_id},
    )
    await publish_event(
        "consent.denied", {"partner_id": request.partner_id, "consent_request_id": request.id}
    )
    return await read_request(request_id, principal, session)
