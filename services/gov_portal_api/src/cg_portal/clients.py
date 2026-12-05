from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import Actor, internal_call

_transports: dict[str, httpx.AsyncBaseTransport | None] = {"gateway": None, "sovereign": None}


def use_transport(target: str, transport: httpx.AsyncBaseTransport | None) -> None:
    _transports[target] = transport


async def gateway(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "portal",
        "gateway",
        get_settings().gateway_url,
        method,
        path,
        transport=_transports["gateway"],
        timeout=60.0,
        **kwargs,
    )


async def sovereign(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
        "portal",
        "sovereign agent",
        get_settings().sovereign_agent_url,
        method,
        path,
        transport=_transports["sovereign"],
        timeout=60.0,
        **kwargs,
    )


async def audit(
    actor: Actor, action: str, resource: str, details: dict[str, Any] | None = None
) -> None:
    """Record an officer's portal-only action in the gateway's audit chain."""
    await gateway(
        "POST",
        "/internal/audit",
        actor=actor,
        json={"action": action, "resource": resource, "details": details or {}},
    )
