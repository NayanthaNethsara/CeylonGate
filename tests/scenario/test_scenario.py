from datetime import date

import httpx
import httpx2
from fastmcp.utilities.tests import StreamingASGITransport

from scripts.scenario import Clients, run_scenario
from tests.system import INTERNAL_HEADERS, Gateway

EVENT_FIELDS = {"id", "type", "ts", "trace_id", "data"}


async def test_full_government_scenario(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_gateway.main import mcp_app
    from cg_hotel import gateway_client, rooms
    from cg_hotel.main import app as hotel_app
    from cg_hotel.planner import reset_sessions
    from cg_hotel.signing import use_jwks_transport

    def factory(headers=None, timeout=None, auth=None, **kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=StreamingASGITransport(gateway_app),
            base_url="http://gw",
            headers=headers,
            timeout=timeout,
            auth=auth,
            **kwargs,
        )

    reset_sessions()
    rooms.reset_rooms()
    use_jwks_transport(httpx.ASGITransport(app=gateway_app))
    gateway_client.use_gateway_transport(
        httpx.ASGITransport(app=gateway_app), mcp_client_factory=factory
    )
    try:
        async with (
            mcp_app.lifespan(mcp_app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=hotel_app), base_url="http://hotel"
            ) as hotel,
        ):
            clients = Clients(
                gateway=gateway.client,
                portal=gateway.portal,
                sovereign=gateway.sovereign,
                hotel=hotel,
                internal_token="test-internal-token",
                mcp_url="http://gw/mcp/",
                mcp_client_factory=factory,
            )
            results = await run_scenario(clients, date.today())
    finally:
        gateway_client.use_gateway_transport(None)
        use_jwks_transport(None)
    assert [result.number for result in results] == list(range(1, 18))

    events = (await gateway.client.get("/internal/events", headers=INTERNAL_HEADERS)).json()
    assert events and all(EVENT_FIELDS <= set(event) for event in events)
    assert [event["id"] for event in events] == sorted(event["id"] for event in events)
