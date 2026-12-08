import tomllib
from pathlib import Path

import httpx
import httpx2
from fastmcp.utilities.tests import StreamingASGITransport

from tests.system import Gateway, as_officer, guest_token

RIDE = Path(__file__).resolve().parents[2] / "services" / "ride_agent"
UBER = ("cl_uber_rides_01", "uber-dev-secret")


def test_uber_shares_no_government_code() -> None:
    dependencies = tomllib.loads((RIDE / "pyproject.toml").read_text())["project"]["dependencies"]
    assert not any(dependency.startswith("cg-") for dependency in dependencies)
    for source in (RIDE / "src").rglob("*.py"):
        text = source.read_text()
        assert "cg_common" not in text and "cg_hotel" not in text, f"{source} imports other code"


async def test_uber_has_read_only_access(gateway: Gateway) -> None:
    token = await gateway.partner_token(*UBER)
    found = await gateway.tool(
        "railways.search_trains",
        token,
        {"origin": "Kandy", "destination": "Ella", "date": "2026-12-05"},
    )
    assert found["runs"]
    refused = await gateway.tool(
        "railways.book_seats", token, {"run_id": "1005-2026-12-05-second", "travellers": ["t"]}
    )
    assert refused == {"error": "SCOPE_MISSING"}


async def test_ride_follows_a_government_train_delay(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_gateway.main import mcp_app
    from cg_ride import gateway_client, planner
    from cg_ride.main import app as ride_app

    planner.reset_rides()

    def mcp_factory(headers=None, timeout=None, auth=None, **kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=StreamingASGITransport(gateway_app),
            base_url="http://gw",
            headers=headers,
            timeout=timeout,
            auth=auth,
            **kwargs,
        )

    gateway_client.use_gateway_transport(
        httpx.ASGITransport(app=gateway_app), mcp_client_factory=mcp_factory
    )
    try:
        async with (
            mcp_app.lifespan(mcp_app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=ride_app), base_url="http://ride"
            ) as ride_api,
        ):
            refused = await ride_api.post(
                "/api/rides",
                json={"message": "Train 1005"},
                headers={"Authorization": f"Bearer {guest_token()}"},
            )
            assert refused.status_code == 401

            login = await ride_api.post("/api/rides/demo-login", json={})
            rider = {"Authorization": f"Bearer {login.json()['access_token']}"}
            booked = await ride_api.post(
                "/api/rides",
                headers=rider,
                json={"message": "Drop me for train 1005 on 2026-12-05 from Kandy city"},
            )
            assert booked.status_code == 200, booked.text
            ride = booked.json()
            assert ride["status"] == "scheduled" and ride["pickup_at"] == "08:10"

            delayed = await gateway.internal(
                "POST",
                "/internal/state-changes",
                json={
                    "service": "railways",
                    "action": "delay_run",
                    "target": "1005",
                    "from_date": "2026-12-05",
                    "to_date": "2026-12-05",
                    "delay_minutes": 30,
                    "reason": "Signal fault",
                },
                actor=as_officer("stf_wickramasinghe"),
            )
            assert delayed.status_code == 200, delayed.text
            await planner.apply_event(
                {
                    "type": "state.changed",
                    "data": {
                        "service": "railways",
                        "action": "delay_run",
                        "target": "1005",
                        "from": "2026-12-05",
                        "to": "2026-12-05",
                        "reason": "Signal fault",
                    },
                }
            )

            after = (await ride_api.get(f"/api/rides/{ride['ride_id']}", headers=rider)).json()
            assert after["status"] == "rescheduled"
            assert after["pickup_at"] == "08:40"
            assert after["train"]["delay_minutes"] == 30
    finally:
        gateway_client.use_gateway_transport(None)
