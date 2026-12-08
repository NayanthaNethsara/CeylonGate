import jwt
import pytest
from cg_common.cache import RedisCache
from cg_common.db import Database
from cg_common.signing import detached_signature, public_jwks, sign_claims, verify_claims

from tests.pg_test_db import flush_test_redis


async def test_rate_limit_allows_capacity_then_refuses() -> None:
    cache = await flush_test_redis()
    try:
        results = [
            await cache.rate_limit_take("ptr_x", capacity=3, refill_per_sec=0.0001)
            for _ in range(4)
        ]
        assert results == [True, True, True, False]
    finally:
        await cache.aclose()


async def test_revocation_flag_round_trip() -> None:
    cache = await flush_test_redis()
    try:
        assert await cache.revocation_get("ptr_x") is None
        await cache.revocation_set("ptr_x", True)
        assert await cache.revocation_get("ptr_x") is True
    finally:
        await cache.aclose()


def test_sqlite_and_non_redis_urls_are_rejected() -> None:
    with pytest.raises(ValueError, match="postgresql\\+asyncpg"):
        Database("sqlite+aiosqlite:///./forbidden.db", ["gw"])
    with pytest.raises(ValueError, match="redis://"):
        RedisCache("")


def test_signed_outcome_verifies_and_tampering_fails() -> None:
    token = sign_claims({"eta_no": "ETA-1", "status": "approved"})
    assert verify_claims(token)["eta_no"] == "ETA-1"
    header, payload, signature = token.split(".")
    with pytest.raises(jwt.InvalidTokenError):
        verify_claims(f"{header}.{payload[:-2]}AA.{signature}")


def test_jwks_and_detached_signature_shape() -> None:
    key = public_jwks()["keys"][0]
    assert key["kty"] == "EC" and key["alg"] == "ES256"
    assert ".." in detached_signature(b'{"a":1}')


def test_inline_gov_signing_key_with_escaped_newlines(monkeypatch) -> None:
    from cg_common import signing
    from cg_common.config import Settings
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    escaped = pem.strip().replace("\n", "\\n")
    signing.signing_key.cache_clear()
    monkeypatch.setattr(
        signing, "get_settings", lambda: Settings(_env_file=None, gov_signing_key=escaped)
    )
    try:
        loaded = signing.signing_key()
        assert loaded.private_numbers().private_value == key.private_numbers().private_value
    finally:
        signing.signing_key.cache_clear()
