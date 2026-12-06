"""Department for Registration of Persons: citizen records, companions and alerts."""

from typing import Any

from cg_gateway.ministries.client import call


async def _call(nic: str, method: str, path: str = "", **kwargs: Any) -> Any:
    return await call(
        "citizen registry", method, f"/citizens/{nic.strip().upper()}{path}", **kwargs
    )


async def record(nic: str) -> dict[str, Any]:
    return await _call(nic, "GET")


async def alerts(nic: str, include_acknowledged: bool = False) -> list[dict[str, Any]]:
    params = {"include_acknowledged": str(include_acknowledged).lower()}
    return await _call(nic, "GET", "/alerts", params=params)


async def acknowledge_alert(nic: str, alert_id: str) -> dict[str, Any]:
    return await _call(nic, "POST", f"/alerts/{alert_id}/ack")


async def add_companion(nic: str, companion: dict[str, Any]) -> dict[str, Any]:
    return await _call(nic, "POST", "/companions", json=companion)


async def update_preferences(nic: str, preferred_language: str) -> dict[str, Any]:
    return await _call(nic, "PATCH", json={"preferred_language": preferred_language})
