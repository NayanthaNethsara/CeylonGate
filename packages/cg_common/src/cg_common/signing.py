import base64
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from cg_common.config import get_settings

_LOCAL_KEY_PATH = Path(".keys/gov-signing-key.pem")


def _load_or_create_local_key() -> ec.EllipticCurvePrivateKey:
    if _LOCAL_KEY_PATH.exists():
        key = serialization.load_pem_private_key(_LOCAL_KEY_PATH.read_bytes(), password=None)
    else:
        key = ec.generate_private_key(ec.SECP256R1())
        _LOCAL_KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        _LOCAL_KEY_PATH.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    if not isinstance(key, ec.EllipticCurvePrivateKey):
        raise ValueError("The government signing key must be an EC P-256 key")
    return key


@lru_cache
def signing_key() -> ec.EllipticCurvePrivateKey:
    configured = get_settings().gov_signing_key
    if not configured:
        return _load_or_create_local_key()
    path = Path(configured)
    pem = (
        path.read_bytes()
        if len(configured) < 1024 and path.exists()
        else configured.replace("\\n", "\n").encode()
    )
    key = serialization.load_pem_private_key(pem, password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey):
        raise ValueError("GOV_SIGNING_KEY must be an EC P-256 private key")
    return key


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def public_jwks() -> dict[str, list[dict[str, str]]]:
    numbers = signing_key().public_key().public_numbers()
    return {
        "keys": [
            {
                "kty": "EC",
                "crv": "P-256",
                "alg": "ES256",
                "use": "sig",
                "kid": get_settings().gov_signing_key_id,
                "x": _b64url(numbers.x.to_bytes(32, "big")),
                "y": _b64url(numbers.y.to_bytes(32, "big")),
            }
        ]
    }


def sign_claims(claims: dict[str, Any]) -> str:
    return jwt.encode(
        claims,
        signing_key(),
        algorithm="ES256",
        headers={"kid": get_settings().gov_signing_key_id},
    )


def verify_claims(token: str) -> dict[str, Any]:
    return jwt.decode(token, signing_key().public_key(), algorithms=["ES256"])


def detached_signature(body: bytes) -> str:
    token = jwt.api_jws.encode(
        body,
        signing_key(),
        algorithm="ES256",
        headers={"kid": get_settings().gov_signing_key_id},
    )
    header, _, signature = token.split(".")
    return f"{header}..{signature}"


def canonical_body(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
