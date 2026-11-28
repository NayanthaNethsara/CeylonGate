import asyncio
import sys
from datetime import date

from cg_common.config import get_settings
from httpx import AsyncClient

from scripts.scenario import Clients, run_scenario


async def main() -> int:
    settings = get_settings()
    async with (
        AsyncClient(base_url=settings.gateway_url, timeout=60) as gateway,
        AsyncClient(base_url=settings.gov_portal_api_url, timeout=60) as portal,
        AsyncClient(base_url=settings.sovereign_agent_url, timeout=60) as sovereign,
    ):
        clients = Clients(
            gateway=gateway,
            portal=portal,
            sovereign=sovereign,
            internal_token=settings.internal_service_token,
            mcp_url=f"{settings.gateway_url.rstrip('/')}/mcp/",
        )
        try:
            results = await run_scenario(clients, date.today())
        except AssertionError as error:
            print(f"Scenario failed: {error}")
            return 1
    for result in results:
        print(f"{result.number:>2}  {result.title:<42} {result.detail}")
    print(f"\nAll {len(results)} steps passed.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
