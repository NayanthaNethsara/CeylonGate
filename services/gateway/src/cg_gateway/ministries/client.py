from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import internal_call

_transport: httpx.AsyncBaseTransport | None = None


def use_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Send ministry calls through this transport (in-process tests)."""
    global _transport
    _transport = transport


def query(**params: Any) -> dict[str, str]:
    """Query parameters without the empty ones; dates become ISO strings."""
    return {
        key: value.isoformat() if hasattr(value, "isoformat") else str(value)
        for key, value in params.items()
        if value is not None and value != ""
    }


async def call(ministry: str, method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "gateway",
        f"{ministry} system",
        get_settings().sandboxes_url,
        method,
        path,
        transport=_transport,
        **kwargs,
    )
