from cg_common.auth import verify_token
from cg_gateway.db import get_database
from cg_gateway.pipeline.checks import live_partner_agent

from tests.system import Gateway, as_officer


async def test_partner_stream_takes_the_token_from_the_header_only(gateway: Gateway) -> None:
    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    in_url = await gateway.client.get(f"/events?access_token={token}")
    assert in_url.status_code == 401


async def test_partner_stream_needs_an_approved_partner(gateway: Gateway) -> None:
    pending = await gateway.partner_token("cl_cinnamon_concierge_01", "cinnamon-dev-secret")
    refused = await gateway.client.get("/events", headers={"Authorization": f"Bearer {pending}"})
    assert refused.json()["error"]["code"] == "PARTNER_PENDING"

    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    await gateway.internal(
        "POST", "/internal/partners/ptr_test/revoke", actor=as_officer("stf_admin")
    )
    revoked = await gateway.client.get("/events", headers={"Authorization": f"Bearer {token}"})
    assert revoked.json()["error"]["code"] == "PARTNER_REVOKED"


async def test_an_active_partner_with_a_live_key_may_stream(gateway: Gateway) -> None:
    principal = await verify_token(await gateway.partner_token("cl_test_agent", "test-dev-secret"))
    async with get_database().session() as session:
        partner = await live_partner_agent(session, principal)
    assert partner.id == "ptr_test"
