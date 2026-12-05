import time

import jwt
import pytest
from cg_common.errors import CGError
from cg_common.internal import (
    IDENTITY_AUDIENCE,
    IDENTITY_HEADER,
    IDENTITY_ISSUER,
    Actor,
    caller_for,
    identity_private_key,
    sign_actor,
    verify_actor,
)
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import ASGITransport, AsyncClient

from tests.system import (
    GATEWAY_HEADERS,
    PORTAL_HEADERS,
    SLOT,
    Gateway,
    acting_as,
    as_citizen,
    as_officer,
    close_block,
)

SOVEREIGN_HEADERS = {"X-Internal-Token": "test-sovereign-token"}
PAUSE = "/internal/services/wildlife/disable"


def _token(key: ec.EllipticCurvePrivateKey, **overrides: object) -> str:
    now = int(time.time())
    claims = {
        "iss": IDENTITY_ISSUER,
        "aud": IDENTITY_AUDIENCE,
        "sub": "stf_admin",
        "kind": "officer",
        "iat": now,
        "exp": now + 60,
        **overrides,
    }
    return jwt.encode(claims, key, algorithm="ES256")


def test_each_service_token_names_its_service() -> None:
    assert caller_for("test-portal-token") == "portal"
    assert caller_for("test-gateway-token") == "gateway"
    assert caller_for("test-sovereign-token") == "sovereign"
    assert caller_for("test-internal-token") is None
    assert caller_for(None) is None


def test_signed_identity_round_trips() -> None:
    actor = Actor(kind="officer", id="stf_admin", role="admin", department="tourism")
    assert verify_actor(sign_actor(actor)) == actor


def test_forged_and_expired_identities_are_refused() -> None:
    forged = _token(ec.generate_private_key(ec.SECP256R1()))
    expired = _token(identity_private_key(), iat=int(time.time()) - 600, exp=int(time.time()) - 60)
    wrong_audience = _token(identity_private_key(), aud="someone-else")
    for token, message in (
        (forged, "Acting identity is not valid"),
        (expired, "Acting identity has expired"),
        (wrong_audience, "Acting identity is not valid"),
    ):
        with pytest.raises(CGError) as refused:
            verify_actor(token)
        assert refused.value.message == message


async def test_gateway_refuses_services_that_may_not_call_a_route(gateway: Gateway) -> None:
    officer = acting_as(as_officer("stf_admin"))
    body = {"reason": "Flood response"}
    no_token = await gateway.client.post(PAUSE, json=body, headers=officer)
    wrong_service = await gateway.client.post(
        PAUSE, json=body, headers={**SOVEREIGN_HEADERS, **officer}
    )
    portal_on_sovereign_route = await gateway.client.post(
        "/internal/a2a/updates",
        headers=PORTAL_HEADERS,
        json={"task_id": "t", "partner_id": "p", "skill": "s", "case_id": "c", "state": "x"},
    )
    assert no_token.status_code == 401
    assert wrong_service.status_code == 403
    assert portal_on_sovereign_route.status_code == 403


async def test_sovereign_and_ministries_refuse_the_wrong_caller(gateway: Gateway) -> None:
    gateway_on_portal_route = await gateway.sovereign.get(
        "/internal/cases", headers=GATEWAY_HEADERS
    )
    portal_on_a2a = await gateway.sovereign.post(
        "/a2a", headers=PORTAL_HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "GetTask"}
    )
    from cg_sandboxes.main import app as sandboxes

    async with AsyncClient(transport=ASGITransport(app=sandboxes), base_url="http://sbx") as sbx:
        sovereign_on_ministry = await sbx.get(
            "/immigration/travellers/P1234567", headers=SOVEREIGN_HEADERS
        )
    portal_on_case_route = await gateway.client.post(
        "/internal/immigration/etas", headers=PORTAL_HEADERS, json={}
    )
    assert gateway_on_portal_route.status_code == 403
    assert portal_on_a2a.status_code == 401
    assert sovereign_on_ministry.status_code == 403
    assert portal_on_case_route.status_code == 403


async def test_officer_routes_need_a_signed_officer(gateway: Gateway) -> None:
    body = {"reason": "Flood response"}
    missing = await gateway.internal("POST", PAUSE, json=body)
    forged = await gateway.client.post(
        PAUSE,
        json=body,
        headers={
            **PORTAL_HEADERS,
            IDENTITY_HEADER: _token(ec.generate_private_key(ec.SECP256R1())),
        },
    )
    as_a_citizen = await gateway.internal("POST", PAUSE, json=body, actor=as_citizen("903450342V"))
    assert missing.status_code == 401
    assert missing.json()["error"]["message"] == "Acting identity required"
    assert forged.status_code == 401
    assert as_a_citizen.status_code == 403


async def test_actor_comes_from_the_signature_not_the_body(gateway: Gateway) -> None:
    paused = await gateway.internal(
        "POST",
        PAUSE,
        json={"reason": "Flood response", "by": "stf_someone_else"},
        actor=as_officer("stf_admin"),
    )
    assert paused.status_code == 200, paused.text
    entry = (await gateway.internal("GET", "/internal/audit?limit=1")).json()[0]
    assert entry["action"] == "service.paused"
    assert entry["actor_id"] == "stf_admin"


async def test_citizen_routes_act_only_for_the_signed_citizen(gateway: Gateway) -> None:
    profile = await gateway.internal(
        "GET", "/internal/citizen/profile", actor=as_citizen("903450342V")
    )
    officer = await gateway.internal(
        "GET", "/internal/citizen/profile", actor=as_officer("stf_admin")
    )
    assert profile.status_code == 200, profile.text
    assert profile.json()["name"]
    assert officer.status_code == 403


async def test_refund_needs_the_permit_owner_and_the_signed_officer_approves(
    gateway: Gateway,
) -> None:
    citizen = as_citizen("903450342V")
    permit = await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 2}},
        actor=citizen,
    )
    assert permit.status_code == 200, permit.text
    body = {"permit_no": permit.json()["permit_no"], "reason": "Block closed"}
    still_open = await gateway.internal(
        "POST", "/internal/wildlife/refunds", json=body, actor=citizen
    )
    assert still_open.json()["error"]["code"] == "CONFLICT"
    await close_block(gateway)
    someone_else = await gateway.internal(
        "POST", "/internal/wildlife/refunds", json=body, actor=as_citizen("200012345678")
    )
    refund = await gateway.internal("POST", "/internal/wildlife/refunds", json=body, actor=citizen)
    assert someone_else.status_code == 404
    assert refund.status_code == 201, refund.text
    approved = await gateway.internal(
        "POST",
        f"/internal/wildlife/refunds/{refund.json()['refund_id']}/decision",
        json={"status": "approved", "approved_by": "stf_someone_else"},
        actor=as_officer("stf_perera"),
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approved_by"] == "stf_perera"
