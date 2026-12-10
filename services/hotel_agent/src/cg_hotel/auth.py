"""Guest sign-in for the Cinnamon concierge.

Cinnamon has no guest accounts: testers sign in with the one username and password set in
HOTEL_DEMO_USERNAME and HOTEL_DEMO_PASSWORD, as the demo guest, and get a short-lived session
token the hotel signs itself. Nothing is stored. The token never
leaves the hotel; the agent reaches CeylonGate with its own credentials, and the travellers
approve each government item on CeylonGate."""

import hmac
import secrets
import time
from typing import Annotated, Any

import jwt
from fastapi import Depends, Header
from pydantic import BaseModel

from cg_hotel.config import HotelSettings, get_settings
from cg_hotel.errors import HotelError

ALGORITHM = "HS256"
LEEWAY_SECONDS = 30


class Guest(BaseModel):
    subject: str
    name: str


def login_configured(settings: HotelSettings) -> bool:
    return bool(settings.demo_username.strip() and settings.demo_password.get_secret_value())


def _digest(value: str) -> bytes:
    return hmac.digest(b"cinnamon-demo-login", value.encode(), "sha256")


def credentials_match(settings: HotelSettings, username: str, password: str) -> bool:
    """Both parts are always compared, in constant time, so timing reveals neither."""
    if not login_configured(settings):
        return False
    expected_password = settings.demo_password.get_secret_value()
    name_ok = hmac.compare_digest(_digest(settings.demo_username.strip()), _digest(username))
    word_ok = hmac.compare_digest(_digest(expected_password), _digest(password))
    return name_ok and word_ok


def issue_session(settings: HotelSettings) -> tuple[str, int]:
    """A signed session for the demo guest. Returns the token and its lifetime in seconds."""
    now = int(time.time())
    lifetime = settings.session_minutes * 60
    payload = {
        "sub": settings.demo_guest_email.strip().lower(),
        "name": settings.demo_guest_name,
        "iss": settings.session_issuer,
        "aud": settings.web_client_id,
        "iat": now,
        "nbf": now,
        "exp": now + lifetime,
        "jti": secrets.token_urlsafe(12),
    }
    token = jwt.encode(payload, settings.session_secret.get_secret_value(), algorithm=ALGORITHM)
    return token, lifetime


def verify_guest(token: str) -> Guest:
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != ALGORITHM:
            raise HotelError("UNAUTHENTICATED", "Invalid token")
        claims: dict[str, Any] = jwt.decode(
            token,
            settings.session_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=settings.session_issuer,
            audience=settings.web_client_id,
            leeway=LEEWAY_SECONDS,
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HotelError("UNAUTHENTICATED", "Your session has expired. Sign in again.") from exc
    except jwt.InvalidAudienceError as exc:
        raise HotelError(
            "UNAUTHENTICATED", "This token was issued for another application"
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HotelError("UNAUTHENTICATED", "Invalid token") from exc
    return Guest(subject=str(claims["sub"]), name=str(claims.get("name") or "Guest"))


def bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HotelError("UNAUTHENTICATED", "Bearer token required")
    token = authorization.split(" ", 1)[1].strip()
    if not token or len(token) > 4096:
        raise HotelError("UNAUTHENTICATED", "Invalid token")
    return token


async def current_guest(authorization: Annotated[str | None, Header()] = None) -> Guest:
    return verify_guest(bearer_token(authorization))


CurrentGuest = Annotated[Guest, Depends(current_guest)]
