"""Calls between government services.

Every service sends its own token in ``X-Internal-Token``, so the receiver knows which service is
calling and each route names the services allowed to call it.

When the portal acts for a signed-in officer or citizen, it also sends ``X-Acting-Identity``: a
short-lived ES256 token, signed with the portal's private key, that says who is acting. Receivers
hold only the public key and take the actor from this token, never from the request body.
"""

import hashlib
import hmac
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import BaseModel, ValidationError

from cg_common.config import get_settings
from cg_common.errors import STATUS_BY_CODE, CGError
from cg_common.ids import user_ref

Caller = Literal["portal", "gateway", "sovereign"]
CALLERS: tuple[Caller, ...] = ("portal", "gateway", "sovereign")
TOKEN_HEADER = "X-Internal-Token"
IDENTITY_HEADER = "X-Acting-Identity"
IDENTITY_ISSUER = "ceylongate-portal"
IDENTITY_AUDIENCE = "ceylongate-internal"
IDENTITY_LIFETIME_SECONDS = 60


def token_for(caller: Caller) -> str:
    return str(getattr(get_settings(), f"internal_token_{caller}"))


def caller_for(token: str | None) -> Caller | None:
    """Which service a token belongs to, or None when it matches none."""
    if not token:
        return None
    for caller in CALLERS:
        expected = token_for(caller)
        if expected and hmac.compare_digest(token, expected):
            return caller
    return None


class Actor(BaseModel):
    """The officer or citizen a portal call is made for."""

    kind: Literal["officer", "citizen"]
    id: str
    """Staff ID for an officer; NIC for a citizen."""
    role: str | None = None
    department: str | None = None
    office: str | None = None
    assisted_by: str | None = None

    @property
    def user_ref(self) -> str:
        return user_ref(self.id)


def _pem(value: str) -> bytes:
    path = Path(value)
    if len(value) < 1024 and path.exists():
        return path.read_bytes()
    return value.replace("\\n", "\n").encode()


@lru_cache
def _development_key() -> ec.EllipticCurvePrivateKey:
    """A key every local service derives from LOCAL_JWT_SECRET, so development needs no setup."""
    secret = get_settings().local_jwt_secret.encode()
    seed = int.from_bytes(hashlib.sha256(b"portal-identity:" + secret).digest(), "big")
    return ec.derive_private_key(seed % (2**255) + 1, ec.SECP256R1())


@lru_cache
def identity_private_key() -> ec.EllipticCurvePrivateKey:
    settings = get_settings()
    if not settings.portal_identity_key:
        if settings.app_env == "production":
            raise RuntimeError("PORTAL_IDENTITY_KEY must be set")
        return _development_key()
    key = serialization.load_pem_private_key(_pem(settings.portal_identity_key), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey):
        raise ValueError("PORTAL_IDENTITY_KEY must be an EC P-256 private key")
    return key


@lru_cache
def identity_public_key() -> ec.EllipticCurvePublicKey:
    settings = get_settings()
    if settings.portal_identity_public_key:
        key = serialization.load_pem_public_key(_pem(settings.portal_identity_public_key))
        if not isinstance(key, ec.EllipticCurvePublicKey):
            raise ValueError("PORTAL_IDENTITY_PUBLIC_KEY must be an EC P-256 public key")
        return key
    if settings.portal_identity_key or settings.app_env != "production":
        return identity_private_key().public_key()
    raise RuntimeError("PORTAL_IDENTITY_PUBLIC_KEY must be set")


def sign_actor(actor: Actor) -> str:
    now = int(time.time())
    claims = {
        "iss": IDENTITY_ISSUER,
        "aud": IDENTITY_AUDIENCE,
        "sub": actor.id,
        "kind": actor.kind,
        "role": actor.role,
        "department": actor.department,
        "office": actor.office,
        "assisted_by": actor.assisted_by,
        "iat": now,
        "exp": now + IDENTITY_LIFETIME_SECONDS,
    }
    return jwt.encode(claims, identity_private_key(), algorithm="ES256")


def verify_actor(token: str) -> Actor:
    try:
        claims = jwt.decode(
            token,
            identity_public_key(),
            algorithms=["ES256"],
            issuer=IDENTITY_ISSUER,
            audience=IDENTITY_AUDIENCE,
            leeway=10,
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise CGError("UNAUTHENTICATED", "Acting identity has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise CGError("UNAUTHENTICATED", "Acting identity is not valid") from exc
    try:
        return Actor.model_validate({**claims, "id": claims["sub"]})
    except ValidationError as exc:
        raise CGError("UNAUTHENTICATED", "Acting identity is not valid") from exc


def internal_headers(caller: Caller, actor: Actor | None = None) -> dict[str, str]:
    headers = {TOKEN_HEADER: token_for(caller)}
    if actor is not None:
        headers[IDENTITY_HEADER] = sign_actor(actor)
    return headers


async def internal_call(
    caller: Caller,
    name: str,
    base_url: str,
    method: str,
    path: str,
    *,
    actor: Actor | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout: float = 15.0,
    **kwargs: Any,
) -> Any:
    try:
        async with httpx.AsyncClient(
            base_url=base_url, timeout=timeout, transport=transport
        ) as client:
            response = await client.request(
                method, path, headers=internal_headers(caller, actor), **kwargs
            )
    except httpx.HTTPError as exc:
        raise CGError("UPSTREAM_ERROR", f"The {name} did not respond") from exc
    if response.is_success:
        return response.json()
    try:
        error = response.json()["error"]
    except (ValueError, KeyError) as exc:
        raise CGError("UPSTREAM_ERROR", f"The {name} returned {response.status_code}") from exc
    code = error.get("code", "UPSTREAM_ERROR")
    raise CGError(code if code in STATUS_BY_CODE else "UPSTREAM_ERROR", error.get("message", ""))
