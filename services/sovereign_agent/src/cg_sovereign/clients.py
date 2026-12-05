from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import internal_call

_transports: dict[str, httpx.AsyncBaseTransport | None] = {"sandboxes": None, "gateway": None}


def use_transport(target: str, transport: httpx.AsyncBaseTransport | None) -> None:
    _transports[target] = transport


async def sandbox(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "sovereign",
        "ministry system",
        get_settings().sandboxes_url,
        method,
        path,
        transport=_transports["sandboxes"],
        **kwargs,
    )


async def gateway(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "sovereign",
        "gateway",
        get_settings().gateway_url,
        method,
        path,
        transport=_transports["gateway"],
        **kwargs,
    )
