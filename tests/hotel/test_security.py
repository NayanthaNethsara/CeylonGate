import httpx
import pytest
from cg_hotel.config import HotelSettings
from cg_hotel.security import RateLimiter, limiter

from tests.system import HOTEL_LOGIN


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
        (await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)).status_code
        for _ in range(11)
    ]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


async def test_signed_in_chat_is_limited_per_guest(hotel, monkeypatch) -> None:
    from cg_hotel import security

    monkeypatch.setitem(security.GUEST_RULES, "chat", security.Rule("chat", 1, 60))
    login = (await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)).json()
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
    login = (await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    probe = await hotel.get("/api/concierge/sessions/../../etc", headers=headers)
    assert probe.status_code in (404, 422)
    odd = await hotel.get("/api/concierge/sessions/not-a-session", headers=headers)
    assert odd.status_code == 422


async def test_another_guests_trip_looks_missing(hotel) -> None:
    from cg_hotel import planner

    planner.reset_sessions()
    theirs = planner.get_or_create_session(None, "someone-else")
    login = (await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)).json()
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
    ready = {
        "app_env": "production",
        "auth_provider": "wso2",
        "wso2_base_url": "https://api.asgardeo.io/t/example",
        "client_secret": "issued-secret",
        "cors_origins": "https://concierge.example.com",
        "session_secret": "s" * 40,
        "demo_username": "ceylongate-demo",
        "demo_password": "ceylongate-demo",
        "_env_file": None,
    }
    HotelSettings(**ready)
    with pytest.raises(ValueError, match="HOTEL_DEMO_PASSWORD"):
        HotelSettings(**{**ready, "demo_password": "short"})
    with pytest.raises(ValueError, match="HOTEL_DEMO_USERNAME"):
        HotelSettings(**{**ready, "demo_username": ""})
    with pytest.raises(ValueError, match="HOTEL_SESSION_SECRET"):
        HotelSettings(**{**ready, "session_secret": "short"})


async def test_only_the_configured_username_and_password_sign_in(hotel) -> None:
    wrong = [
        {"username": "ceylongate-demo", "password": "guess"},
        {"username": "someone", "password": "ceylongate-demo"},
        {"username": "", "password": ""},
    ]
    codes = [
        (await hotel.post("/api/concierge/demo-login", json=body)).status_code for body in wrong
    ]
    assert codes == [401, 401, 422]
    missing = await hotel.post("/api/concierge/demo-login", json={})
    assert missing.status_code == 422
    right = await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)
    assert right.status_code == 200
    assert right.json()["name"] == "Anna Müller" and right.json()["expires_in"] > 0


async def test_sign_in_is_closed_until_a_login_is_set(hotel, monkeypatch) -> None:
    from cg_hotel import config

    monkeypatch.setattr(config.get_settings(), "demo_username", "")
    response = await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)
    assert response.status_code == 503


async def test_wrong_passwords_lock_the_address_for_a_while(hotel) -> None:
    bad = {"username": "ceylongate-demo", "password": "nope"}
    codes = [
        (await hotel.post("/api/concierge/demo-login", json=bad)).status_code for _ in range(6)
    ]
    assert codes == [401] * 5 + [429]
    locked = await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)
    assert locked.status_code == 429


async def test_forged_and_foreign_tokens_are_refused(hotel) -> None:
    import time

    import jwt

    login = (await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)).json()
    header, body, _signature = login["access_token"].split(".")
    now = int(time.time())
    claims = {"sub": "anna@example.de", "iat": now, "exp": now + 60}
    forged = [
        f"{header}.{body}.AAAA",
        jwt.encode({**claims, "iss": "cinnamon-concierge", "aud": "cinnamon-web"}, "x" * 40),
        jwt.encode(
            {**claims, "iss": "cinnamon-concierge", "aud": "cinnamon-web"}, None, algorithm="none"
        ),
    ]
    for token in forged:
        response = await hotel.get(
            "/api/concierge/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401, token
