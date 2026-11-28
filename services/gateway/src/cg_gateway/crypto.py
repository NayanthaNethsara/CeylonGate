import base64
import hashlib
import json
import secrets
from typing import Any

from cg_common.config import get_settings
from cryptography.fernet import Fernet


def _fernet() -> Fernet:
    digest = hashlib.sha256(f"travellers:{get_settings().pii_hash_key}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(payload: Any) -> str:
    return _fernet().encrypt(json.dumps(payload).encode()).decode()


def unseal(token: str) -> Any:
    return json.loads(_fernet().decrypt(token.encode()))


def new_secret() -> str:
    return f"cg_{secrets.token_urlsafe(30)}"


def secret_hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def traveller_token() -> str:
    return f"trv_{secrets.token_hex(8)}"
