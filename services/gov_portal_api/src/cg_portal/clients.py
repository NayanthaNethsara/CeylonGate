from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.errors import STATUS_BY_CODE, CGError

_transports: dict[str, httpx.AsyncBaseTransport | None] = {"gateway": None, "sovereign": None}


def use_transport(target: str, transport: httpx.AsyncBaseTransport | None) -> None:
    _transports[target] = transport


async def _call(target: str, base_url: str, method: str, path: str, **kwargs: Any) -> Any:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(
            base_url=base_url, timeout=60.0, transport=_transports[target]
        ) as client:
            response = await client.request(
                method,
                path,
                headers={"X-Internal-Token": settings.internal_service_token},
                **kwargs,
            )
    except httpx.HTTPError as exc:
        raise CGError("UPSTREAM_ERROR", f"The {target} service did not respond") from exc
    if response.is_success:
        return response.json()
    try:
        error = response.json()["error"]
    except (ValueError, KeyError) as exc:
        raise CGError("UPSTREAM_ERROR", f"{target} error {response.status_code}") from exc
    code = error.get("code", "UPSTREAM_ERROR")
    raise CGError(code if code in STATUS_BY_CODE else "UPSTREAM_ERROR", error.get("message", ""))


async def gateway(method: str, path: str, **kwargs: Any) -> Any:
    return await _call("gateway", get_settings().gateway_url, method, path, **kwargs)


async def sovereign(method: str, path: str, **kwargs: Any) -> Any:
    return await _call("sovereign", get_settings().sovereign_agent_url, method, path, **kwargs)
