from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import internal_call

_transport: httpx.AsyncBaseTransport | None = None


def use_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


async def sandbox_call(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "ministry system",
        get_settings().sandboxes_url,
        method,
        path,
        transport=_transport,
        **kwargs,
    )
