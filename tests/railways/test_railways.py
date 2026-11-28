from datetime import timedelta

import httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from httpx import ASGITransport, AsyncClient

from tests.railways.conftest import TODAY
from tests.system import INTERNAL_HEADERS

RUN = "1005-2026-12-05-second"


async def test_requests_without_internal_token_are_refused(railways_client: AsyncClient) -> None:
    response = await railways_client.get("/railways/trains", headers={"X-Internal-Token": "wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    mcp_refused = await railways_client.post(
        "/mcp/railways/", headers={"X-Internal-Token": "wrong"}, json={}
    )
    assert mcp_refused.status_code == 401


async def test_december_runs_are_near_full_for_partners(railways_client: AsyncClient) -> None:
    run = (await railways_client.get(f"/railways/runs/{RUN}")).json()
    assert run["capacity"] == 120
    assert run["citizen_quota"] == 36
    assert run["fare_lkr"] == 1500
    assert "Nanu Oya" in run["stops"]
    assert run["available_partner"] < run["available_citizen"]
    assert run["load_factor"] >= 0.7


async def test_partner_booking_beyond_share_gets_quota_refusal(
    railways_client: AsyncClient,
) -> None:
    run = (await railways_client.get(f"/railways/runs/{RUN}")).json()
    assert run["available_partner"] == 6
    response = await railways_client.post(
        "/railways/bookings",
        json={"run_id": RUN, "travellers": [f"T{n}" for n in range(7)], "channel": "partner"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NO_PARTNER_AVAILABILITY"


async def test_citizen_books_from_quota_and_cancel_restores(railways_client: AsyncClient) -> None:
    before = (await railways_client.get(f"/railways/runs/{RUN}")).json()
    booked = await railways_client.post(
        "/railways/bookings",
        json={"run_id": RUN, "travellers": ["903450342V", "C2", "C3", "C4"], "channel": "citizen"},
    )
    assert booked.status_code == 201
    payload = booked.json()
    assert payload["coach"] == "B1" and len(payload["seat_numbers"]) == 4
    assert payload["fare_lkr"] == 6000
    after = (await railways_client.get(f"/railways/runs/{RUN}")).json()
    assert after["booked_citizen"] == before["booked_citizen"] + 4
    await railways_client.delete(f"/railways/bookings/{payload['pnr']}")
    restored = (await railways_client.get(f"/railways/runs/{RUN}")).json()
    assert restored["booked_citizen"] == before["booked_citizen"]


async def test_added_carriage_is_split_by_quota(railways_client: AsyncClient) -> None:
    run = (await railways_client.post(f"/railways/runs/{RUN}/carriages", json={"seats": 60})).json()
    assert run["capacity"] == 180
    assert run["citizen_quota"] == 54
    assert run["carriages"] == 2


async def test_counter_booking_checkin_delays_run_generation_and_retire(
    railways_client: AsyncClient,
) -> None:
    counter = await railways_client.post(
        "/railways/bookings",
        json={"run_id": RUN, "travellers": ["WALKIN-1", "WALKIN-2"], "channel": "counter"},
    )
    assert counter.status_code == 201
    pnr = counter.json()["pnr"]

    checked = await railways_client.post(f"/railways/bookings/{pnr}/check-in")
    assert checked.status_code == 200 and checked.json()["status"] == "checked_in"

    refused_cancel = await railways_client.delete(f"/railways/bookings/{pnr}")
    assert refused_cancel.status_code == 409

    start = TODAY
    end = TODAY + timedelta(days=2)
    delayed = await railways_client.post(
        "/railways/trains/1015/status",
        json={
            "status": "delayed",
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
            "delay_minutes": 40,
            "reason": "Signal fault",
        },
    )
    assert delayed.status_code == 200 and delayed.json()["delay_minutes"] == 40

    future_from = TODAY + timedelta(days=25)
    future_to = TODAY + timedelta(days=27)
    generated = await railways_client.post(
        "/railways/runs/generate",
        json={
            "train_no": "1005",
            "date_from": future_from.isoformat(),
            "date_to": future_to.isoformat(),
        },
    )
    assert generated.status_code == 200 and generated.json()["created"] == 9

    detail = (await railways_client.get("/railways/trains/1005")).json()
    assert detail["train"]["fares_lkr"]["first"] == 3000

    summary = (await railways_client.get("/railways/summary")).json()
    assert summary["active_trains"] == 5 and summary["bookings_checked_in"] >= 1
    assert summary["fare_revenue_lkr"] >= counter.json()["fare_lkr"]

    cannot_retire = await railways_client.delete("/railways/trains/1005")
    assert cannot_retire.status_code == 409


async def test_railways_operations_mcp_server(railways_client: AsyncClient) -> None:
    from cg_sandboxes.main import app, railways_mcp_app

    def factory(**kwargs) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=ASGITransport(app=app),
            headers={**INTERNAL_HEADERS, **(kwargs.get("headers") or {})},
            timeout=kwargs.get("timeout", 30.0),
        )

    async with railways_mcp_app.lifespan(railways_mcp_app):
        async with Client(
            StreamableHttpTransport("http://sbx/mcp/railways/", httpx_client_factory=factory)
        ) as mcp:
            tools = await mcp.list_tools()
            names = {tool.name for tool in tools}
            assert {
                "railways.ops.summary",
                "railways.ops.list_trains",
                "railways.ops.create_train",
                "railways.ops.add_carriage",
                "railways.ops.create_counter_booking",
                "railways.ops.checkin_booking",
            } <= names
            summary = await mcp.call_tool("railways.ops.summary", {})
            assert summary.structured_content["active_trains"] == 5
            booked = await mcp.call_tool(
                "railways.ops.create_counter_booking", {"run_id": RUN, "seats": 1}
            )
            pnr = booked.structured_content["pnr"]
            checked = await mcp.call_tool("railways.ops.checkin_booking", {"pnr": pnr})
            assert checked.structured_content["status"] == "checked_in"


async def test_segment_search_and_rebook(railways_client: AsyncClient) -> None:
    runs = (
        await railways_client.get(
            "/railways/trains",
            params={
                "origin": "Peradeniya",
                "destination": "Nanu Oya",
                "date": "2026-12-05",
                "class": "second",
            },
        )
    ).json()
    assert len(runs) >= 2
    podi = next(run for run in runs if run["train_no"] == "1005")
    assert 0 < podi["fare_lkr"] < 1500

    booked = (
        await railways_client.post(
            "/railways/bookings",
            json={"run_id": RUN, "travellers": ["903450342V"], "channel": "citizen"},
        )
    ).json()
    rebooked = await railways_client.post(
        f"/railways/bookings/{booked['pnr']}/rebook",
        json={"new_run_id": "1015-2026-12-05-second"},
    )
    assert rebooked.status_code == 200
    assert rebooked.json()["run_id"] == "1015-2026-12-05-second"
