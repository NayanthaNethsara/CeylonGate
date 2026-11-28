import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet

from cg_common.config import get_settings


def _fernet() -> Fernet:
    digest = hashlib.sha256(f"travellers:{get_settings().pii_hash_key}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(payload: Any) -> str:
    return _fernet().encrypt(json.dumps(payload).encode()).decode()


def unseal(token: str) -> Any:
    return json.loads(_fernet().decrypt(token.encode()))
