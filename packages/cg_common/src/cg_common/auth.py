import asyncio
import base64
import hashlib
import hmac
import time
from typing import Any, Literal

import httpx
import jwt
from pydantic import BaseModel

from cg_common.config import Settings, get_settings
from cg_common.errors import CGError
from cg_common.ids import user_ref

PrincipalKind = Literal["partner_agent", "obo", "user"]
Channel = Literal["partner", "citizen", "internal"]


class Principal(BaseModel):
    kind: PrincipalKind
    subject: str
    partner_id: str | None = None
    agent_client_id: str | None = None
    user_ref: str | None = None
    nic: str | None = None
    email: str | None = None
    display_name: str | None = None
    scopes: set[str]
    channel: Channel
    token_id: str
    issued_for: frozenset[str] = frozenset()
    auth_methods: frozenset[str] = frozenset()
    email_verified: bool = False

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes

    def issued_to(self, *apps: str) -> bool:
        return any(app and app in self.issued_for for app in apps)

    def require_app(self, *apps: str) -> None:
        if not self.issued_to(*apps):
            raise CGError("UNAUTHENTICATED", "This token was issued for another application")


class _JwksCache:
    def __init__(self) -> None:
        self._keys: jwt.PyJWKSet | None = None
        self._loaded_at = 0.0
        self._lock = asyncio.Lock()

    async def key_for(self, settings: Settings, kid: str | None) -> jwt.PyJWK:
        fresh = time.monotonic() - self._loaded_at < settings.wso2_jwks_cache_ttl_seconds
        if not (fresh and self._keys and self._find(kid)):
            async with self._lock:
                await self._load(settings)
        key = self._find(kid)
        if key is None:
            raise CGError("UNAUTHENTICATED", "Unknown signing key")
        return key

    def _find(self, kid: str | None) -> jwt.PyJWK | None:
        if self._keys is None:
            return None
        for key in self._keys.keys:
            if kid is None or key.key_id == kid:
                return key
        return None

    async def _load(self, settings: Settings) -> None:
        url = settings.resolved_wso2_jwks_url
        if not url:
            raise CGError("UNAUTHENTICATED", "Identity server JWKS URL is not configured")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(url)
                response.raise_for_status()
                self._keys = jwt.PyJWKSet.from_dict(response.json())
                self._loaded_at = time.monotonic()
        except (httpx.HTTPError, ValueError, jwt.PyJWKSetError) as exc:
            raise CGError("UNAUTHENTICATED", "Could not load identity server keys") from exc


_jwks_cache = _JwksCache()


def _scopes(payload: dict[str, Any]) -> set[str]:
    raw = payload.get("scope", payload.get("scp", ""))
    if isinstance(raw, str):
        return {item for item in raw.split() if item}
    if isinstance(raw, list):
        return {str(item) for item in raw if item}
    return set()


def _as_set(raw: Any) -> frozenset[str]:
    if isinstance(raw, str):
        return frozenset(item for item in raw.split() if item)
    if isinstance(raw, list):
        return frozenset(str(item) for item in raw if item)
    return frozenset()


def principal_from_claims(payload: dict[str, Any]) -> Principal:
    subject = str(payload["sub"])
    scopes = _scopes(payload)
    token_id = str(payload.get("jti") or f"{subject}:{payload.get('iat', '')}")
    act = payload.get("act")
    client_id = payload.get("client_id") or payload.get("azp")
    partner_id = payload.get("cg_partner_id")
    email = payload.get("email")
    given_name = str(payload.get("given_name") or "").strip()
    family_name = str(payload.get("family_name") or "").strip()
    full_name = f"{given_name} {family_name}".strip()
    name = payload.get("name") or full_name or payload.get("preferred_username")
    raw_nic = payload.get("nic")
    nic = str(raw_nic).strip().upper() if raw_nic else None
    aut = str(payload.get("aut") or "").upper()
    issued_for = _as_set(payload.get("aud")) | {
        str(value) for value in (payload.get("azp"), payload.get("client_id")) if value
    }
    methods = _as_set(payload.get("amr")) | _as_set(payload.get("acr"))
    common: dict[str, Any] = {
        "subject": subject,
        "scopes": scopes,
        "token_id": token_id,
        "email": str(email).lower() if email else None,
        "display_name": str(name) if name else None,
        "issued_for": issued_for,
        "auth_methods": frozenset(method.lower() for method in methods),
        "email_verified": payload.get("email_verified") in (True, "true"),
    }

    if isinstance(act, dict) and act.get("sub"):
        return Principal(
            kind="obo",
            channel="partner",
            partner_id=str(partner_id) if partner_id else None,
            agent_client_id=str(act["sub"]),
            user_ref=user_ref(subject),
            nic=nic,
            **common,
        )
    if partner_id or aut in ("AGENT", "APPLICATION"):
        resolved_agent_id = (
            subject if aut == "AGENT" else (str(client_id) if client_id else subject)
        )
        return Principal(
            kind="partner_agent",
            channel="partner",
            partner_id=str(partner_id) if partner_id else None,
            agent_client_id=resolved_agent_id,
            **common,
        )
    return Principal(kind="user", channel="citizen", user_ref=user_ref(subject), nic=nic, **common)


async def _decode_wso2(token: str, settings: Settings) -> dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise CGError("UNAUTHENTICATED", "Invalid token") from exc
    key = await _jwks_cache.key_for(settings, header.get("kid"))
    issuer = settings.resolved_wso2_issuer
    return jwt.decode(
        token,
        key.key,
        algorithms=["RS256", "ES256", "PS256"],
        issuer=issuer or None,
        options={"require": ["sub", "exp"], "verify_aud": False},
    )


def _decode_local(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.local_jwt_secret,
        algorithms=["HS256"],
        issuer=settings.local_jwt_issuer,
        options={"require": ["sub", "exp"], "verify_aud": False},
    )


_AT_HASH_ALGORITHMS = {
    "256": hashlib.sha256,
    "384": hashlib.sha384,
    "512": hashlib.sha512,
}


def _expected_at_hash(access_token: str, alg: str) -> str:
    digest_fn = next(
        (fn for suffix, fn in _AT_HASH_ALGORITHMS.items() if alg.endswith(suffix)),
        None,
    )
    if digest_fn is None:
        raise CGError("UNAUTHENTICATED", "Unsupported ID token signing algorithm")
    digest = digest_fn(access_token.encode("ascii")).digest()
    half = digest[: len(digest) // 2]
    return base64.urlsafe_b64encode(half).rstrip(b"=").decode("ascii")


async def _id_token_auth_methods(
    id_token: str,
    access_token: str,
    principal: Principal,
    settings: Settings,
) -> frozenset[str]:
    try:
        header = jwt.get_unverified_header(id_token)
        if settings.auth_provider == "wso2":
            id_payload = await _decode_wso2(id_token, settings)
        else:
            id_payload = _decode_local(id_token, settings)
    except jwt.ExpiredSignatureError as exc:
        raise CGError("UNAUTHENTICATED", "ID token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise CGError("UNAUTHENTICATED", "Invalid ID token") from exc

    if str(id_payload["sub"]) != principal.subject:
        raise CGError("UNAUTHENTICATED", "ID token subject does not match access token")
    id_apps = _as_set(id_payload.get("aud")) | {
        str(value) for value in (id_payload.get("azp"),) if value
    }
    if principal.issued_for and id_apps and not (principal.issued_for & id_apps):
        raise CGError("UNAUTHENTICATED", "ID token application does not match access token")

    alg = str(header.get("alg") or ("HS256" if settings.auth_provider == "local" else "RS256"))
    at_hash = id_payload.get("at_hash")
    if not isinstance(at_hash, str) or not hmac.compare_digest(
        at_hash, _expected_at_hash(access_token, alg)
    ):
        raise CGError("UNAUTHENTICATED", "ID token is not bound to this access token")

    methods = _as_set(id_payload.get("amr")) | _as_set(id_payload.get("acr"))
    return frozenset(method.lower() for method in methods)


async def verify_token(
    token: str,
    settings: Settings | None = None,
    *,
    id_token: str | None = None,
) -> Principal:
    active = settings or get_settings()
    try:
        if active.auth_provider == "wso2":
            payload = await _decode_wso2(token, active)
        else:
            payload = _decode_local(token, active)
    except jwt.ExpiredSignatureError as exc:
        raise CGError("UNAUTHENTICATED", "Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise CGError("UNAUTHENTICATED", "Invalid token") from exc
    principal = principal_from_claims(payload)
    if id_token:
        id_methods = await _id_token_auth_methods(id_token, token, principal, active)
        if id_methods:
            principal = principal.model_copy(
                update={"auth_methods": principal.auth_methods | id_methods}
            )
    return principal


def issue_local_token(
    subject: str,
    scopes: list[str] | None = None,
    lifetime_seconds: int = 600,
    settings: Settings | None = None,
    **claims: Any,
) -> str:
    active = settings or get_settings()
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": subject,
        "iss": active.local_jwt_issuer,
        "iat": now,
        "exp": now + lifetime_seconds,
        "jti": f"jti_{now}_{subject}",
        "scope": " ".join(scopes or []),
        **claims,
    }
    return jwt.encode(payload, active.local_jwt_secret, algorithm="HS256")
