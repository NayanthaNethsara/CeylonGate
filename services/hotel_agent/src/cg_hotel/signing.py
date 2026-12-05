import asyncio
import base64
import time
from typing import Any

import httpx
import jwt

from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError

_jwks_transport: httpx.AsyncBaseTransport | None = None
_jwks_lock = asyncio.Lock()
_jwks_keys: list[dict[str, Any]] = []
_jwks_loaded_at = 0.0
JWKS_TTL_SECONDS = 300


def use_jwks_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _jwks_transport
    _jwks_transport = transport
    clear_jwks_cache()


def clear_jwks_cache() -> None:
    global _jwks_keys, _jwks_loaded_at
    _jwks_keys = []
    _jwks_loaded_at = 0.0


async def _find_key(kid: str | None) -> Any:
    global _jwks_keys, _jwks_loaded_at
    fresh = _jwks_keys and (time.monotonic() - _jwks_loaded_at < JWKS_TTL_SECONDS)
    if not fresh:
        async with _jwks_lock:
            settings = get_settings()
            try:
                async with httpx.AsyncClient(
                    base_url=settings.gateway_url, timeout=5.0, transport=_jwks_transport
                ) as client:
                    response = await client.get("/.well-known/jwks.json")
                    response.raise_for_status()
                    _jwks_keys = list(response.json().get("keys", []))
                    _jwks_loaded_at = time.monotonic()
            except (httpx.HTTPError, ValueError) as exc:
                raise HotelError(
                    "UPSTREAM_ERROR", "Could not load government signing keys"
                ) from exc
    for item in _jwks_keys:
        if kid is None or item.get("kid") == kid:
            return jwt.PyJWK.from_dict(item).key
    raise HotelError("UNAUTHENTICATED", "Unknown government signing key")


async def verify_detached_signature(body: bytes, signature_header: str | None) -> None:
    if not signature_header:
        raise HotelError("UNAUTHENTICATED", "Missing X-CG-Signature header")
    parts = signature_header.split(".")
    if len(parts) != 3 or parts[1] != "":
        raise HotelError("UNAUTHENTICATED", "Malformed detached signature")
    payload_b64 = base64.urlsafe_b64encode(body).rstrip(b"=").decode()
    full_jws = f"{parts[0]}.{payload_b64}.{parts[2]}"
    try:
        header = jwt.api_jws.get_unverified_header(full_jws)
        key = await _find_key(header.get("kid"))
        decoded = jwt.api_jws.decode(full_jws, key, algorithms=["ES256"])
    except jwt.PyJWTError as exc:
        raise HotelError("UNAUTHENTICATED", "Invalid government signature") from exc
    if decoded != body:
        raise HotelError("UNAUTHENTICATED", "Signature payload mismatch")


async def verify_outcome_jws(token: str) -> dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
        key = await _find_key(header.get("kid"))
        return jwt.decode(token, key, algorithms=["ES256"])
    except jwt.PyJWTError as exc:
        raise HotelError("UNAUTHENTICATED", "Invalid outcome signature") from exc
