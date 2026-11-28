import hashlib
import secrets


def new_secret() -> str:
    return f"cg_{secrets.token_urlsafe(30)}"


def secret_hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def traveller_token() -> str:
    return f"trv_{secrets.token_hex(8)}"
