import json
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx2
import jwt
import pytest
from ceylongate_core import ActorContext, JWKSKeyProvider, TokenVerifier
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from gov_mcp_gateway.auth import get_token_verifier
from gov_mcp_gateway.db import (
    close_db,
    configure_database,
    init_db,
    open_session,
    seed_database,
)
from gov_mcp_gateway.main import app as gateway_app
from gov_mcp_gateway.main import app_lifespan
from gov_mcp_gateway.repositories import (
    get_governance_metrics,
    list_audit_logs,
    list_park_blocks,
)
from gov_mcp_gateway.services import (
    GovernanceError,
    SlidingWindowRateLimiter,
    book_train_seat,
    check_eta_status,
    default_rate_limiter,
    hash_identity,
    issue_wildlife_permit,
    search_trains,
    update_park_block,
)
from jwt.algorithms import RSAAlgorithm

TEST_ISSUER = "https://api.asgardeo.io/t/ceylongate-test/oauth2/token"


def _generate_rsa_pair() -> tuple[rsa.RSAPrivateKey, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "gateway-test-key"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "RS256"
    return private_key, jwk_dict


def _mint_token(
    private_key: rsa.RSAPrivateKey,
    *,
    sub: str,
    act_sub: str | None = None,
    aut: str | None = None,
    scope: str,
    aud: str,
) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": sub,
        "iss": TEST_ISSUER,
        "aud": aud,
        "scope": scope,
        "client_id": "test-client",
        "iat": now,
        "exp": now + 300,
    }
    if act_sub is not None:
        payload["act"] = {"sub": act_sub}
    if aut is not None:
        payload["aut"] = aut
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "gateway-test-key"})


def _make_verifier(jwks_payload: dict[str, Any]) -> TokenVerifier:
    async def load_keys() -> dict[str, Any]:
        return jwks_payload

    provider = JWKSKeyProvider(jwks_url="", keys_loader=load_keys)
    return TokenVerifier(key_provider=provider, issuer=TEST_ISSUER)


def _delegated_b2b_actor() -> ActorContext:
    return ActorContext(
        subject="tourist-01",
        actor_agent_id="cinnamon-agent-01",
        actor_type="delegated_agent",
        client_id="cinnamon-app",
        scopes=["mcp:read_wildlife", "mcp:read_trains", "mcp:book_train", "mcp:issue_permit"],
        audiences=["gov-mcp-public"],
        issuer=TEST_ISSUER,
        expires_at=int(time.time()) + 300,
    )


def _citizen_actor() -> ActorContext:
    return ActorContext(
        subject="citizen-01",
        actor_agent_id=None,
        actor_type="user",
        client_id="ceylongate-app",
        scopes=["mcp:read_wildlife", "mcp:issue_permit"],
        audiences=["gov-mcp-public"],
        issuer=TEST_ISSUER,
        expires_at=int(time.time()) + 300,
    )


def _officer_actor() -> ActorContext:
    return ActorContext(
        subject="warden@yala.gov.lk",
        actor_agent_id=None,
        actor_type="user",
        client_id="ceylongate-app",
        scopes=["mcp:update_park_status", "gov:read_audit"],
        audiences=["gov-mcp-internal"],
        issuer=TEST_ISSUER,
        expires_at=int(time.time()) + 300,
    )


def _immigration_agent_actor() -> ActorContext:
    return ActorContext(
        subject="gov-immigration-agent",
        actor_agent_id="gov-immigration-agent",
        actor_type="autonomous_agent",
        client_id="gov-immigration-agent",
        scopes=["mcp:check_eta"],
        audiences=["gov-mcp-internal"],
        issuer=TEST_ISSUER,
        expires_at=int(time.time()) + 300,
    )


@pytest.fixture
async def isolated_db(tmp_path: Path) -> AsyncIterator[None]:
    default_rate_limiter.reset()
    configure_database(f"sqlite+aiosqlite:///{tmp_path / 'gateway_test.db'}")
    await init_db()
    async with open_session() as session:
        await seed_database(session)
    try:
        yield
    finally:
        default_rate_limiter.reset()
        await close_db()


async def test_seed_database_is_idempotent(isolated_db: None) -> None:
    async with open_session() as session:
        await seed_database(session)
        blocks = await list_park_blocks(session)
        trains = await search_trains(session, _delegated_b2b_actor())

    assert [block.block_code for block in blocks] == ["Yala-1", "Yala-2", "Yala-5"]
    assert all(block.status == "OPEN" for block in blocks)
    assert [train["train_code"] for train in trains] == ["SLR-1007", "SLR-1005"]


async def test_yala_closure_and_permit_metering(isolated_db: None) -> None:
    officer = _officer_actor()
    b2b_actor = _delegated_b2b_actor()
    citizen = _citizen_actor()
    limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)

    async with open_session() as session:
        updated = await update_park_block(
            session,
            officer,
            block_code="Yala-1",
            status="CLOSED",
            reason="Flooding",
            reopens_at="2026-11-25",
        )
        assert updated["status"] == "CLOSED"

        with pytest.raises(GovernanceError) as closed_err:
            await issue_wildlife_permit(
                session,
                b2b_actor,
                block_code="Yala-1",
                visit_date="2026-11-23",
                visitor_name="Alice Sterling",
                visitor_id="GB9948210",
                rate_limiter=limiter,
            )
        assert closed_err.value.status_code == 409

        b2b_permit = await issue_wildlife_permit(
            session,
            b2b_actor,
            block_code="Yala-5",
            visit_date="2026-11-23",
            visitor_name="Alice Sterling",
            visitor_id="GB9948210",
            visitor_count=2,
            rate_limiter=limiter,
        )
        assert b2b_permit["permit_number"].startswith("DWC-")
        assert b2b_permit["fee_lkr"] == 50
        assert b2b_permit["visitor_id_hash"] == hash_identity("GB9948210")

        citizen_permit = await issue_wildlife_permit(
            session,
            citizen,
            block_code="Yala-5",
            visit_date="2026-11-23",
            visitor_name="Nimal Perera",
            visitor_id="901234567V",
            rate_limiter=limiter,
        )
        assert citizen_permit["fee_lkr"] == 0

        metrics = await get_governance_metrics(session)
        assert metrics["commercial_calls"] == 1
        assert metrics["denied_calls"] == 1
        assert metrics["total_revenue_lkr"] == 50


async def test_train_booking_and_anti_scalping_rate_limit(isolated_db: None) -> None:
    b2b_actor = _delegated_b2b_actor()
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)

    async with open_session() as session:
        kandy_ella = await search_trains(
            session,
            b2b_actor,
            origin="Kandy",
            destination="Ella",
        )
        assert len(kandy_ella) == 2

        booking = await book_train_seat(
            session,
            b2b_actor,
            train_code="SLR-1005",
            travel_date="2026-11-24",
            passenger_name="Alice Sterling",
            passenger_id="GB9948210",
            seat_count=2,
            rate_limiter=limiter,
        )
        assert booking["pnr"].startswith("SLR-")
        assert booking["remaining_seats"] == 22
        assert booking["total_fare_lkr"] == 6000
        assert booking["fee_lkr"] == 50
        assert booking["passenger_id_hash"] == hash_identity("GB9948210")

        await book_train_seat(
            session,
            b2b_actor,
            train_code="SLR-1005",
            travel_date="2026-11-24",
            passenger_name="Alice Sterling",
            passenger_id="GB9948210",
            seat_count=1,
            rate_limiter=limiter,
        )

        with pytest.raises(GovernanceError) as rate_err:
            await book_train_seat(
                session,
                b2b_actor,
                train_code="SLR-1005",
                travel_date="2026-11-24",
                passenger_name="Alice Sterling",
                passenger_id="GB9948210",
                seat_count=1,
                rate_limiter=limiter,
            )
        assert rate_err.value.status_code == 429

        with pytest.raises(GovernanceError) as seat_err:
            await book_train_seat(
                session,
                b2b_actor,
                train_code="SLR-1007",
                travel_date="2026-11-24",
                passenger_name="Alice Sterling",
                passenger_id="PASSPORT-SEAT-TEST",
                seat_count=99,
                rate_limiter=limiter,
            )
        assert seat_err.value.status_code == 409
        after_oversell = await search_trains(session, b2b_actor, origin="Kandy", destination="Ella")
        slr_1007 = next(train for train in after_oversell if train["train_code"] == "SLR-1007")
        assert slr_1007["available_seats"] == 18

        audits = await list_audit_logs(session, limit=10)
        assert any(
            entry.status == "DENIED" and entry.detail == "Anti-scalping rate limit exceeded"
            for entry in audits
        )
        assert any(
            entry.status == "DENIED" and "only has 18 seats available" in (entry.detail or "")
            for entry in audits
        )


async def test_immigration_eta_minimal_verdict(isolated_db: None) -> None:
    agent = _immigration_agent_actor()
    async with open_session() as session:
        valid = await check_eta_status(session, agent, passport_number="gb9948210")
        expired = await check_eta_status(session, agent, passport_number="DE4410922")
        missing = await check_eta_status(session, agent, passport_number="ZZ0000000")
        audits = await list_audit_logs(session, limit=10)

    assert valid["found"] is True
    assert valid["eligible"] is True
    assert valid["eta_status"] == "VALID"
    assert "holder_name" not in valid

    assert expired["found"] is True
    assert expired["eligible"] is False
    assert expired["eta_status"] == "EXPIRED"

    assert missing["found"] is False
    assert missing["eligible"] is False
    assert missing["eta_status"] == "NOT_FOUND"

    eta_details = [entry.detail for entry in audits if entry.action == "check_eta_status"]
    assert eta_details == ["eta=NOT_FOUND", "eta=EXPIRED", "eta=VALID"]
    for entry in audits:
        for raw_passport in ("GB9948210", "DE4410922", "ZZ0000000"):
            assert raw_passport not in (entry.detail or "")
            assert raw_passport not in entry.resource


def test_mcp_auth_boundaries_and_audit_endpoints(tmp_path: Path) -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    configure_database(f"sqlite+aiosqlite:///{tmp_path / 'http_test.db'}")
    gateway_app.dependency_overrides[get_token_verifier] = lambda: verifier

    public_token = _mint_token(
        private_key,
        sub="tourist-1",
        act_sub="cinnamon-agent-01",
        aut="APPLICATION_USER",
        scope="mcp:read_wildlife mcp:book_train",
        aud="gov-mcp-public",
    )
    audit_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="gov:read_audit",
        aud="gov-mcp-internal",
    )

    try:
        with TestClient(gateway_app) as client:
            assert client.post("/mcp/public/", json={}).status_code == 401
            assert client.post("/mcp/internal/", json={}).status_code == 401
            assert (
                client.post(
                    "/mcp/internal/",
                    headers={"Authorization": f"Bearer {public_token}"},
                    json={},
                ).status_code
                == 401
            )

            assert (
                client.get(
                    "/api/audit",
                    headers={"Authorization": f"Bearer {public_token}"},
                ).status_code
                == 401
            )

            missing_scope_internal = _mint_token(
                private_key,
                sub="warden@yala.gov.lk",
                scope="mcp:update_park_status",
                aud="gov-mcp-internal",
            )
            assert (
                client.get(
                    "/api/audit",
                    headers={"Authorization": f"Bearer {missing_scope_internal}"},
                ).status_code
                == 403
            )

            audit_resp = client.get(
                "/api/audit",
                headers={"Authorization": f"Bearer {audit_token}"},
            )
            metrics_resp = client.get(
                "/api/metrics",
                headers={"Authorization": f"Bearer {audit_token}"},
            )
            assert audit_resp.status_code == 200
            assert metrics_resp.status_code == 200
            assert metrics_resp.json()["total_calls"] == 0

            yala_resp = client.get("/api/parks/yala")
            assert yala_resp.status_code == 200
            assert [block["block_code"] for block in yala_resp.json()] == [
                "Yala-1",
                "Yala-2",
                "Yala-5",
            ]

            trains_resp = client.get("/api/trains")
            assert trains_resp.status_code == 200
            assert [train["train_code"] for train in trains_resp.json()] == [
                "SLR-1007",
                "SLR-1005",
            ]

            assert (
                client.get(
                    "/api/records/bookings",
                    headers={"Authorization": f"Bearer {public_token}"},
                ).status_code
                == 401
            )
            assert (
                client.get(
                    "/api/records/bookings",
                    headers={"Authorization": f"Bearer {missing_scope_internal}"},
                ).status_code
                == 403
            )
            records_resp = client.get(
                "/api/records/bookings",
                headers={"Authorization": f"Bearer {audit_token}"},
            )
            assert records_resp.status_code == 200
            assert records_resp.json() == {"permits": [], "train_bookings": []}

            cors_resp = client.options(
                "/health",
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "GET",
                },
            )
            assert cors_resp.status_code == 200
            assert cors_resp.headers["access-control-allow-origin"] == "http://localhost:3000"
    finally:
        gateway_app.dependency_overrides.clear()


async def test_fastmcp_end_to_end_resource_tool_and_audit(tmp_path: Path) -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    default_rate_limiter.reset()
    configure_database(f"sqlite+aiosqlite:///{tmp_path / 'mcp_e2e.db'}")
    gateway_app.dependency_overrides[get_token_verifier] = lambda: verifier

    officer_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="mcp:update_park_status gov:read_audit",
        aud="gov-mcp-internal",
    )
    b2b_token = _mint_token(
        private_key,
        sub="tourist-77",
        act_sub="cinnamon-agent-01",
        aut="APPLICATION_USER",
        scope="mcp:read_wildlife mcp:read_trains mcp:book_train mcp:issue_permit",
        aud="gov-mcp-public",
    )

    def make_asgi_factory(token: str) -> Any:
        def factory(**kwargs: Any) -> httpx2.AsyncClient:
            kwargs.pop("headers", None)
            return httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=gateway_app),
                base_url="http://testserver",
                headers={"Authorization": f"Bearer {token}"},
                **kwargs,
            )

        return factory

    try:
        async with app_lifespan(gateway_app):
            internal_transport = StreamableHttpTransport(
                url="http://testserver/mcp/internal/",
                httpx_client_factory=make_asgi_factory(officer_token),
            )
            async with Client(internal_transport) as internal_client:
                await internal_client.call_tool(
                    "update_park_block_status",
                    {"block_code": "Yala-1", "status": "CLOSED", "reason": "Flooding"},
                )

            public_transport = StreamableHttpTransport(
                url="http://testserver/mcp/public/",
                httpx_client_factory=make_asgi_factory(b2b_token),
            )
            async with Client(public_transport) as public_client:
                resource_contents = await public_client.read_resource("gov://wildlife/yala/status")
                blocks = json.loads(resource_contents[0].text)
                yala_1 = next(item for item in blocks if item["block_code"] == "Yala-1")
                assert yala_1["status"] == "CLOSED"

                permit_result = await public_client.call_tool(
                    "issue_wildlife_permit",
                    {
                        "block_code": "Yala-5",
                        "visit_date": "2026-11-25",
                        "visitor_name": "Alice Sterling",
                        "visitor_id": "GB9948210",
                    },
                )
                assert permit_result.data["fee_lkr"] == 50

                booking_result = await public_client.call_tool(
                    "book_train_seat",
                    {
                        "train_code": "SLR-1005",
                        "travel_date": "2026-11-25",
                        "passenger_name": "Alice Sterling",
                        "passenger_id": "GB9948210",
                    },
                )
                assert booking_result.data["fee_lkr"] == 50

            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=gateway_app),
                base_url="http://testserver",
                headers={"Authorization": f"Bearer {officer_token}"},
            ) as audit_http:
                records_resp = await audit_http.get("/api/records/bookings")
                assert records_resp.status_code == 200
                records = records_resp.json()
                assert len(records["permits"]) == 1
                assert records["permits"][0]["visitor_id_hash"] == hash_identity("GB9948210")
                assert records["permits"][0]["actor_agent_id"] == "cinnamon-agent-01"
                assert len(records["train_bookings"]) == 1
                assert records["train_bookings"][0]["passenger_id_hash"] == hash_identity(
                    "GB9948210"
                )

            async with open_session() as session:
                metrics = await get_governance_metrics(session)
                assert metrics["total_revenue_lkr"] == 100
                assert metrics["commercial_calls"] == 2
                assert metrics["total_calls"] == 4
    finally:
        default_rate_limiter.reset()
        gateway_app.dependency_overrides.clear()
