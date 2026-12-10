from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date, datetime, time

from cg_common.auth import issue_local_token
from cg_common.cache import set_cache
from cg_common.config import get_settings
from cg_common.internal import IDENTITY_HEADER, Actor, sign_actor
from httpx import ASGITransport, AsyncClient

from tests.pg_test_db import (
    TEST_CACHE_URL,
    TEST_DATABASE_URL,
    ensure_test_database,
    flush_test_redis,
    reset_schemas,
    test_generate_structured,
    test_officer_turn,
)

# The one tester login the hotel agent reads from HOTEL_DEMO_USERNAME / HOTEL_DEMO_PASSWORD.
HOTEL_LOGIN = {"username": "ceylongate-demo", "password": "ceylongate-demo"}

PORTAL_HEADERS = {"X-Internal-Token": "test-portal-token"}
GATEWAY_HEADERS = {"X-Internal-Token": "test-gateway-token"}
TODAY = date(2026, 11, 26)
RUN = "1005-2026-12-05-second"
SLOT = "yala-b5-2026-12-06-morning"


@dataclass
class Gateway:
    client: AsyncClient
    sovereign: AsyncClient
    portal: AsyncClient

    async def deliver_events(self) -> int:
        """Publish every outbox and run every stream consumer until nothing is left, as the
        relay jobs and consumers do in the background when the services run."""
        return await deliver_events()

    async def staff(self, email: str) -> dict[str, str]:
        response = await self.portal.post("/auth/demo-login", json={"email": email})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    async def citizen(self, nic: str = "903450342V") -> dict[str, str]:
        response = await self.portal.post("/auth/demo-login", json={"nic": nic})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    async def partner_token(self, client_id: str, secret: str, scope: str | None = None) -> str:
        data = {"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret}
        if scope:
            data["scope"] = scope
        response = await self.client.post("/local/oauth2/token", data=data)
        assert response.status_code == 200, response.text
        return response.json()["access_token"]

    async def obo_token(self, guest_token: str, agent_token: str) -> str:
        response = await self.client.post(
            "/local/oauth2/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                "subject_token": guest_token,
                "actor_token": agent_token,
            },
        )
        assert response.status_code == 200, response.text
        return response.json()["access_token"]

    async def internal(self, method: str, path: str, actor: Actor | None = None, **kwargs):
        """Call a gateway internal route as the portal, optionally acting for someone."""
        headers = {**PORTAL_HEADERS, **(acting_as(actor) if actor else {})}
        return await self.client.request(method, path, headers=headers, **kwargs)

    async def tool(
        self,
        name: str,
        token: str | None,
        args: dict,
        consent: str | None = None,
        environment: str = "production",
    ):
        from cg_common.auth import verify_token
        from cg_common.errors import CGError
        from cg_gateway.invoke import invoke_tool

        principal = await verify_token(token) if token else None
        try:
            return await invoke_tool(
                name, args, principal, consent_id=consent, environment=environment
            )
        except CGError as error:
            return {"error": error.code}


async def deliver_events() -> int:
    from cg_common.outbox import relay
    from cg_gateway import jobs as gateway_jobs
    from cg_gateway.db import get_database as gateway_database
    from cg_gateway.models import OutboxEvent as GatewayOutbox
    from cg_portal import jobs as portal_jobs
    from cg_portal.db import get_database as portal_database
    from cg_portal.models import OutboxEvent as PortalOutbox
    from cg_sovereign import jobs as sovereign_jobs
    from cg_sovereign.db import get_database as sovereign_database
    from cg_sovereign.models import OutboxEvent as SovereignOutbox

    consumers = [*gateway_jobs.consumers(), *portal_jobs.consumers(), *sovereign_jobs.consumers()]
    total = 0
    while True:
        moved = 0
        async with sovereign_database().session() as session:
            moved += await relay(session, SovereignOutbox, "sovereign-agent")
        async with gateway_database().session() as session:
            moved += await relay(session, GatewayOutbox, "gateway")
        async with portal_database().session() as session:
            moved += await relay(session, PortalOutbox, "gov-portal-api")
        for consumer in consumers:
            moved += await consumer.process_once()
        if moved == 0:
            return total
        total += moved


def as_officer(staff_id: str, *, office: str | None = None, department: str | None = None) -> Actor:
    return Actor(kind="officer", id=staff_id, role="test", office=office, department=department)


def as_supervisor(staff_id: str = "stf_wickramasinghe") -> Actor:
    """A railway supervisor: train and carriage changes need the railways department."""
    return Actor(kind="officer", id=staff_id, role="railways_supervisor", department="railways")


def as_warden(staff_id: str = "stf_perera") -> Actor:
    """A Yala warden: park changes need the office that runs the park."""
    return Actor(
        kind="officer", id=staff_id, role="warden", department="wildlife", office="off_yala"
    )


def as_citizen(nic: str) -> Actor:
    return Actor(kind="citizen", id=nic)


def acting_as(actor: Actor) -> dict[str, str]:
    return {IDENTITY_HEADER: sign_actor(actor)}


async def close_block(gateway: Gateway, block: str = "yala-b5", day: str = "2026-12-06") -> None:
    closed = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "wildlife",
            "action": "close_block",
            "target": block,
            "from_date": day,
            "to_date": day,
            "reason": "Flooded track",
        },
        actor=as_warden(),
    )
    assert closed.status_code == 200, closed.text


def guest_token(subject: str = "anna.mueller", email: str = "anna@example.de") -> str:
    return issue_local_token(
        subject,
        email=email,
        name="Anna Müller",
        azp=get_settings().wso2_ceylongate_client_id,
        email_verified=True,
    )


async def build_system(monkeypatch) -> AsyncIterator[Gateway]:
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("CACHE_URL", TEST_CACHE_URL)
    # Real random counter codes, so verification tests prove what production does.
    monkeypatch.setenv("ASSISTED_DEMO_OTP", "")
    get_settings.cache_clear()
    await ensure_test_database()
    redis_cache = await flush_test_redis()
    set_cache(redis_cache)
    from cg_gateway import db as gateway_db
    from cg_gateway.main import app as gateway_app
    from cg_gateway.ministries.client import use_transport
    from cg_gateway.models import SCHEMA as GATEWAY_SCHEMA
    from cg_gateway.models import Base as GatewayBase
    from cg_gateway.seed import reset_and_seed as seed_gateway
    from cg_gateway.services.a2a_routing import use_sovereign_transport
    from cg_hotel import fleet as hotel_fleet
    from cg_hotel import planner as hotel_planner
    from cg_portal import clients as portal_clients
    from cg_portal import clock as portal_clock
    from cg_portal import db as portal_db
    from cg_portal import demand as portal_demand
    from cg_portal.main import app as portal_app
    from cg_portal.models import SCHEMA as PORTAL_SCHEMA
    from cg_portal.models import Base as PortalBase
    from cg_portal.routers import admin_partners as portal_admin_partners
    from cg_portal.routers import command_box as portal_command_box
    from cg_portal.seed import reset_and_seed as seed_portal
    from cg_sandboxes import common as sandbox_common
    from cg_sandboxes import db as sandbox_db
    from cg_sandboxes.main import app as sandbox_app
    from cg_sandboxes.models import SCHEMA as SANDBOX_SCHEMA
    from cg_sandboxes.models import Base as SandboxBase
    from cg_sandboxes.seed import reset_and_seed as seed_sandbox
    from cg_sovereign import a2a_app as sovereign_a2a
    from cg_sovereign import briefs as sovereign_briefs
    from cg_sovereign import clients as sovereign_clients
    from cg_sovereign import db as sovereign_db
    from cg_sovereign.main import app as sovereign_app
    from cg_sovereign.models import SCHEMA as SOVEREIGN_SCHEMA
    from cg_sovereign.models import Base as SovereignBase

    fixed_now = datetime.combine(TODAY, time(9, 0), tzinfo=sandbox_common.COLOMBO)
    monkeypatch.setattr(sandbox_common, "now_colombo", lambda: fixed_now)
    monkeypatch.setattr(portal_clock, "today", lambda: TODAY)
    monkeypatch.setattr(hotel_planner, "_today", lambda: TODAY)
    monkeypatch.setattr(hotel_fleet, "_today", lambda: TODAY)
    monkeypatch.setattr(portal_command_box, "officer_turn", test_officer_turn)
    for ai_mod in (
        portal_admin_partners,
        portal_demand,
        sovereign_briefs,
    ):
        monkeypatch.setattr(ai_mod, "generate_structured", test_generate_structured)

    databases = (gateway_db, sandbox_db, sovereign_db, portal_db)
    for module in databases:
        module.get_database.cache_clear()
    sovereign_a2a.task_store.cache_clear()
    await reset_schemas(sandbox_db.get_database(), (SANDBOX_SCHEMA,))
    await reset_schemas(gateway_db.get_database(), (GATEWAY_SCHEMA,))
    await reset_schemas(sovereign_db.get_database(), (SOVEREIGN_SCHEMA,))
    await reset_schemas(portal_db.get_database(), (PORTAL_SCHEMA,))
    await sandbox_db.get_database().create_all(SandboxBase)
    await gateway_db.get_database().create_all(GatewayBase)
    await sovereign_db.get_database().create_all(SovereignBase)
    await portal_db.get_database().create_all(PortalBase)
    async with portal_db.get_database().session() as session:
        await seed_portal(session, today=TODAY)
    async with sandbox_db.get_database().session() as session:
        await seed_sandbox(session, today=TODAY)
    async with gateway_db.get_database().session() as session:
        await seed_gateway(session)

    use_transport(ASGITransport(app=sandbox_app))
    use_sovereign_transport(ASGITransport(app=sovereign_app))
    sovereign_clients.use_transport(ASGITransport(app=gateway_app))
    portal_clients.use_transport("gateway", ASGITransport(app=gateway_app))
    portal_clients.use_transport("sovereign", ASGITransport(app=sovereign_app))
    async with (
        AsyncClient(transport=ASGITransport(app=gateway_app), base_url="http://gw") as client,
        AsyncClient(
            transport=ASGITransport(app=sovereign_app),
            base_url="http://sov",
            headers=PORTAL_HEADERS,
        ) as sovereign,
        AsyncClient(transport=ASGITransport(app=portal_app), base_url="http://portal") as portal,
    ):
        yield Gateway(client, sovereign, portal)
    use_transport(None)
    use_sovereign_transport(None)
    sovereign_clients.use_transport(None)
    portal_clients.use_transport("gateway", None)
    portal_clients.use_transport("sovereign", None)
    for module in databases:
        await module.get_database().dispose()
        module.get_database.cache_clear()
    await redis_cache.aclose()
    set_cache(None)
    sovereign_a2a.task_store.cache_clear()
    get_settings.cache_clear()
