from typing import Any

import httpx

from cg_common.config import get_settings
from cg_common.errors import STATUS_BY_CODE, CGError


async def internal_call(
    name: str,
    base_url: str,
    method: str,
    path: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout: float = 15.0,
    **kwargs: Any,
) -> Any:
    try:
        async with httpx.AsyncClient(
            base_url=base_url, timeout=timeout, transport=transport
        ) as client:
            response = await client.request(
                method,
                path,
                headers={"X-Internal-Token": get_settings().internal_service_token},
                **kwargs,
            )
    except httpx.HTTPError as exc:
        raise CGError("UPSTREAM_ERROR", f"The {name} did not respond") from exc
    if response.is_success:
        return response.json()
    try:
        error = response.json()["error"]
    except (ValueError, KeyError) as exc:
        raise CGError("UPSTREAM_ERROR", f"The {name} returned {response.status_code}") from exc
    code = error.get("code", "UPSTREAM_ERROR")
    raise CGError(code if code in STATUS_BY_CODE else "UPSTREAM_ERROR", error.get("message", ""))
