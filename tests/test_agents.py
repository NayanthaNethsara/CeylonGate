import base64
import json
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import jwt
import pytest
from agent_b2b.concierge_agent import (
    build_concierge_agent,
)
from agent_b2b.concierge_agent import (
    close_session_service as close_b2b_sessions,
)
from agent_b2b.concierge_agent import (
    configure_session_service as configure_b2b_sessions,
)
from agent_b2b.main import app as b2b_app
from agent_b2b.main import get_concierge_runner
from agent_b2b.main import get_token_verifier as get_b2b_verifier
from agents_gov.agents import (
    build_citizen_agent,
    build_immigration_agent,
    build_officer_agent,
)
from agents_gov.agents.mcp import WSO2AgentTokenProvider
from agents_gov.auth import get_token_verifier as get_agents_verifier
from agents_gov.main import app as agents_app
from agents_gov.routes.agents import get_agent_runner
from agents_gov.runner import (
    close_session_service as close_gov_sessions,
)
from agents_gov.runner import (
    configure_session_service as configure_gov_sessions,
)
from ceylongate_core import (
    AgentTurnResult,
    JWKSKeyProvider,
    LLMConfigError,
    ProtocolTraceStep,
    Settings,
    TokenVerifier,
    apply_trace_responses_from_event,
    extract_trace_steps_from_event,
    resolve_adk_model,
)
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.models import Gemini
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.mcp_tool import McpToolset
from jwt.algorithms import RSAAlgorithm

TEST_ISSUER = "https://api.asgardeo.io/t/ceylongate-test/oauth2/token"


def _generate_rsa_pair() -> tuple[rsa.RSAPrivateKey, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "agents-test-key"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "RS256"
    return private_key, jwk_dict


def _mint_token(
    private_key: rsa.RSAPrivateKey,
    *,
    sub: str,
    scope: str,
    aud: str,
    act_sub: str | None = None,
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
        payload["aut"] = "APPLICATION_USER"
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "agents-test-key"})


def _make_verifier(jwks_payload: dict[str, Any]) -> TokenVerifier:
    async def load_keys() -> dict[str, Any]:
        return jwks_payload

    provider = JWKSKeyProvider(jwks_url="", keys_loader=load_keys)
    return TokenVerifier(key_provider=provider, issuer=TEST_ISSUER)


def test_resolve_adk_model() -> None:
    no_key_settings = Settings(
        gov_llm_provider="gemini",
        gov_llm_model="gemini-2.5-flash",
        google_api_key="",
        gov_llm_api_key="",
    )
    assert resolve_adk_model("gov", no_key_settings) == "gemini-2.5-flash"

    fallback_key_settings = Settings(
        gov_llm_provider="gemini",
        gov_llm_model="gemini-2.5-flash",
        google_api_key="test-key",
        gov_llm_api_key="",
    )
    gemini_model = resolve_adk_model("gov", fallback_key_settings)
    assert isinstance(gemini_model, Gemini)
    assert gemini_model.model == "gemini-2.5-flash"
    assert gemini_model.client_kwargs == {"api_key": "test-key"}

    zone_key_settings = Settings(
        gov_llm_provider="gemini",
        gov_llm_model="gemini-2.5-flash",
        google_api_key="fallback-key",
        gov_llm_api_key="zone-key",
    )
    zone_gemini = resolve_adk_model("gov", zone_key_settings)
    assert isinstance(zone_gemini, Gemini)
    assert zone_gemini.client_kwargs == {"api_key": "zone-key"}

    gemma_settings = Settings(
        gov_llm_provider="openai_compatible",
        gov_llm_model="openai/gemma-4-12b-it",
        gov_llm_api_base="https://api.roar-ai.example/v1",
        gov_llm_api_key="roar-test-key",
    )
    resolved = resolve_adk_model("gov", gemma_settings)
    assert isinstance(resolved, LiteLlm)
    assert resolved.model == "openai/gemma-4-12b-it"

    with pytest.raises(LLMConfigError):
        resolve_adk_model("gov", Settings(gov_llm_provider="unknown", gov_llm_model="x"))

    with pytest.raises(LLMConfigError):
        resolve_adk_model("b2b", Settings(b2b_llm_provider="gemini", b2b_llm_model=" "))


async def test_agent_builders_enforce_protocol_boundaries() -> None:
    settings = Settings(
        gov_mcp_gateway_url="http://gateway.local:8000",
        agents_gov_url="http://agents.local:8001",
    )

    immigration = build_immigration_agent(bearer_token="imm-tok", settings=settings)
    assert isinstance(immigration.tools[0], McpToolset)
    assert immigration.tools[0]._connection_params.url == "http://gateway.local:8000/mcp/internal/"
    assert immigration.tools[0].tool_filter == ["check_eta_status"]

    officer = build_officer_agent(bearer_token="off-tok", settings=settings)
    assert isinstance(officer.tools[0], McpToolset)
    assert officer.tools[0]._connection_params.url == "http://gateway.local:8000/mcp/internal/"
    assert officer.tools[0].tool_filter == ["update_park_block_status"]

    citizen = build_citizen_agent(bearer_token="cit-tok", settings=settings)
    assert isinstance(citizen.tools[0], McpToolset)
    assert citizen.tools[0]._connection_params.url == "http://gateway.local:8000/mcp/public/"
    assert citizen.tools[0]._use_mcp_resources is True

    concierge = build_concierge_agent(bearer_token="b2b-tok", settings=settings)
    try:
        assert isinstance(concierge.tools[0], McpToolset)
        assert concierge.tools[0]._connection_params.url == "http://gateway.local:8000/mcp/public/"
        assert "/mcp/internal" not in concierge.tools[0]._connection_params.url
        assert concierge.tools[0]._use_mcp_resources is True
        assert concierge.tools[0]._connection_params.headers == {"Authorization": "Bearer b2b-tok"}
        assert len(concierge.sub_agents) == 1
        remote = concierge.sub_agents[0]
        assert isinstance(remote, RemoteA2aAgent)
        assert (
            remote._agent_card_source
            == "http://agents.local:8001/a2a/immigration/.well-known/agent-card.json"
        )
    finally:
        for sub_agent in concierge.sub_agents:
            client = getattr(sub_agent, "_httpx_client", None)
            if client is not None and not client.is_closed:
                await client.aclose()


async def test_database_session_service_persists_across_restarts(tmp_path: Path) -> None:
    gov_db = f"sqlite+aiosqlite:///{tmp_path / 'gov_sessions.db'}"
    b2b_db = f"sqlite+aiosqlite:///{tmp_path / 'b2b_sessions.db'}"

    gov_svc = configure_gov_sessions(gov_db)
    await gov_svc.create_session(
        app_name="gov_officer_publisher_agent",
        user_id="u1",
        session_id="s1",
    )
    await close_gov_sessions()

    gov_svc_reopened = configure_gov_sessions(gov_db)
    gov_loaded = await gov_svc_reopened.get_session(
        app_name="gov_officer_publisher_agent",
        user_id="u1",
        session_id="s1",
    )
    assert gov_loaded is not None
    assert gov_loaded.id == "s1"
    await close_gov_sessions()

    b2b_svc = configure_b2b_sessions(b2b_db)
    await b2b_svc.create_session(app_name="cinnamon_life_concierge", user_id="g1", session_id="b1")
    await close_b2b_sessions()

    b2b_svc_reopened = configure_b2b_sessions(b2b_db)
    b2b_loaded = await b2b_svc_reopened.get_session(
        app_name="cinnamon_life_concierge",
        user_id="g1",
        session_id="b1",
    )
    assert b2b_loaded is not None
    assert b2b_loaded.id == "b1"
    await close_b2b_sessions()


def test_a2a_discovery_and_rpc_auth() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    agents_app.dependency_overrides[get_agents_verifier] = lambda: verifier
    wrong_aud_token = _mint_token(
        private_key,
        sub="tourist-88",
        scope="mcp:read_wildlife",
        aud="unrelated-app",
    )

    try:
        with TestClient(agents_app) as client:
            card_resp = client.get("/a2a/immigration/.well-known/agent-card.json")
            assert card_resp.status_code == 200
            card = card_resp.json()
            assert card["name"] == "gov_immigration_agent"
            assert card["supportedInterfaces"][0]["url"].endswith("/a2a/immigration")

            unauth_rpc = client.post("/a2a/immigration", json={"jsonrpc": "2.0", "id": "1"})
            assert unauth_rpc.status_code == 401

            bad_rpc = client.post(
                "/a2a/immigration",
                headers={"Authorization": "Bearer not-a-jwt"},
                json={"jsonrpc": "2.0", "id": "1"},
            )
            assert bad_rpc.status_code == 401

            wrong_aud_rpc = client.post(
                "/a2a/immigration",
                headers={"Authorization": f"Bearer {wrong_aud_token}"},
                json={"jsonrpc": "2.0", "id": "1"},
            )
            assert wrong_aud_rpc.status_code == 401
    finally:
        agents_app.dependency_overrides.clear()


def test_officer_and_citizen_endpoints() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    captured_calls: list[dict[str, Any]] = []

    async def fake_runner(agent: Any, **kwargs: Any) -> str:
        captured_calls.append({"agent": agent, **kwargs})
        return f"handled:{kwargs['message']}"

    agents_app.dependency_overrides[get_agents_verifier] = lambda: verifier
    agents_app.dependency_overrides[get_agent_runner] = lambda: fake_runner

    officer_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="mcp:update_park_status",
        aud="gov-mcp-internal",
    )
    no_scope_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="mcp:read_wildlife",
        aud="gov-mcp-internal",
    )
    citizen_token = _mint_token(
        private_key,
        sub="citizen@demo.lk",
        scope="mcp:read_wildlife",
        aud="gov-mcp-public",
    )

    try:
        with TestClient(agents_app) as client:
            assert (
                client.post("/api/officer/publish", json={"message": "Close Yala-1"}).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/officer/publish",
                    headers={"Authorization": f"Bearer {no_scope_token}"},
                    json={"message": "Close Yala-1"},
                ).status_code
                == 403
            )

            off_resp = client.post(
                "/api/officer/publish",
                headers={"Authorization": f"Bearer {officer_token}"},
                json={"message": "Close Yala-1 for flooding", "session_id": "off-sess-1"},
            )
            assert off_resp.status_code == 200
            assert off_resp.json()["session_id"] == "off-sess-1"
            assert off_resp.json()["actor"]["subject"] == "warden@yala.gov.lk"
            assert captured_calls[0]["agent"].tools[0]._connection_params.headers == {
                "Authorization": f"Bearer {officer_token}"
            }

            assert (
                client.post(
                    "/api/citizen/assist",
                    headers={"Authorization": f"Bearer {citizen_token}"},
                    json={"message": "Check doc", "image_base64": "%%%invalid%%%"},
                ).status_code
                == 400
            )

            encoded_img = base64.b64encode(b"fake-jpeg-bytes").decode("ascii")
            assert (
                client.post(
                    "/api/citizen/assist",
                    headers={"Authorization": f"Bearer {citizen_token}"},
                    json={
                        "message": "Check doc",
                        "image_base64": encoded_img,
                        "image_mime_type": "image/gif",
                    },
                ).status_code
                == 400
            )

            oversized_img = base64.b64encode(b"x" * (5 * 1024 * 1024 + 1)).decode("ascii")
            assert (
                client.post(
                    "/api/citizen/assist",
                    headers={"Authorization": f"Bearer {citizen_token}"},
                    json={
                        "message": "Check doc",
                        "image_base64": oversized_img,
                        "image_mime_type": "image/png",
                    },
                ).status_code
                == 413
            )

            cit_resp = client.post(
                "/api/citizen/assist",
                headers={"Authorization": f"Bearer {citizen_token}"},
                json={
                    "message": "Check my Grama Niladhari letter",
                    "image_base64": encoded_img,
                    "image_mime_type": "image/png",
                },
            )
            assert cit_resp.status_code == 200
            assert captured_calls[1]["image_bytes"] == b"fake-jpeg-bytes"
            assert captured_calls[1]["image_mime_type"] == "image/png"
    finally:
        agents_app.dependency_overrides.clear()


async def test_concierge_chat_forwards_token() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    b2b_token = _mint_token(
        private_key,
        sub="tourist-88",
        scope="mcp:read_wildlife mcp:read_trains mcp:book_train mcp:issue_permit",
        aud="gov-mcp-public",
    )
    wrong_aud_token = _mint_token(
        private_key,
        sub="tourist-88",
        scope="mcp:read_wildlife",
        aud="unrelated-app",
    )
    captured: list[dict[str, Any]] = []

    async def fake_runner(agent: Any, **kwargs: Any) -> str:
        try:
            captured.append({"agent": agent, **kwargs})
            return "Planned Ella and Yala-5 itinerary"
        finally:
            for sub_agent in agent.sub_agents:
                client = getattr(sub_agent, "_httpx_client", None)
                if client is not None and not client.is_closed:
                    await client.aclose()

    b2b_app.dependency_overrides[get_b2b_verifier] = lambda: verifier
    b2b_app.dependency_overrides[get_concierge_runner] = lambda: fake_runner
    try:
        with TestClient(b2b_app) as client:
            bad_token_resp = client.post(
                "/api/concierge/chat",
                headers={"Origin": "http://localhost:3001", "Authorization": "Bearer not-a-jwt"},
                json={"message": "Plan my 5-day Ella and Yala trip", "user_id": "spoofed-user"},
            )
            assert bad_token_resp.status_code == 401
            assert (
                bad_token_resp.headers.get("access-control-allow-origin") == "http://localhost:3001"
            )

            wrong_aud_resp = client.post(
                "/api/concierge/chat",
                headers={
                    "Origin": "http://localhost:3001",
                    "Authorization": f"Bearer {wrong_aud_token}",
                },
                json={"message": "Plan my 5-day Ella and Yala trip", "user_id": "spoofed-user"},
            )
            assert wrong_aud_resp.status_code == 401
            assert (
                wrong_aud_resp.headers.get("access-control-allow-origin") == "http://localhost:3001"
            )
            assert len(captured) == 0

            resp = client.post(
                "/api/concierge/chat",
                headers={"Authorization": f"Bearer {b2b_token}"},
                json={
                    "message": "Plan my 5-day Ella and Yala trip",
                    "user_id": "spoofed-user",
                    "session_id": "trip-88",
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["reply"] == "Planned Ella and Yala-5 itinerary"
            assert body["session_id"] == "trip-88"
            assert body["user_id"] == "tourist-88"
            assert captured[0]["user_id"] == "tourist-88"
            assert captured[0]["agent"].tools[0]._connection_params.headers == {
                "Authorization": f"Bearer {b2b_token}"
            }
    finally:
        b2b_app.dependency_overrides.clear()


async def test_immigration_agent_token_provider_caches_token() -> None:
    call_count = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json={"access_token": "imm-agent-jwt", "expires_in": 300})

    provider = WSO2AgentTokenProvider(
        token_url="https://api.asgardeo.io/t/demo/oauth2/token",
        client_id="imm-id",
        client_secret="imm-secret",
        scope="mcp:check_eta",
        resource="gov-mcp-internal",
        transport=httpx.MockTransport(handler),
    )

    first = await provider()
    second = await provider()
    assert first == {"Authorization": "Bearer imm-agent-jwt"}
    assert second == {"Authorization": "Bearer imm-agent-jwt"}
    assert call_count == 1

    settings = Settings(
        wso2_base_url="https://api.asgardeo.io/t/demo",
        wso2_gov_immigration_agent_id="imm-id",
        wso2_gov_immigration_agent_secret="imm-secret",
    )
    immigration = build_immigration_agent(settings=settings)
    assert isinstance(immigration.tools[0], McpToolset)
    assert isinstance(immigration.tools[0]._header_provider, WSO2AgentTokenProvider)


async def test_agent_endpoints_preserve_cors_on_errors() -> None:
    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    officer_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="mcp:update_park_status",
        aud="gov-mcp-internal",
    )
    b2b_token = _mint_token(
        private_key,
        sub="tourist-88",
        scope="mcp:read_wildlife",
        aud="gov-mcp-public",
    )

    async def failing_concierge_runner(agent: Any, **_kwargs: Any) -> str:
        try:
            raise ExceptionGroup("mcp failed", [RuntimeError("401 from gateway")])
        finally:
            for sub_agent in agent.sub_agents:
                client = getattr(sub_agent, "_httpx_client", None)
                if client is not None and not client.is_closed:
                    await client.aclose()

    async def failing_officer_runner(_agent: Any, **_kwargs: Any) -> str:
        raise RuntimeError("model unavailable")

    b2b_app.dependency_overrides[get_b2b_verifier] = lambda: verifier
    b2b_app.dependency_overrides[get_concierge_runner] = lambda: failing_concierge_runner
    agents_app.dependency_overrides[get_agents_verifier] = lambda: verifier
    agents_app.dependency_overrides[get_agent_runner] = lambda: failing_officer_runner

    try:
        with TestClient(b2b_app) as b2b_client:
            unauth_resp = b2b_client.post(
                "/api/concierge/chat",
                headers={"Origin": "http://localhost:3001"},
                json={"message": "Plan my trip"},
            )
            assert unauth_resp.status_code == 401
            assert unauth_resp.headers.get("access-control-allow-origin") == "http://localhost:3001"

            err_resp = b2b_client.post(
                "/api/concierge/chat",
                headers={
                    "Origin": "http://localhost:3001",
                    "Authorization": f"Bearer {b2b_token}",
                },
                json={"message": "Plan my trip"},
            )
            assert err_resp.status_code == 502
            assert err_resp.headers.get("access-control-allow-origin") == "http://localhost:3001"
            assert "RuntimeError: 401 from gateway" in err_resp.json()["detail"]

        with TestClient(agents_app) as gov_client:
            off_err = gov_client.post(
                "/api/officer/publish",
                headers={
                    "Origin": "http://localhost:3000",
                    "Authorization": f"Bearer {officer_token}",
                },
                json={"message": "Close Yala-1"},
            )
            assert off_err.status_code == 502
            assert off_err.headers.get("access-control-allow-origin") == "http://localhost:3000"
            assert "model unavailable" in off_err.json()["detail"]
    finally:
        b2b_app.dependency_overrides.clear()
        agents_app.dependency_overrides.clear()


async def test_gov_agents_swap_to_openai_compatible_gemma() -> None:
    settings = Settings(
        gov_llm_provider="openai_compatible",
        gov_llm_model="openai/gemma-4-12b-it",
        gov_llm_api_base="https://api.roar-ai.example/v1",
        gov_llm_api_key="roar-test-key",
        b2b_llm_provider="gemini",
        b2b_llm_model="gemini-2.5-flash",
        google_api_key="gemini-test-key",
    )

    officer = build_officer_agent(bearer_token="off-tok", settings=settings)
    citizen = build_citizen_agent(bearer_token="cit-tok", settings=settings)
    immigration = build_immigration_agent(bearer_token="imm-tok", settings=settings)
    concierge = build_concierge_agent(bearer_token="b2b-tok", settings=settings)

    try:
        for gov_agent in (officer, citizen, immigration):
            assert isinstance(gov_agent.model, LiteLlm)
            assert gov_agent.model.model == "openai/gemma-4-12b-it"

        assert isinstance(concierge.model, Gemini)
        assert concierge.model.model == "gemini-2.5-flash"
    finally:
        for sub_agent in concierge.sub_agents:
            client = getattr(sub_agent, "_httpx_client", None)
            if client is not None and not client.is_closed:
                await client.aclose()


async def test_protocol_trace_and_health_telemetry() -> None:
    fake_event = SimpleNamespace(
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_call=SimpleNamespace(
                        name="transfer_to_agent",
                        args={"agent_name": "gov_immigration_agent"},
                    )
                ),
                SimpleNamespace(
                    function_call=SimpleNamespace(
                        name="load_mcp_resource",
                        args={"resource_names": ["gov://wildlife/yala/status"]},
                    )
                ),
                SimpleNamespace(
                    function_call=SimpleNamespace(
                        name="book_train_seat",
                        args={
                            "train_code": "SLR-1005",
                            "passenger_id": "GB9948210",
                            "seat_count": 1,
                        },
                    )
                ),
            ]
        )
    )
    steps = extract_trace_steps_from_event(fake_event)
    assert [(step.kind, step.name, step.status) for step in steps] == [
        ("a2a", "gov_immigration_agent", "ok"),
        ("mcp_resource", "gov://wildlife/yala/status", "ok"),
        ("mcp_tool", "book_train_seat", "ok"),
    ]
    assert "GB9948210" not in steps[2].detail
    assert "passenger_id=***8210" in steps[2].detail

    error_response_event = SimpleNamespace(
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    function_response=SimpleNamespace(
                        name="book_train_seat",
                        response={
                            "result": "isError: True Missing required scopes: mcp:book_train"
                        },
                    )
                )
            ]
        )
    )
    apply_trace_responses_from_event(error_response_event, steps)
    assert steps[2].status == "error"
    assert steps[0].status == "ok"

    private_key, jwk = _generate_rsa_pair()
    verifier = _make_verifier({"keys": [jwk]})
    officer_token = _mint_token(
        private_key,
        sub="warden@yala.gov.lk",
        scope="mcp:update_park_status",
        aud="gov-mcp-internal",
    )
    b2b_token = _mint_token(
        private_key,
        sub="tourist-88",
        scope="mcp:read_wildlife mcp:book_train",
        aud="gov-mcp-public",
    )

    async def traced_concierge_runner(agent: Any, **_kwargs: Any) -> AgentTurnResult:
        try:
            return AgentTurnResult(
                reply="Booked train and safari permit.",
                tool_trace=[
                    ProtocolTraceStep(name="gov_immigration_agent", kind="a2a"),
                    ProtocolTraceStep(name="book_train_seat", kind="mcp_tool"),
                ],
            )
        finally:
            for sub_agent in agent.sub_agents:
                client = getattr(sub_agent, "_httpx_client", None)
                if client is not None and not client.is_closed:
                    await client.aclose()

    async def traced_officer_runner(_agent: Any, **_kwargs: Any) -> AgentTurnResult:
        return AgentTurnResult(
            reply="Updated Yala-1.",
            tool_trace=[ProtocolTraceStep(name="update_park_block_status", kind="mcp_tool")],
        )

    b2b_app.dependency_overrides[get_b2b_verifier] = lambda: verifier
    b2b_app.dependency_overrides[get_concierge_runner] = lambda: traced_concierge_runner
    agents_app.dependency_overrides[get_agents_verifier] = lambda: verifier
    agents_app.dependency_overrides[get_agent_runner] = lambda: traced_officer_runner

    try:
        with TestClient(b2b_app) as b2b_client, TestClient(agents_app) as gov_client:
            b2b_health = b2b_client.get("/health").json()
            gov_health = gov_client.get("/health").json()
            assert "llm_provider" in b2b_health and "llm_model" in b2b_health
            assert "llm_provider" in gov_health and "llm_model" in gov_health

            chat_resp = b2b_client.post(
                "/api/concierge/chat",
                headers={"Authorization": f"Bearer {b2b_token}"},
                json={"message": "Plan my trip"},
            )
            assert chat_resp.status_code == 200
            assert [item["name"] for item in chat_resp.json()["tool_trace"]] == [
                "gov_immigration_agent",
                "book_train_seat",
            ]

            off_resp = gov_client.post(
                "/api/officer/publish",
                headers={"Authorization": f"Bearer {officer_token}"},
                json={"message": "Close Yala-1"},
            )
            assert off_resp.status_code == 200
            assert off_resp.json()["tool_trace"][0]["name"] == "update_park_block_status"
    finally:
        b2b_app.dependency_overrides.clear()
        agents_app.dependency_overrides.clear()
