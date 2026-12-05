"""Print fresh internal secrets for a deployment: one token per service and the portal's key pair.

Development needs none of this: the defaults and a key derived from LOCAL_JWT_SECRET work as is.
Give each service only the lines it needs (see SERVICE_SECRETS in cg_common.config).
"""

import secrets

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def _one_line(pem: bytes) -> str:
    return '"' + pem.decode().strip().replace("\n", "\\n") + '"'


def main() -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    for service in ("portal", "gateway", "sovereign"):
        print(f"INTERNAL_TOKEN_{service.upper()}={secrets.token_urlsafe(32)}")
    print(f"PORTAL_IDENTITY_KEY={_one_line(private)}")
    print(f"PORTAL_IDENTITY_PUBLIC_KEY={_one_line(public)}")


if __name__ == "__main__":
    main()
