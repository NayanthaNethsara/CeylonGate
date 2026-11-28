from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import internal_call

_transports: dict[str, httpx.AsyncBaseTransport | None] = {"gateway": None, "sovereign": None}


def use_transport(target: str, transport: httpx.AsyncBaseTransport | None) -> None:
    _transports[target] = transport


async def gateway(method: str, path: str, **kwargs: Any) -> Any:
    return await internal_call(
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
        "sovereign agent",
        get_settings().sovereign_agent_url,
        method,
        path,
        transport=_transports["sovereign"],
        timeout=60.0,
        **kwargs,
    )


async def audit(
    staff: Any, action: str, resource: str, details: dict[str, Any] | None = None
) -> None:
    await gateway(
        "POST",
        "/internal/audit",
        json={
            "actor_id": staff.id,
            "role": staff.role,
            "action": action,
            "resource": resource,
            "details": details or {},
        },
    )
