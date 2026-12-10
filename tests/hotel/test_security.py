import httpx
import pytest
from cg_hotel.config import HotelSettings
from cg_hotel.security import RateLimiter, limiter


@pytest.fixture
async def hotel():
    from cg_hotel.main import app

    limiter.reset()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://hotel"
    ) as client:
        yield client
    limiter.reset()


async def test_responses_carry_security_headers(hotel) -> None:
    response = await hotel.get("/healthz")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


async def test_demo_login_is_limited_per_address(hotel) -> None:
    codes = [
        (await hotel.post("/api/concierge/demo-login", json={})).status_code for _ in range(11)
    ]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


async def test_signed_in_chat_is_limited_per_guest(hotel, monkeypatch) -> None:
    from cg_hotel import security

    monkeypatch.setitem(security.GUEST_RULES, "chat", security.Rule("chat", 1, 60))
    login = (await hotel.post("/api/concierge/demo-login", json={})).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    security.enforce_guest("chat", login["subject"])
    limited = await hotel.post("/api/concierge/chat", headers=headers, json={"message": "hi"})
    assert limited.status_code == 429
    assert limited.headers["retry-after"]


async def test_oversized_bodies_and_bad_ids_are_refused(hotel) -> None:
    big = await hotel.post(
        "/api/concierge/demo-login",
        content=b"{" + b" " * 70_000 + b"}",
        headers={"Content-Type": "application/json"},
    )
    assert big.status_code == 413
    login = (await hotel.post("/api/concierge/demo-login", json={})).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    probe = await hotel.get("/api/concierge/sessions/../../etc", headers=headers)
    assert probe.status_code in (404, 422)
    odd = await hotel.get("/api/concierge/sessions/not-a-session", headers=headers)
    assert odd.status_code == 422


async def test_another_guests_trip_looks_missing(hotel) -> None:
    from cg_hotel import planner

    planner.reset_sessions()
    theirs = planner.get_or_create_session(None, "someone-else")
    login = (await hotel.post("/api/concierge/demo-login", json={})).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    response = await hotel.get(f"/api/concierge/sessions/{theirs.session_id}", headers=headers)
    assert response.status_code == 404


def test_limiter_forgets_the_oldest_callers_when_full() -> None:
    small = RateLimiter(max_keys=3)
    for caller in "abcd":
        assert small.take(caller, 1, 60) == 0
    assert small.take("a", 1, 60) == 0  # "a" was evicted, so it starts afresh
    assert small.take("d", 1, 60) > 0


def test_production_refuses_development_settings() -> None:
    with pytest.raises(ValueError, match="HOTEL_AUTH_PROVIDER must be wso2"):
        HotelSettings(app_env="production", _env_file=None)
    HotelSettings(
        app_env="production",
        auth_provider="wso2",
        wso2_base_url="https://api.asgardeo.io/t/example",
        client_secret="issued-secret",
        cors_origins="https://concierge.example.com",
        _env_file=None,
    )
