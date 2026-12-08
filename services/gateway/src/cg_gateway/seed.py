from datetime import UTC, datetime, timedelta

from cg_common.cache import get_cache
from cg_common.config import get_settings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.crypto import secret_hash
from cg_gateway.models import (
    Base,
    Partner,
    PartnerApplication,
    PartnerCredential,
    PartnerUser,
    ServiceEntry,
)

ALL_SCOPES = [
    "railways:read",
    "railways:book",
    "wildlife:read",
    "wildlife:book",
    "immigration:eta.submit",
    "wildlife:group.request",
]

DEV_SECRETS = {
    "cl_cinnamon_concierge_01": "cinnamon-dev-secret",
    "cl_hillcountry_agent": "hillcountry-dev-secret",
    "cl_coastal_agent": "coastal-dev-secret",
    "cl_test_agent": "test-dev-secret",
    "cl_uber_rides_01": "uber-dev-secret",
}

PARTNERS = [
    ("ptr_cinnamon", "Cinnamon Life", "pending", ALL_SCOPES, "cl_cinnamon_concierge_01"),
    ("ptr_hillcountry", "Hill Country Tours (demo)", "active", ALL_SCOPES, "cl_hillcountry_agent"),
    (
        "ptr_coastal",
        "Coastal Stays (demo)",
        "active",
        ["railways:read", "railways:book", "immigration:eta.submit"],
        "cl_coastal_agent",
    ),
    ("ptr_test", "Test Partner", "active", ["railways:read", "railways:book"], "cl_test_agent"),
    (
        "ptr_uber",
        "Uber Sri Lanka (demo)",
        "active",
        ["railways:read", "wildlife:read"],
        "cl_uber_rides_01",
    ),
]

SERVICES = [
    (
        "railways",
        "Train search and booking",
        "railways",
        "mcp",
        ["railways:read", "railways:book"],
        "Capacity changes",
        "1 / 50",
    ),
    (
        "wildlife",
        "Yala status and permits",
        "wildlife",
        "mcp",
        ["wildlife:read", "wildlife:book"],
        "Closures, group permits, refunds",
        "1 / 50",
    ),
    (
        "wildlife_group",
        "Group permit requests",
        "wildlife",
        "a2a",
        ["wildlife:group.request"],
        "Always (warden)",
        "200 on completion",
    ),
    (
        "immigration_eta",
        "ETA application",
        "immigration",
        "a2a",
        ["immigration:eta.submit"],
        "Any rule flags a traveller",
        "50 on completion",
    ),
]


async def reset_and_seed(session: AsyncSession) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(table.delete())
    now = datetime.now(UTC)
    settings = get_settings()
    local_auth = settings.auth_provider == "local"
    hotel_base = settings.hotel_agent_url.rstrip("/")
    for partner_id, name, status, scopes, client_id in PARTNERS:
        resolved_client_id = client_id
        if not local_auth and partner_id == "ptr_cinnamon":
            resolved_client_id = settings.hotel_agent_id or settings.hotel_client_id or client_id
        session.add(
            Partner(
                id=partner_id,
                name=name,
                status=status,
                wso2_client_id=resolved_client_id,
                scopes=scopes if status == "active" else [],
                rate_limit_per_min=60,
                agent_card_url=(
                    f"{hotel_base}/.well-known/agent-card.json"
                    if partner_id == "ptr_cinnamon"
                    else None
                ),
                webhook_url=(
                    f"{hotel_base}/webhooks/ceylongate" if partner_id == "ptr_cinnamon" else None
                ),
                webhook_events=["task.updated", "service.closure", "booking.changed"],
                approved_by="seed" if status == "active" else None,
                approved_at=now if status == "active" else None,
            )
        )
        session.add(
            PartnerCredential(
                id=f"key_{partner_id[4:]}",
                partner_id=partner_id,
                name="Concierge agent" if partner_id == "ptr_cinnamon" else "Booking agent",
                environment="production",
                client_id=resolved_client_id,
                secret_hash=secret_hash(DEV_SECRETS[client_id]) if local_auth else None,
                scopes=scopes,
                expires_at=now + timedelta(days=90),
                created_by="seed",
            )
        )
        if (
            not local_auth
            and partner_id == "ptr_cinnamon"
            and settings.hotel_agent_id
            and settings.hotel_client_id
            and settings.hotel_client_id != resolved_client_id
        ):
            session.add(
                PartnerCredential(
                    id="key_cinnamon_m2m",
                    partner_id=partner_id,
                    name="Concierge M2M client",
                    environment="production",
                    client_id=settings.hotel_client_id,
                    secret_hash=None,
                    scopes=scopes,
                    expires_at=now + timedelta(days=90),
                    created_by="seed",
                )
            )
    session.add(
        PartnerApplication(
            id="app_cinnamon",
            partner_name="Cinnamon Life",
            requested_scopes=ALL_SCOPES,
            contact="s.demel@cinnamon.demo",
            purpose=(
                "Colombo hotel building travel packages for its own guests: rail, Yala safari "
                "permits and ETA applications. Bookings are made for guests only, not resold."
            ),
            agent_card_url=f"{hotel_base}/.well-known/agent-card.json",
            partner_id="ptr_cinnamon",
        )
    )
    session.add_all(
        [
            PartnerUser(
                id="pu_cinnamon_owner",
                partner_id="ptr_cinnamon",
                email="s.demel@cinnamon.demo",
                name="S. de Mel",
                role="owner",
            ),
            PartnerUser(
                id="pu_hillcountry_owner",
                partner_id="ptr_hillcountry",
                email="ops@hillcountry.demo",
                name="Hill Country Ops",
                role="owner",
            ),
            PartnerUser(
                id="pu_uber_owner",
                partner_id="ptr_uber",
                email="mobility@uber.demo",
                name="Uber Mobility Ops",
                role="owner",
            ),
        ]
    )
    session.add_all(
        ServiceEntry(
            service_id=service_id,
            name=name,
            owner_department=owner,
            exposure=exposure,
            scopes=scopes,
            human_decision_rule=rule,
            fee_note=fee,
        )
        for service_id, name, owner, exposure, scopes, rule, fee in SERVICES
    )
    await session.commit()
    # The event stream reads revocations from the cache; a flag left by the old data must not
    # survive the reset.
    for partner_id, _name, status, _scopes, _client_id in PARTNERS:
        await get_cache().revocation_set(partner_id, status == "revoked")


async def is_seeded(session: AsyncSession) -> bool:
    return (await session.scalar(select(Partner.id).limit(1))) is not None
