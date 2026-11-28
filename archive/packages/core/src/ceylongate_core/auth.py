import asyncio
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, Literal

import httpx
import jwt
from pydantic import BaseModel

from ceylongate_core.config import Settings


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ActorContext(BaseModel):
    subject: str
    actor_agent_id: str | None = None
    actor_type: Literal["user", "delegated_agent", "autonomous_agent"]
    client_id: str | None = None
    scopes: list[str]
    audiences: list[str]
    issuer: str
    expires_at: int

    @property
    def is_delegated(self) -> bool:
        return self.actor_type == "delegated_agent" and self.actor_agent_id is not None

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes

    def has_all_scopes(self, required_scopes: Iterable[str]) -> bool:
        return all(scope in self.scopes for scope in required_scopes)


class JWKSKeyProvider:
    def __init__(
        self,
        jwks_url: str,
        cache_ttl_seconds: int = 300,
        keys_loader: Callable[[], Awaitable[dict[str, Any]]] | None = None,
    ) -> None:
        self._jwks_url = jwks_url
        self._cache_ttl_seconds = cache_ttl_seconds
        self._keys_loader = keys_loader
        self._cached_key_set: jwt.PyJWKSet | None = None
        self._cached_at: float = 0.0
        self._lock = asyncio.Lock()

    async def get_signing_key(self, kid: str | None) -> jwt.PyJWK:
        if self._is_cache_valid():
            resolved = self._resolve_key(self._cached_key_set, kid)
            if resolved is not None:
                return resolved

        async with self._lock:
            if self._is_cache_valid():
                resolved = self._resolve_key(self._cached_key_set, kid)
                if resolved is not None:
                    return resolved

            jwks_data = await self._load_jwks()
            try:
                key_set = jwt.PyJWKSet.from_dict(jwks_data)
            except Exception as exc:
                raise AuthError(503, "Invalid JWKS payload") from exc

            self._cached_key_set = key_set
            self._cached_at = time.monotonic()

            resolved = self._resolve_key(key_set, kid)
            if resolved is not None:
                return resolved

            if kid is None:
                raise AuthError(401, "Token header missing key ID")
            raise AuthError(401, "Unknown signing key ID")

    def _is_cache_valid(self) -> bool:
        if self._cached_key_set is None:
            return False
        return (time.monotonic() - self._cached_at) < self._cache_ttl_seconds

    @staticmethod
    def _resolve_key(key_set: jwt.PyJWKSet | None, kid: str | None) -> jwt.PyJWK | None:
        if key_set is None:
            return None
        if kid is not None:
            for key in key_set.keys:
                if key.key_id == kid:
                    return key
            return None
        if len(key_set.keys) == 1:
            return key_set.keys[0]
        return None

    async def _load_jwks(self) -> dict[str, Any]:
        if self._keys_loader is not None:
            return await self._keys_loader()
        if not self._jwks_url:
            raise AuthError(503, "JWKS URL is not configured")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(self._jwks_url)
                response.raise_for_status()
                return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AuthError(503, "Failed to fetch JWKS") from exc


class TokenVerifier:
    def __init__(
        self,
        key_provider: JWKSKeyProvider,
        issuer: str = "",
        allowed_algorithms: tuple[str, ...] = ("RS256",),
        b2b_client_ids: Iterable[str] = (),
    ) -> None:
        self._key_provider = key_provider
        self._issuer = issuer
        self._allowed_algorithms = allowed_algorithms
        self._b2b_client_ids = frozenset(item.strip() for item in b2b_client_ids if item.strip())

    @classmethod
    def from_settings(cls, settings: Settings) -> "TokenVerifier":
        key_provider = JWKSKeyProvider(
            jwks_url=settings.resolved_wso2_jwks_url,
            cache_ttl_seconds=settings.wso2_jwks_cache_ttl_seconds,
        )
        return cls(
            key_provider=key_provider,
            issuer=settings.resolved_wso2_issuer,
            allowed_algorithms=settings.wso2_allowed_algorithms,
            b2b_client_ids=settings.resolved_b2b_client_ids,
        )

    async def verify(self, token: str, expected_audience: str | None = None) -> ActorContext:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError as exc:
            raise AuthError(401, "Invalid token header") from exc

        signing_key = await self._key_provider.get_signing_key(header.get("kid"))

        decode_kwargs: dict[str, Any] = {
            "jwt": token,
            "key": signing_key.key,
            "algorithms": list(self._allowed_algorithms),
            "options": {
                "require": ["sub", "exp"],
                "verify_aud": bool(expected_audience),
            },
        }
        if self._issuer:
            decode_kwargs["issuer"] = self._issuer
        if expected_audience:
            decode_kwargs["audience"] = expected_audience

        try:
            payload = jwt.decode(**decode_kwargs)
        except jwt.ExpiredSignatureError as exc:
            raise AuthError(401, "Token has expired") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthError(401, "Invalid authentication token") from exc

        return _parse_actor_context(payload, b2b_client_ids=self._b2b_client_ids)


def authorize_actor(
    actor: ActorContext,
    required_scopes: Iterable[str] = (),
    require_delegated_agent: bool = False,
) -> ActorContext:
    missing_scopes = [scope for scope in required_scopes if not actor.has_scope(scope)]
    if missing_scopes:
        raise AuthError(403, f"Missing required scopes: {', '.join(missing_scopes)}")
    if require_delegated_agent and not actor.is_delegated:
        raise AuthError(403, "Delegated agent token is required")
    return actor


def _parse_actor_context(
    payload: dict[str, Any],
    *,
    b2b_client_ids: frozenset[str] = frozenset(),
) -> ActorContext:
    subject = str(payload["sub"])
    act_claim = payload.get("act")
    actor_agent_id = (
        str(act_claim["sub"]) if isinstance(act_claim, dict) and act_claim.get("sub") else None
    )
    aut_claim = payload.get("aut")
    raw_client_id = payload.get("client_id") or payload.get("azp")
    client_id = str(raw_client_id) if raw_client_id is not None else None

    if aut_claim == "AGENT":
        actor_type: Literal["user", "delegated_agent", "autonomous_agent"] = "autonomous_agent"
        actor_agent_id = actor_agent_id or subject
    elif actor_agent_id is not None:
        actor_type = "delegated_agent"
    elif client_id is not None and client_id in b2b_client_ids:
        actor_type = "delegated_agent"
        actor_agent_id = f"b2b-client:{client_id}"
    else:
        actor_type = "user"

    return ActorContext(
        subject=subject,
        actor_agent_id=actor_agent_id,
        actor_type=actor_type,
        client_id=client_id,
        scopes=_parse_scopes(payload),
        audiences=_parse_audiences(payload.get("aud")),
        issuer=str(payload.get("iss") or ""),
        expires_at=int(payload["exp"]),
    )


def _parse_scopes(payload: dict[str, Any]) -> list[str]:
    raw_scope = payload.get("scope")
    if isinstance(raw_scope, str):
        return sorted({item for item in raw_scope.split() if item})
    if isinstance(raw_scope, list):
        return sorted({str(item) for item in raw_scope if item})

    raw_scp = payload.get("scp")
    if isinstance(raw_scp, list):
        return sorted({str(item) for item in raw_scp if item})
    if isinstance(raw_scp, str):
        return sorted({item for item in raw_scp.split() if item})
    return []


def _parse_audiences(raw_aud: Any) -> list[str]:
    if isinstance(raw_aud, str):
        return [raw_aud]
    if isinstance(raw_aud, list):
        return [str(item) for item in raw_aud]
    return []
