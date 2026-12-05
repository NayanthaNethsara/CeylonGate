from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.internal import internal_call

from cg_sovereign.models import Case

_transport: httpx.AsyncBaseTransport | None = None


def use_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


async def gateway(method: str, path: str, **kwargs: Any) -> Any:
    """Call the gateway. Ministry systems are reached only through it."""
    return await internal_call(
        "sovereign",
        "gateway",
        get_settings().gateway_url,
        method,
        path,
        transport=_transport,
        **kwargs,
    )


async def traveller_records(passport_no: str) -> dict[str, Any]:
    """The immigration record, visit history and watchlist entry for a passport."""
    return await gateway("GET", f"/internal/immigration/travellers/{passport_no}")


async def wildlife_slots(on: str, block: str) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/wildlife/slots", params={"date": on, "block": block})


async def decide_group_request(
    case: Case, status: str, decided_by: str, start_time: str | None = None
) -> dict[str, Any]:
    body: dict[str, Any] = {"status": status, "case_id": case.id, "decided_by": decided_by}
    if start_time:
        body["decided_start_time"] = start_time
    request_id = case.request["sandbox_request_id"]
    return await gateway(
        "POST", f"/internal/wildlife/group-requests/{request_id}/decision", json=body
    )
