from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from cg_common.internal import Actor
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from httpx import ASGITransport

from tests.system import RUN, TODAY, Gateway, acting_as, as_citizen

WARDEN = "k.perera@wildlife.gov.lk"
SUPERVISOR = "n.wickramasinghe@railway.gov.lk"
OFFICER = "r.jayasinghe@immigration.gov.lk"
ENDPOINT = "/internal/mcp/"


@asynccontextmanager
async def officer_tools(gateway: Gateway, email: str) -> AsyncIterator[Client]:
    """An MCP client connected to the portal's officer endpoint, signed in as this officer."""
    from cg_gateway.main import officer_mcp_app
    from cg_portal.main import app as portal_app

    headers = await gateway.staff(email)

    def factory(**kwargs) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=ASGITransport(app=portal_app),
            headers={**headers, **(kwargs.get("headers") or {})},
            timeout=kwargs.get("timeout", 30.0),
        )

    async with officer_mcp_app.lifespan(officer_mcp_app):
        async with Client(
            StreamableHttpTransport("http://portal/mcp/officer", httpx_client_factory=factory)
        ) as client:
            yield client


async def last_audit(gateway: Gateway) -> dict:
    return (await gateway.internal("GET", "/internal/audit?limit=1")).json()[0]


async def test_warden_closes_a_block_through_mcp_under_their_own_name(gateway: Gateway) -> None:
    day = TODAY.isoformat()
    async with officer_tools(gateway, WARDEN) as tools:
        names = {tool.name for tool in await tools.list_tools()}
        assert {"wildlife.change_block_status", "railways.add_carriage"} <= names

        status = await tools.call_tool("wildlife.park_status", {"park": "yala"})
        assert any(block["block_id"] == "yala-b1" for block in status.structured_content["blocks"])
        effect = await tools.call_tool(
            "wildlife.closure_effect", {"block_id": "yala-b1", "date_from": day, "date_to": day}
        )
        assert effect.structured_content["total"] == len(effect.structured_content["permit_nos"])

        closed = await tools.call_tool(
            "wildlife.change_block_status",
            {
                "block_id": "yala-b1",
                "action": "close_block",
                "date_from": day,
                "date_to": day,
                "reason": "Flooded track",
            },
        )
        assert closed.structured_content["block"]["status"] == "closed"
        assert closed.structured_content["affected"] == effect.structured_content
        entry = await last_audit(gateway)
        assert entry["action"] == "state.close_block"
        assert entry["actor_id"] == "stf_perera"

        with pytest.raises(ToolError, match="FORBIDDEN"):
            await tools.call_tool("railways.summary", {})


async def test_railways_supervisor_adds_a_carriage_through_mcp(gateway: Gateway) -> None:
    async with officer_tools(gateway, SUPERVISOR) as tools:
        summary = await tools.call_tool("railways.summary", {})
        assert summary.structured_content["active_trains"] == 5
        added = await tools.call_tool("railways.add_carriage", {"run_id": RUN, "seats": 60})
        assert added.structured_content["run_id"] == RUN
        entry = await last_audit(gateway)
        assert entry["action"] == "state.add_carriage"
        assert entry["actor_id"] == "stf_wickramasinghe"

        with pytest.raises(ToolError, match="FORBIDDEN"):
            await tools.call_tool("wildlife.list_refunds", {})


async def test_officer_mcp_needs_operations_staff_and_the_portal(gateway: Gateway) -> None:
    officer = await gateway.staff(OFFICER)
    refused = await gateway.portal.post("/mcp/officer", headers=officer, json={})
    assert refused.status_code == 403
    assert (await gateway.portal.post("/mcp/officer", json={})).status_code == 401

    no_identity = await gateway.internal("POST", ENDPOINT, json={})
    assert no_identity.status_code == 401
    citizen = await gateway.internal("POST", ENDPOINT, actor=as_citizen("903450342V"), json={})
    assert citizen.status_code == 403
    officer_actor = Actor(kind="officer", id="stf_perera", department="wildlife")
    sovereign = await gateway.client.post(
        ENDPOINT,
        headers={"X-Internal-Token": "test-sovereign-token", **acting_as(officer_actor)},
        json={},
    )
    assert sovereign.status_code == 403
