import httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from httpx import ASGITransport, AsyncClient

from tests.system import INTERNAL_HEADERS


async def test_requests_without_internal_token_are_refused(sandbox_client: AsyncClient) -> None:
    response = await sandbox_client.get(
        "/wildlife/parks/yala/status", headers={"X-Internal-Token": "wrong"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_closed_block_refuses_permits_in_window(sandbox_client: AsyncClient) -> None:
    await sandbox_client.post(
        "/wildlife/blocks/yala-b1/status",
        json={
            "status": "closed",
            "closed_from": "2026-12-04",
            "closed_to": "2026-12-06",
            "reason": "flooding",
        },
    )
    blocks = (await sandbox_client.get("/wildlife/parks/yala/status?date=2026-12-05")).json()
    assert {block["block_id"]: block["status"] for block in blocks}["yala-b1"] == "closed"
    refused = await sandbox_client.post(
        "/wildlife/permits",
        json={
            "slot_id": "yala-b1-2026-12-05-morning",
            "pax": 3,
            "travellers": ["A"],
            "channel": "partner",
        },
    )
    assert refused.json()["error"]["code"] == "BLOCK_CLOSED"
    allowed = await sandbox_client.post(
        "/wildlife/permits",
        json={
            "slot_id": "yala-b5-2026-12-05-morning",
            "pax": 3,
            "travellers": ["A"],
            "channel": "partner",
        },
    )
    assert allowed.status_code == 201
    assert allowed.json()["permit_no"].startswith("YL-B5-")


async def test_group_request_counter_offer_then_accept_issues_permits(
    sandbox_client: AsyncClient,
) -> None:
    created = (
        await sandbox_client.post(
            "/wildlife/group-requests",
            json={"block_id": "yala-b5", "date": "2026-12-12", "jeeps": 3, "start_time": "06:00"},
        )
    ).json()
    offered = await sandbox_client.patch(
        f"/wildlife/group-requests/{created['request_id']}",
        json={"status": "counter_offered", "decided_start_time": "06:30"},
    )
    assert offered.json()["permit_nos"] == []
    accepted = await sandbox_client.patch(
        f"/wildlife/group-requests/{created['request_id']}", json={"status": "accepted"}
    )
    assert len(accepted.json()["permit_nos"]) == 3


async def test_immigration_records_for_name_mismatch_case(sandbox_client: AsyncClient) -> None:
    history = (await sandbox_client.get("/immigration/history/C01X449271")).json()
    assert history[0]["name_on_record"] == "Lena Mueller"
    assert (await sandbox_client.get("/immigration/watchlist/W00000001")).json()["listed"]
    assert not (await sandbox_client.get("/immigration/watchlist/C01X338815")).json()["listed"]


async def test_multi_park_wildlife_permit_detail_and_reschedule(
    sandbox_client: AsyncClient,
) -> None:
    parks = (await sandbox_client.get("/wildlife/parks")).json()
    assert {park["park_id"] for park in parks} == {"yala", "udawalawe", "wilpattu", "horton"}

    booked = await sandbox_client.post(
        "/wildlife/permits",
        json={
            "slot_id": "udawalawe-b1-2026-12-05-morning",
            "pax": 2,
            "travellers": ["903450342V", "926781234V"],
            "channel": "citizen",
        },
    )
    assert booked.status_code == 201
    permit = booked.json()
    assert permit["fee_lkr"] == 12000 + 2 * 1200

    detail = (await sandbox_client.get(f"/wildlife/permits/{permit['permit_no']}")).json()
    assert detail["park_id"] == "udawalawe" and detail["block_status"] == "open"

    moved = await sandbox_client.post(
        f"/wildlife/permits/{permit['permit_no']}/reschedule",
        json={"new_slot_id": "wilpattu-b1-2026-12-06-afternoon"},
    )
    assert moved.status_code == 200
    assert moved.json()["park_id"] == "wilpattu"
    assert moved.json()["rescheduled_from"] == "udawalawe-b1-2026-12-05-morning"


async def test_wildlife_operations_mcp_server(sandbox_client: AsyncClient) -> None:
    from cg_sandboxes.main import app, wildlife_mcp_app

    def factory(**kwargs) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=ASGITransport(app=app),
            headers={**INTERNAL_HEADERS, **(kwargs.get("headers") or {})},
            timeout=kwargs.get("timeout", 30.0),
        )

    async with wildlife_mcp_app.lifespan(wildlife_mcp_app):
        async with Client(
            StreamableHttpTransport("http://sbx/mcp/wildlife/", httpx_client_factory=factory)
        ) as mcp:
            tools = await mcp.list_tools()
            names = {tool.name for tool in tools}
            assert {
                "wildlife.ops.list_parks",
                "wildlife.ops.park_status",
                "wildlife.ops.set_block_status",
                "wildlife.ops.reschedule_permit",
            } <= names
            parks = await mcp.call_tool("wildlife.ops.list_parks", {})
            assert len(parks.structured_content["parks"]) == 4


async def test_citizen_companions_and_alerts(sandbox_client: AsyncClient) -> None:
    profile = (await sandbox_client.get("/citizens/903450342V")).json()
    assert len(profile["companions"]) == 2

    added = await sandbox_client.post(
        "/citizens/903450342V/companions",
        json={"name": "Kasun Perera", "nic_no": "200145600123", "relation": "child"},
    )
    assert added.status_code == 201 and len(added.json()["companions"]) == 3

    alerts = (await sandbox_client.get("/citizens/903450342V/alerts")).json()
    assert len(alerts) >= 1
    acked = await sandbox_client.post(f"/citizens/903450342V/alerts/{alerts[0]['alert_id']}/ack")
    assert acked.status_code == 200 and acked.json()["acknowledged"] is True
