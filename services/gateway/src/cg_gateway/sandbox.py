from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.errors import STATUS_BY_CODE, CGError

_transport: httpx.AsyncBaseTransport | None = None


def use_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


async def sandbox_call(method: str, path: str, **kwargs: Any) -> Any:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(
            base_url=settings.sandboxes_url, timeout=15.0, transport=_transport
        ) as client:
            response = await client.request(
                method,
                path,
                headers={"X-Internal-Token": settings.internal_service_token},
                **kwargs,
            )
    except httpx.HTTPError as exc:
        raise CGError("UPSTREAM_ERROR", "The ministry system did not respond") from exc
    if response.is_success:
        return response.json()
    try:
        error = response.json()["error"]
    except (ValueError, KeyError) as exc:
        raise CGError("UPSTREAM_ERROR", f"Ministry system error {response.status_code}") from exc
    code = error.get("code", "UPSTREAM_ERROR")
    raise CGError(code if code in STATUS_BY_CODE else "UPSTREAM_ERROR", error.get("message", ""))
