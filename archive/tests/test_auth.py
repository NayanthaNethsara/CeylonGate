import json
import time
from pathlib import Path
from typing import Annotated, Any

import jwt
import pytest
from agents_gov.auth import get_token_verifier as get_agents_verifier
from agents_gov.main import app as agents_app
from ceylongate_core import ActorContext, AuthError, JWKSKeyProvider, TokenVerifier
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from gov_mcp_gateway.auth import get_token_verifier as get_gateway_verifier
from gov_mcp_gateway.auth import require_auth as gateway_require_auth
from gov_mcp_gateway.db import configure_database
from gov_mcp_gateway.main import app as gateway_app
from jwt.algorithms import RSAAlgorithm

TEST_ISSUER = "https://api.asgardeo.io/t/ceylongate-test/oauth2/token"


def _generate_rsa_pair() -> tuple[rsa.RSAPrivateKey, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "test-key-1"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "RS256"
    return private_key, jwk_dict


def _mint_token(
    private_key: rsa.RSAPrivateKey,
    *,
    sub: str = "tourist-123",
    act_sub: str | None = None,
    aut: str | None = None,
    scope: str = "mcp:read_wildlife mcp:book_train",
    aud: str | list[str] = "gov-mcp-public",
    iss: str = TEST_ISSUER,
    expires_offset_seconds: int = 300,
    kid: str = "test-key-1",
) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": sub,
        "iss": iss,
        "aud": aud,
        "scope": scope,
        "client_id": "cinnamon-client-1",
        "iat": now,
        "exp": now + expires_offset_seconds,
    }
    if act_sub is not None:
        payload["act"] = {"sub": act_sub}
    if aut is not None:
        payload["aut"] = aut
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": kid})


def _make_verifier(
    jwks_payload: dict[str, Any],
    issuer: str = TEST_ISSUER,
    b2b_client_ids: tuple[str, ...] = (),
) -> TokenVerifier:
    async def load_keys() -> dict[str, Any]:
        return jwks_payload

    provider = JWKSKeyProvider(jwks_url="", keys_loader=load_keys)
    return TokenVerifier(key_provider=provider, issuer=issuer, b2b_client_ids=b2b_client_ids)


async def test_verify_direct_user_token() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    token = _mint_token(private_key, sub="citizen-001")

    actor = await verifier.verify(token, expected_audience="gov-mcp-public")

    assert actor.subject == "citizen-001"
    assert actor.actor_type == "user"
    assert actor.actor_agent_id is None
    assert actor.is_delegated is False
    assert actor.scopes == ["mcp:book_train", "mcp:read_wildlife"]


async def test_verify_delegated_agent_obo_token() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    token = _mint_token(
        private_key,
        sub="tourist-999",
        act_sub="cinnamon-agent-01",
        aut="APPLICATION_USER",
    )

    actor = await verifier.verify(token, expected_audience="gov-mcp-public")

    assert actor.subject == "tourist-999"
    assert actor.actor_agent_id == "cinnamon-agent-01"
    assert actor.actor_type == "delegated_agent"
    assert actor.is_delegated is True


async def test_verify_autonomous_agent_token() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    token = _mint_token(
        private_key,
        sub="immigration-agent-01",
        aut="AGENT",
        aud="gov-mcp-internal",
        scope="mcp:check_eta",
    )

    actor = await verifier.verify(token, expected_audience="gov-mcp-internal")

    assert actor.subject == "immigration-agent-01"
    assert actor.actor_agent_id == "immigration-agent-01"
    assert actor.actor_type == "autonomous_agent"
    assert actor.is_delegated is False


async def test_verify_rejects_expired_bad_sig_wrong_issuer_and_audience() -> None:
    private_key, jwk = _generate_rsa_pair()
    other_private_key, _ = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})

    expired_token = _mint_token(private_key, expires_offset_seconds=-60)
    with pytest.raises(AuthError) as expired_err:
        await verifier.verify(expired_token, expected_audience="gov-mcp-public")
    assert expired_err.value.status_code == 401

    wrong_sig_token = _mint_token(other_private_key)
    with pytest.raises(AuthError) as sig_err:
        await verifier.verify(wrong_sig_token, expected_audience="gov-mcp-public")
    assert sig_err.value.status_code == 401

    wrong_issuer_token = _mint_token(private_key, iss="https://evil.example/oauth2/token")
    with pytest.raises(AuthError) as iss_err:
        await verifier.verify(wrong_issuer_token, expected_audience="gov-mcp-public")
    assert iss_err.value.status_code == 401

    wrong_aud_token = _mint_token(private_key, aud="other-api")
    with pytest.raises(AuthError) as aud_err:
        await verifier.verify(wrong_aud_token, expected_audience="gov-mcp-public")
    assert aud_err.value.status_code == 401


def test_gateway_and_agents_whoami_endpoints(tmp_path: Path) -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    configure_database(f"sqlite+aiosqlite:///{tmp_path / 'auth_whoami.db'}")
    delegated_token = _mint_token(
        private_key,
        sub="tourist-42",
        act_sub="cinnamon-agent-01",
        aut="APPLICATION_USER",
    )

    gateway_app.dependency_overrides[get_gateway_verifier] = lambda: verifier
    agents_app.dependency_overrides[get_agents_verifier] = lambda: verifier
    try:
        with TestClient(gateway_app) as gateway_client, TestClient(agents_app) as agents_client:
            assert gateway_client.get("/api/auth/whoami").status_code == 401
            assert agents_client.get("/api/auth/whoami").status_code == 401

            headers = {"Authorization": f"Bearer {delegated_token}"}
            gw_resp = gateway_client.get("/api/auth/whoami", headers=headers)
            ag_resp = agents_client.get("/api/auth/whoami", headers=headers)

            assert gw_resp.status_code == 200
            assert ag_resp.status_code == 200
            for body in (gw_resp.json(), ag_resp.json()):
                assert body["subject"] == "tourist-42"
                assert body["actor_agent_id"] == "cinnamon-agent-01"
                assert body["actor_type"] == "delegated_agent"
                assert body["scopes"] == ["mcp:book_train", "mcp:read_wildlife"]
    finally:
        gateway_app.dependency_overrides.clear()
        agents_app.dependency_overrides.clear()


def test_scope_and_delegated_agent_enforcement() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})

    test_app = FastAPI()
    test_app.dependency_overrides[get_gateway_verifier] = lambda: verifier

    @test_app.get("/scoped")
    async def read_scoped(
        actor: Annotated[
            ActorContext,
            Depends(
                gateway_require_auth(
                    required_scopes=("mcp:book_train",),
                    expected_audience="gov-mcp-public",
                    require_delegated_agent=True,
                )
            ),
        ],
    ) -> ActorContext:
        return actor

    with TestClient(test_app) as client:
        missing_scope = _mint_token(
            private_key,
            sub="tourist-1",
            act_sub="cinnamon-agent-01",
            aut="APPLICATION_USER",
            scope="mcp:read_wildlife",
        )
        assert (
            client.get("/scoped", headers={"Authorization": f"Bearer {missing_scope}"}).status_code
            == 403
        )

        direct_user = _mint_token(
            private_key,
            sub="tourist-1",
            scope="mcp:book_train",
        )
        assert (
            client.get("/scoped", headers={"Authorization": f"Bearer {direct_user}"}).status_code
            == 403
        )

        valid_delegated = _mint_token(
            private_key,
            sub="tourist-1",
            act_sub="cinnamon-agent-01",
            aut="APPLICATION_USER",
            scope="mcp:book_train mcp:read_wildlife",
        )
        ok_resp = client.get(
            "/scoped",
            headers={"Authorization": f"Bearer {valid_delegated}"},
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["actor_agent_id"] == "cinnamon-agent-01"


async def test_verify_b2b_client_id_classified_as_delegated_agent() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]}, b2b_client_ids=("cinnamon-client-1",))

    spa_token = _mint_token(private_key, sub="tourist-555")
    spa_actor = await verifier.verify(spa_token, expected_audience="gov-mcp-public")
    assert spa_actor.actor_type == "delegated_agent"
    assert spa_actor.actor_agent_id == "b2b-client:cinnamon-client-1"
    assert spa_actor.is_delegated is True

    obo_token = _mint_token(private_key, sub="tourist-555", act_sub="explicit-agent-01")
    obo_actor = await verifier.verify(obo_token, expected_audience="gov-mcp-public")
    assert obo_actor.actor_type == "delegated_agent"
    assert obo_actor.actor_agent_id == "explicit-agent-01"
    assert obo_actor.is_delegated is True
