import pytest
from cg_common.auth import issue_local_token
from cg_common.config import get_settings

from tests.gateway.test_pipeline import FAMILY, HILL, TRAIN_ITEM
from tests.system import Gateway, guest_token

GOV_WEB = "ceylongate-web"
HOTEL_WEB = "cinnamon-web"
MCP = "http://localhost:8000/mcp"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _staff_token(email: str, **claims) -> str:
    defaults = {"azp": GOV_WEB, "email_verified": True, "amr": ["pwd", "totp"]}
    return issue_local_token(email, email=email, **(defaults | claims))


async def test_portal_refuses_tokens_issued_for_another_app(gateway: Gateway) -> None:
    hotel_token = _staff_token("k.perera@wildlife.gov.lk", azp=HOTEL_WEB)
    refused = await gateway.portal.get("/me", headers=_bearer(hotel_token))
    assert refused.status_code == 401
    assert "another application" in refused.json()["error"]["message"]
    accepted = await gateway.portal.get(
        "/me", headers=_bearer(_staff_token("k.perera@wildlife.gov.lk"))
    )
    assert accepted.status_code == 200


async def test_staff_need_an_authenticator_code_and_a_verified_email(gateway: Gateway) -> None:
    password_only = _staff_token("k.perera@wildlife.gov.lk", amr=["pwd"])
    assert (await gateway.portal.get("/tasks", headers=_bearer(password_only))).status_code == 401
    unverified = _staff_token("k.perera@wildlife.gov.lk", email_verified=False)
    assert (await gateway.portal.get("/tasks", headers=_bearer(unverified))).status_code == 403


async def test_mcp_answers_401_with_resource_metadata(gateway: Gateway) -> None:
    from cg_gateway.main import mcp_app

    async with mcp_app.lifespan(mcp_app):
        missing = await gateway.client.post("/mcp/", json={})
        assert missing.status_code == 401
        challenge = missing.headers["www-authenticate"]
        assert 'resource_metadata="' in challenge and "oauth-protected-resource" in challenge

        person = await gateway.client.post("/mcp/", json={}, headers=_bearer(guest_token()))
        assert person.status_code == 401
        assert "partner agent" in person.json()["error"]["message"]

        wrong_audience = issue_local_token(
            "cl_hillcountry_agent", ["railways:read"], aut="AGENT", aud="https://other.example"
        )
        refused = await gateway.client.post("/mcp/", json={}, headers=_bearer(wrong_audience))
        assert refused.status_code == 401

    metadata = (await gateway.client.get("/.well-known/oauth-protected-resource")).json()
    assert metadata["resource"] == MCP and metadata["authorization_servers"]


async def test_wardens_act_only_for_their_own_park_office(gateway: Gateway) -> None:
    from cg_portal.db import get_database
    from cg_portal.models import Staff

    async with get_database().session() as session:
        session.add(
            Staff(
                id="stf_hq_warden",
                name="HQ Warden",
                email="hq.warden@wildlife.gov.lk",
                department_id="wildlife",
                office_id="off_wildlife_hq",
                role="warden",
                status="active",
            )
        )
        await session.commit()
    elsewhere = await gateway.staff("hq.warden@wildlife.gov.lk")
    draft = (
        await gateway.portal.post(
            "/command-box/interpret", headers=elsewhere, json={"text": "Close Block 2 for 2 days"}
        )
    ).json()
    # The assistant drafts nothing for an office that runs no park, so there is nothing to
    # confirm.
    assert draft["changes"] == [] and draft["warnings"] and draft["status"] == "answered"
    change = {
        "service": "wildlife",
        "action": "close_block",
        "target": "yala-b2",
        "from_date": "2026-12-06",
        "to_date": "2026-12-07",
        "reason": "Flooding",
        "interpretation": "Close Block 2.",
    }
    nothing = await gateway.portal.post(
        f"/command-box/{draft['id']}/confirm", headers=elsewhere, json={"changes": [change]}
    )
    assert nothing.status_code == 409
    assert (await gateway.portal.get("/workbench/refunds", headers=elsewhere)).status_code == 403

    # A warden's own draft, sent back with another park's block, is refused.
    yala = await gateway.staff("k.perera@wildlife.gov.lk")
    own = (
        await gateway.portal.post(
            "/command-box/interpret", headers=yala, json={"text": "Close Block 2 for 2 days"}
        )
    ).json()
    refused = await gateway.portal.post(
        f"/command-box/{own['id']}/confirm",
        headers=yala,
        json={"changes": [change | {"target": "udawalawe-b1"}]},
    )
    assert refused.status_code == 403
    assert "another office" in refused.json()["error"]["message"]


async def test_department_admin_reads_department_audit_only(gateway: Gateway) -> None:
    warden = await gateway.staff("k.perera@wildlife.gov.lk")
    draft = (
        await gateway.portal.post(
            "/command-box/interpret", headers=warden, json={"text": "Close Block 3 for 1 day"}
        )
    ).json()
    await gateway.portal.post(f"/command-box/{draft['id']}/confirm", headers=warden, json={})
    supervisor = await gateway.staff("n.wickramasinghe@railway.gov.lk")
    await gateway.portal.post("/supervisor/scan", headers=supervisor)
    wildlife_admin = await gateway.staff("m.fernando@wildlife.gov.lk")
    rows = (await gateway.portal.get("/auditor/audit", headers=wildlife_admin)).json()
    assert any(row["actor_id"] == "stf_perera" for row in rows)
    assert {row["actor_id"] for row in rows} <= {"stf_perera", "stf_fernando"}


async def test_partner_portal_roles(gateway: Gateway) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import PartnerUser

    async with get_database().session() as session:
        for role in ("finance", "developer"):
            session.add(
                PartnerUser(
                    id=f"pu_hill_{role}",
                    partner_id="ptr_hillcountry",
                    email=f"{role}@hillcountry.demo",
                    name=role.title(),
                    role=role,
                )
            )
        await session.commit()
    finance = _bearer(guest_token("hill.finance", "finance@hillcountry.demo"))
    developer = _bearer(guest_token("hill.developer", "developer@hillcountry.demo"))
    assert (await gateway.client.get("/partner/billing", headers=finance)).status_code == 200
    assert (await gateway.client.get("/partner/billing", headers=developer)).status_code == 403
    deliveries = await gateway.client.get("/partner/webhook/deliveries", headers=finance)
    assert deliveries.status_code == 403
    hotel_app = issue_local_token(
        "hill.finance", email="finance@hillcountry.demo", azp=HOTEL_WEB, email_verified=True
    )
    assert (await gateway.client.get("/partner/me", headers=_bearer(hotel_app))).status_code == 401


async def test_revoked_key_cannot_request_consent(gateway: Gateway) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import PartnerCredential
    from sqlalchemy import func

    agent = await gateway.partner_token(*HILL)
    async with get_database().session() as session:
        key = await session.get(PartnerCredential, "key_hillcountry")
        key.revoked_at = func.now()
        await session.commit()
    refused = await gateway.client.post(
        "/consents/requests",
        headers=_bearer(agent),
        json={"purpose": "Trip", "items": [TRAIN_ITEM], "travellers": FAMILY},
    )
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "KEY_REVOKED"


async def test_token_exchange_needs_a_guest_token_from_a_known_app(gateway: Gateway) -> None:
    agent = await gateway.partner_token(*HILL)
    stray = issue_local_token("anna.mueller", email="anna@example.de", azp="unknown-app")
    exchanged = await gateway.client.post(
        "/local/oauth2/token",
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "subject_token": stray,
            "actor_token": agent,
        },
    )
    assert exchanged.status_code == 401


async def test_revoked_key_and_wrong_audience_cannot_follow_up_a2a(gateway: Gateway) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import A2ARoute, PartnerCredential
    from sqlalchemy import func

    agent = await gateway.partner_token(*HILL)
    async with get_database().session() as session:
        session.add(
            A2ARoute(
                task_id="tsk_hill_follow_1",
                partner_id="ptr_hillcountry",
                skill="eta_application",
                status="submitted",
            )
        )
        await session.commit()

    wrong_aud = issue_local_token(
        "cl_hillcountry_agent",
        ["immigration:eta.submit"],
        cg_partner_id="ptr_hillcountry",
        client_id="cl_hillcountry_agent",
        aud="https://other.example",
    )
    bad_aud_resp = (
        await gateway.client.post(
            "/a2a/sovereign",
            headers=_bearer(wrong_aud),
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "GetTask",
                "params": {"id": "tsk_hill_follow_1"},
            },
        )
    ).json()
    assert bad_aud_resp["error"]["data"]["code"] == "UNAUTHENTICATED"

    async with get_database().session() as session:
        key = await session.get(PartnerCredential, "key_hillcountry")
        assert key is not None
        key.revoked_at = func.now()
        await session.commit()

    revoked_resp = (
        await gateway.client.post(
            "/a2a/sovereign",
            headers=_bearer(agent),
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "GetTask",
                "params": {"id": "tsk_hill_follow_1"},
            },
        )
    ).json()
    assert revoked_resp["error"]["data"]["code"] == "KEY_REVOKED"


async def test_wso2_mode_blocks_local_credential_create_and_rotate_but_allows_revoke(
    gateway: Gateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import PartnerUser

    async with get_database().session() as session:
        session.add(
            PartnerUser(
                id="pu_hill_dev",
                partner_id="ptr_hillcountry",
                email="dev@hillcountry.demo",
                name="Dev",
                role="developer",
            )
        )
        await session.commit()

    dev_headers = _bearer(guest_token("hill.dev", "dev@hillcountry.demo"))
    wso2_settings = get_settings().model_copy(update={"auth_provider": "wso2"})
    monkeypatch.setattr("cg_gateway.routers.partner_portal.get_settings", lambda: wso2_settings)

    created = await gateway.client.post(
        "/partner/credentials",
        headers=dev_headers,
        json={"name": "New Agent", "scopes": ["railways:read"], "environment": "production"},
    )
    assert created.status_code == 403

    rotated = await gateway.client.post(
        "/partner/credentials/key_hillcountry/rotate",
        headers=dev_headers,
    )
    assert rotated.status_code == 403

    revoked = await gateway.client.post(
        "/partner/credentials/key_hillcountry/revoke",
        headers=dev_headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked_at"] is not None


async def test_officers_change_only_their_own_departments_services(gateway: Gateway) -> None:
    """The gateway checks the department itself, so a portal bug cannot let a warden cancel a
    train or a supervisor close a park block."""
    from tests.system import RUN, as_supervisor, as_warden

    day = "2026-12-05"
    cancel = {
        "service": "railways",
        "action": "cancel_run",
        "target": "1005",
        "from_date": day,
        "to_date": day,
        "reason": "Test",
    }
    warden_cancels = await gateway.internal(
        "POST", "/internal/state-changes", json=cancel, actor=as_warden()
    )
    assert warden_cancels.status_code == 403
    warden_adds = await gateway.internal(
        "POST", "/internal/capacity", json={"run_id": RUN, "seats": 60}, actor=as_warden()
    )
    assert warden_adds.status_code == 403
    warden_fares = await gateway.internal(
        "PATCH",
        "/internal/railways/trains/1005",
        json={"fares_lkr": {"second": 1}},
        actor=as_warden(),
    )
    assert warden_fares.status_code == 403

    close = cancel | {"service": "wildlife", "action": "close_block", "target": "yala-b1"}
    supervisor_closes = await gateway.internal(
        "POST", "/internal/state-changes", json=close, actor=as_supervisor()
    )
    assert supervisor_closes.status_code == 403
