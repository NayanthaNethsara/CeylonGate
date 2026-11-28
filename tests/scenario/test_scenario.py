from datetime import date

import httpx2
from fastmcp.utilities.tests import StreamingASGITransport

from scripts.scenario import Clients, run_scenario
from tests.system import Gateway


async def test_full_government_scenario(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_gateway.main import mcp_app

    def factory(headers=None, timeout=None, auth=None, **kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=StreamingASGITransport(gateway_app),
            base_url="http://gw",
            headers=headers,
            timeout=timeout,
            auth=auth,
            **kwargs,
        )

    clients = Clients(
        gateway=gateway.client,
        portal=gateway.portal,
        sovereign=gateway.sovereign,
        internal_token="test-internal-token",
        mcp_url="http://gw/mcp/",
        mcp_client_factory=factory,
    )
    async with mcp_app.lifespan(mcp_app):
        results = await run_scenario(clients, date.today())
    assert [result.number for result in results] == [
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
        11,
        12,
        13,
        14,
        15,
        16,
        17,
    ]
