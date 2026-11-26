import hashlib
import hmac
import secrets
import unicodedata

from cg_common.config import get_settings


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def normalise_identifier(raw: str) -> str:
    folded = unicodedata.normalize("NFKC", raw).strip().upper()
    return "".join(folded.split())


def user_ref(identifier: str) -> str:
    key = get_settings().pii_hash_key.encode()
    digest = hmac.new(key, normalise_identifier(identifier).encode(), hashlib.sha256)
    return f"usr_{digest.hexdigest()[:32]}"
