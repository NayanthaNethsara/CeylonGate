import asyncio
import time
from typing import Annotated, Any

import httpx
import jwt
from fastapi import Depends, Header
from pydantic import BaseModel

from cg_ride.config import RideSettings, get_settings
from cg_ride.errors import RideError

JWKS_TTL_SECONDS = 300


class Rider(BaseModel):
    subject: str
    token: str


class _JwksCache:
    def __init__(self) -> None:
        self._keys: jwt.PyJWKSet | None = None
        self._loaded_at = 0.0
        self._lock = asyncio.Lock()

    async def key_for(self, settings: RideSettings, kid: str | None) -> Any:
        if self._keys is None or time.monotonic() - self._loaded_at > JWKS_TTL_SECONDS:
            async with self._lock:
                try:
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        response = await client.get(settings.wso2_jwks_url)
                        response.raise_for_status()
                        self._keys = jwt.PyJWKSet.from_dict(response.json())
                        self._loaded_at = time.monotonic()
                except (httpx.HTTPError, ValueError, jwt.PyJWKSetError) as exc:
                    raise RideError("UNAUTHENTICATED", "Could not load sign-in keys") from exc
        for key in self._keys.keys:
            if kid is None or key.key_id == kid:
                return key.key
        raise RideError("UNAUTHENTICATED", "Unknown signing key")


_jwks = _JwksCache()


async def _claims(token: str, settings: RideSettings) -> dict[str, Any]:
    options = {"require": ["sub", "exp"], "verify_aud": False}
    if settings.auth_provider == "local":
        return jwt.decode(
            token,
            settings.local_jwt_secret,
            algorithms=["HS256"],
            issuer=settings.local_jwt_issuer,
            options=options,
        )
    key = await _jwks.key_for(settings, jwt.get_unverified_header(token).get("kid"))
    return jwt.decode(
        token,
        key,
        algorithms=["RS256", "ES256", "PS256"],
        issuer=settings.wso2_issuer,
        options=options,
    )


def _issued_for(claims: dict[str, Any]) -> set[str]:
    audience = claims.get("aud")
    apps = set(audience if isinstance(audience, list) else [audience] if audience else [])
    return apps | {str(value) for value in (claims.get("azp"), claims.get("client_id")) if value}


async def verify_rider(token: str) -> Rider:
    settings = get_settings()
    try:
        claims = await _claims(token, settings)
    except jwt.ExpiredSignatureError as exc:
        raise RideError("UNAUTHENTICATED", "Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise RideError("UNAUTHENTICATED", "Invalid token") from exc
    if settings.web_client_id not in _issued_for(claims):
        raise RideError("UNAUTHENTICATED", "This token was issued for another application")
    return Rider(subject=str(claims["sub"]), token=token)


def bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise RideError("UNAUTHENTICATED", "Bearer token required")
    return authorization.split(" ", 1)[1].strip()


async def current_rider(authorization: Annotated[str | None, Header()] = None) -> Rider:
    return await verify_rider(bearer_token(authorization))


def issue_demo_token(subject: str, lifetime_seconds: int, **claims: Any) -> str:
    """Local mode only: stands in for the identity provider's sign-in."""
    settings = get_settings()
    now = int(time.time())
    payload = {
        "sub": subject,
        "iss": settings.local_jwt_issuer,
        "iat": now,
        "exp": now + lifetime_seconds,
        **claims,
    }
    return jwt.encode(payload, settings.local_jwt_secret, algorithm="HS256")


async def current_partner(x_partner_key: Annotated[str | None, Header()] = None) -> str:
    """A business partner (such as a hotel) booking rides for its guests with Uber's API key."""
    partner = get_settings().partner_for_key(x_partner_key or "")
    if partner is None:
        raise RideError("UNAUTHENTICATED", "A valid X-Partner-Key is required")
    return partner


CurrentRider = Annotated[Rider, Depends(current_rider)]
CurrentPartner = Annotated[str, Depends(current_partner)]
