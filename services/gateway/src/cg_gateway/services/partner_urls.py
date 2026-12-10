"""Partner-supplied URLs the gateway will call.

In production a partner URL must be https and resolve only to public addresses, so a webhook
can never be aimed at a government service, the cloud metadata endpoint or the host itself.
Development allows local URLs such as http://localhost:8100.
"""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from cg_common.config import get_settings
from cg_common.errors import CGError


def check_partner_url_shape(url: str) -> None:
    """Refuse a URL that can never be valid, before any address lookup."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise CGError("VALIDATION_ERROR", "Give a full http or https URL")
    if get_settings().app_env == "production" and parts.scheme != "https":
        raise CGError("VALIDATION_ERROR", "Partner URLs must use https")


async def check_partner_url(url: str) -> None:
    """Refuse a URL that is malformed or, in production, reaches a non-public address."""
    check_partner_url_shape(url)
    if get_settings().app_env != "production":
        return
    parts = urlsplit(url)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(
            parts.hostname, parts.port or 443, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise CGError("VALIDATION_ERROR", "The partner URL's host does not resolve") from exc
    addresses = {ipaddress.ip_address(info[4][0]) for info in infos}
    if not addresses or any(not address.is_global for address in addresses):
        raise CGError("VALIDATION_ERROR", "Partner URLs must reach a public address")
