import tomllib
from pathlib import Path

import httpx

from tests.system import guest_token

HOTEL = Path(__file__).resolve().parents[2] / "services" / "hotel_agent"


def test_cinnamon_shares_no_government_code() -> None:
    dependencies = tomllib.loads((HOTEL / "pyproject.toml").read_text())["project"]["dependencies"]
    assert not any(dependency.startswith("cg-") for dependency in dependencies)
    for source in (HOTEL / "src").rglob("*.py"):
        assert "cg_common" not in source.read_text(), f"{source} imports government code"


async def test_hotel_refuses_a_token_issued_to_the_government_web_app() -> None:
    from cg_hotel.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://hotel"
    ) as hotel:
        refused = await hotel.post(
            "/api/concierge/chat",
            json={"message": "Plan a trip"},
            headers={"Authorization": f"Bearer {guest_token()}"},
        )
        own = (await hotel.post("/api/concierge/demo-login", json={})).json()["access_token"]
        unauthenticated = await hotel.post("/api/concierge/chat", json={"message": "Plan a trip"})

    assert refused.status_code == 401
    assert refused.json()["error"]["message"] == "This token was issued for another application"
    assert unauthenticated.status_code == 401
    assert own
