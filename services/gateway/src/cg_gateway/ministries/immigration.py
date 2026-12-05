"""Department of Immigration and Emigration: traveller records and ETAs."""

from datetime import date
from typing import Any

from cg_gateway.ministries.client import call


async def _call(method: str, path: str, **kwargs: Any) -> Any:
    return await call("immigration", method, f"/immigration{path}", **kwargs)


async def traveller(passport_no: str) -> dict[str, Any]:
    return await _call("GET", f"/travellers/{passport_no}")


async def history(passport_no: str) -> list[dict[str, Any]]:
    return await _call("GET", f"/history/{passport_no}")


async def watchlist(passport_no: str) -> dict[str, Any]:
    return await _call("GET", f"/watchlist/{passport_no}")


async def issue_eta(
    passport_no: str, valid_from: date, valid_until: date, case_id: str
) -> dict[str, Any]:
    return await _call(
        "POST",
        "/etas",
        json={
            "passport_no": passport_no,
            "valid_from": valid_from.isoformat(),
            "valid_until": valid_until.isoformat(),
            "case_id": case_id,
        },
    )
