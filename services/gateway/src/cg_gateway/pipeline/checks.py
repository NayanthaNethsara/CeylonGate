import ipaddress
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime

from cg_common.auth import Principal
from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.ids import user_ref
from cg_common.sealing import unseal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.ministries import railways, wildlife
from cg_gateway.models import Booking, Consent, Partner, PartnerCredential, ServiceEntry
from cg_gateway.pipeline.context import CallContext
from cg_gateway.policy import policy_value

Check = Callable[[AsyncSession, CallContext], Awaitable[None]]


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


async def resolve_partner_id(session: AsyncSession, principal: Principal) -> str | None:
    if principal.partner_id:
        return principal.partner_id
    if not principal.agent_client_id:
        return None
    key = await session.scalar(
        select(PartnerCredential).where(PartnerCredential.client_id == principal.agent_client_id)
    )
    if key is not None:
        principal.partner_id = key.partner_id
    return principal.partner_id


def require_resource_audience(principal: Principal) -> None:
    settings = get_settings()
    if settings.auth_provider == "local" or settings.wso2_mcp_audience_check:
        principal.require_app(settings.wso2_mcp_resource)


async def authenticate(session: AsyncSession, ctx: CallContext) -> None:
    if ctx.principal is None:
        raise CGError("UNAUTHENTICATED", "Bearer token required")
    await resolve_partner_id(session, ctx.principal)
    if ctx.channel == "partner":
        if not ctx.principal.partner_id:
            raise CGError("FORBIDDEN", "This token is not issued to a registered partner")
        require_resource_audience(ctx.principal)


async def active_partner(session: AsyncSession, partner_id: str) -> Partner:
    partner = await session.get(Partner, partner_id)
    if partner is None:
        raise CGError("FORBIDDEN", "Unknown partner")
    if partner.status == "revoked":
        raise CGError("PARTNER_REVOKED", "This partner's access has been switched off")
    if partner.status != "active":
        raise CGError("PARTNER_PENDING", "This partner has not been approved yet")
    return partner


async def partner_status(session: AsyncSession, ctx: CallContext) -> None:
    if ctx.channel != "partner":
        return
    assert ctx.partner_id is not None
    ctx.partner = await active_partner(session, ctx.partner_id)


async def live_key(session: AsyncSession, principal: Principal) -> PartnerCredential:
    key = await session.scalar(
        select(PartnerCredential).where(
            PartnerCredential.client_id == principal.agent_client_id,
            PartnerCredential.partner_id == principal.partner_id,
        )
    )
    if key is None:
        raise CGError("KEY_REVOKED", "This agent key is not registered for the partner")
    if key.revoked_at is not None:
        raise CGError("KEY_REVOKED", "This agent key has been revoked")
    if _aware(key.expires_at) <= datetime.now(UTC):
        raise CGError("KEY_EXPIRED", "This agent key has expired")
    return key


async def live_partner_agent(session: AsyncSession, principal: Principal) -> Partner:
    """For partner routes outside the pipeline: an approved partner calling with a live key."""
    require_resource_audience(principal)
    if not await resolve_partner_id(session, principal):
        raise CGError("FORBIDDEN", "This token is not issued to a registered partner")
    partner = await active_partner(session, str(principal.partner_id))
    await live_key(session, principal)
    return partner


async def credential(session: AsyncSession, ctx: CallContext) -> None:
    if ctx.channel != "partner" or ctx.principal is None:
        return
    key = await live_key(session, ctx.principal)
    now = datetime.now(UTC)
    if key.environment != ctx.environment:
        raise CGError(
            "WRONG_ENVIRONMENT",
            f"This is a {key.environment} key; the call targets {ctx.environment}",
        )
    if ctx.environment == "sandbox" and ctx.action.billed_on_completion:
        raise CGError("WRONG_ENVIRONMENT", "Delegated government tasks run in production only")
    if key.ip_allowlist and ctx.client_ip:
        address = ipaddress.ip_address(ctx.client_ip)
        if not any(address in ipaddress.ip_network(cidr) for cidr in key.ip_allowlist):
            raise CGError("IP_NOT_ALLOWED", "Calls from this address are not allowed")
    key.last_used_at = now
    ctx.credential = key
    ctx.billable = key.environment == "production"


async def service_enabled(session: AsyncSession, ctx: CallContext) -> None:
    service = await session.get(ServiceEntry, ctx.action.service)
    if service is not None and not service.enabled:
        raise CGError("SERVICE_PAUSED", f"{service.name} is paused: {service.disabled_reason}")


async def scope(_session: AsyncSession, ctx: CallContext) -> None:
    if ctx.channel != "partner" or ctx.principal is None:
        return
    needed = ctx.action.scope
    granted = ctx.partner.scopes if ctx.partner else []
    key_scopes = ctx.credential.scopes if ctx.credential else []
    if not (ctx.principal.has_scope(needed) and needed in granted and needed in key_scopes):
        raise CGError("SCOPE_MISSING", f"This call needs the {needed} scope")


def _matches(item: dict, ctx: CallContext) -> bool:
    if item.get("action") != ctx.action.name:
        return False
    for target in ("run_id", "slot_id", "block_id", "date"):
        if target in item and str(item[target]) != str(ctx.params.get(target, "")):
            return False
    return True


async def consent(session: AsyncSession, ctx: CallContext) -> None:
    if ctx.channel != "partner":
        if ctx.action.booking:
            ctx.traveller_ids = [str(value) for value in ctx.params.get("travellers", [])]
            ctx.traveller_refs = [user_ref(value) for value in ctx.traveller_ids]
        return
    if not ctx.action.needs_consent:
        return
    if not ctx.consent_id:
        raise CGError("CONSENT_REQUIRED", "This action needs the guest's consent")
    # The guest's approval on CeylonGate is the delegation. A partner agent may present it
    # with its own token; an OBO token must also be for the guest who approved.
    if ctx.principal is None or ctx.principal.kind not in ("obo", "partner_agent"):
        raise CGError("CONSENT_REQUIRED", "Present the consent with a partner agent token")
    # Locked until the call commits, so two parallel calls cannot both use one consent item.
    record = await session.get(Consent, ctx.consent_id, with_for_update=True)
    now = datetime.now(UTC)
    if (
        record is None
        or record.revoked_at is not None
        or _aware(record.expires_at) <= now
        or record.partner_id != ctx.partner_id
        or (ctx.principal.kind == "obo" and record.user_ref != ctx.principal.user_ref)
    ):
        raise CGError("CONSENT_INVALID", "The consent is missing, expired or not for this caller")
    ctx.consent = record
    ctx.consent_user_ref = record.user_ref
    if not ctx.action.booking and ctx.action.name.endswith(("cancel_booking", "cancel_permit")):
        return
    index = next(
        (position for position, item in enumerate(record.limits) if _matches(item, ctx)), None
    )
    if index is None:
        raise CGError("CONSENT_EXCEEDED", "The guest did not consent to this action")
    item = record.limits[index]
    if record.used.get(str(index)):
        raise CGError("CONSENT_EXCEEDED", "This consent item has already been used")
    tokens = [str(token) for token in ctx.params.get("travellers", [])]
    travellers = unseal(record.travellers_enc["sealed"]) if record.travellers_enc else {}
    if any(token not in travellers for token in tokens):
        raise CGError("CONSENT_EXCEEDED", "A traveller is not covered by the consent")
    pax = int(ctx.params.get("pax") or len(tokens) or 1)
    if pax > int(item.get("pax", pax)) or len(tokens) > int(item.get("pax", len(tokens))):
        raise CGError("CONSENT_EXCEEDED", "More people than the guest agreed to")
    if "max_amount_lkr" in item:
        fee = int(await policy_value(session, f"fee.{ctx.action.name}"))
        if fee > int(item["max_amount_lkr"]):
            raise CGError("CONSENT_EXCEEDED", "The fee is above what the guest agreed to")
    ctx.consent_item = index
    ctx.traveller_ids = [travellers[token]["id"] for token in tokens]
    ctx.traveller_refs = [user_ref(value) for value in ctx.traveller_ids]


async def rate_limit(_session: AsyncSession, ctx: CallContext) -> None:
    if ctx.channel != "partner" or ctx.partner is None:
        return
    per_minute = ctx.partner.rate_limit_per_min
    allowed = await get_cache().rate_limit_take(
        f"partner:{ctx.partner.id}", per_minute, per_minute / 60
    )
    if not allowed:
        raise CGError("RATE_LIMITED", "Too many requests; slow down")


def slot_date(slot_id: str) -> date:
    return date.fromisoformat(slot_id.split("-", 2)[2].rsplit("-", 1)[0])


async def _service_date(ctx: CallContext) -> date:
    if ctx.action.name == "railways.book_seats":
        run = await railways.run(ctx.params["run_id"])
        return date.fromisoformat(run["date"])
    return slot_date(str(ctx.params["slot_id"]))


async def identity_limit(session: AsyncSession, ctx: CallContext) -> None:
    if not ctx.action.booking or not ctx.traveller_refs:
        return
    service = ctx.action.name.split(".")[0]
    day = await _service_date(ctx)
    ctx.params["service_date"] = day
    target = ctx.params.get("run_id") or ctx.params.get("slot_id")
    per_run = int(await policy_value(session, "limits.seats_per_traveller_per_run"))
    per_day_key = (
        "limits.train_bookings_per_traveller_per_day"
        if service == "railways"
        else "limits.permits_per_traveller_per_day"
    )
    per_day = int(await policy_value(session, per_day_key))
    rows = await session.scalars(
        select(Booking).where(
            Booking.service == service,
            Booking.status == "booked",
            Booking.service_date == day,
        )
    )
    existing = list(rows)
    for ref in ctx.traveller_refs:
        same_target = sum(
            1 for row in existing if row.target == target and ref in row.traveller_refs
        )
        same_day = sum(1 for row in existing if ref in row.traveller_refs)
        if service == "railways" and same_target >= per_run:
            raise CGError("IDENTITY_LIMIT", "A traveller already has a seat on this train")
        if same_day >= per_day:
            raise CGError("IDENTITY_LIMIT", "A traveller has reached the daily booking limit")


async def quota(_session: AsyncSession, ctx: CallContext) -> None:
    if not ctx.action.booking:
        return
    if ctx.action.name == "railways.book_seats":
        record = await railways.run(ctx.params["run_id"])
        if record["status"] == "cancelled":
            raise CGError("RUN_CANCELLED", f"Train {record['train_no']} is cancelled on this date")
        units = len(ctx.traveller_ids)
    else:
        slots = await wildlife.slots(on=slot_date(ctx.params["slot_id"]))
        record = next((slot for slot in slots if slot["slot_id"] == ctx.params["slot_id"]), None)
        if record is None:
            raise CGError("NOT_FOUND", "Safari slot not found")
        if record["block_status"] == "closed":
            raise CGError("BLOCK_CLOSED", f"{record['block_name']} is closed on this date")
        units = 1
    channel_available = record[
        "available_citizen" if ctx.channel == "citizen" else "available_partner"
    ]
    if units > channel_available:
        if ctx.channel == "partner" and units <= record["available_citizen"]:
            raise CGError("NO_PARTNER_AVAILABILITY", "Remaining places are kept for citizens")
        raise CGError("NO_AVAILABILITY", "Not enough places left")


ACCESS_CHECKS: list[tuple[str, Check]] = [
    ("authenticate", authenticate),
    ("partner_status", partner_status),
    ("credential", credential),
    ("service_enabled", service_enabled),
    ("scope", scope),
]

LIMIT_CHECKS: list[tuple[str, Check]] = [
    ("consent", consent),
    ("rate_limit", rate_limit),
    ("identity_limit", identity_limit),
    ("quota", quota),
]
