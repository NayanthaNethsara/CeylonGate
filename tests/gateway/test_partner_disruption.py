"""A partner hears about a closure that hits its guest's permit, and can claim the refund."""

import json

import httpx

from tests.gateway.test_pipeline import FAMILY, HILL, consent_for
from tests.system import SLOT, Gateway, as_warden, close_block, guest_token

PERMIT_ITEM = {
    "action": "wildlife.book_permit",
    "label": "Book a Yala safari",
    "detail": "Yala block 5, Sun 6 Dec, morning",
    "pax": 2,
    "slot_id": SLOT,
}


async def test_partner_gets_closure_webhook_and_refund_decision(gateway: Gateway) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import Partner, WebhookDelivery
    from cg_gateway.services.webhooks import use_webhook_transport
    from sqlalchemy import select

    received: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        received.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    async with get_database().session() as session:
        partner = await session.get(Partner, "ptr_hillcountry")
        assert partner is not None
        partner.webhook_url = "https://partner.example/webhook"
        await session.commit()

    use_webhook_transport(httpx.MockTransport(handler))
    try:
        agent = await gateway.partner_token(*HILL)
        guest = guest_token()
        consent, tokens = await consent_for(gateway, agent, [PERMIT_ITEM], FAMILY[:2], guest)
        obo = await gateway.obo_token(guest, agent)
        permit = await gateway.tool(
            "wildlife.book_permit", obo, {"slot_id": SLOT, "pax": 2, "travellers": tokens}, consent
        )
        assert "error" not in permit, permit

        # Before the closure there is nothing to refund.
        early = await gateway.tool(
            "wildlife.request_closure_refund", agent, {"permit_no": permit["permit_no"]}
        )
        assert "error" in early

        await close_block(gateway)
        disrupted = [item for item in received if item.get("type") == "booking.disrupted"]
        assert len(disrupted) == 1, received
        data = disrupted[0]["data"]
        assert data["ref"] == permit["permit_no"]
        assert data["reason"] == "Flooded track"
        assert "wildlife.request_closure_refund" in data["next_steps"]

        # Another partner cannot claim it.
        other = await gateway.tool(
            "wildlife.request_closure_refund",
            await gateway.partner_token("cl_coastal_agent", "coastal-dev-secret"),
            {"permit_no": permit["permit_no"]},
        )
        assert other.get("error") in {"NOT_FOUND", "SCOPE_MISSING"}

        refund = await gateway.tool(
            "wildlife.request_closure_refund",
            agent,
            {"permit_no": permit["permit_no"], "reason": "Block flooded"},
        )
        assert refund.get("refund_id"), refund

        decided = await gateway.internal(
            "POST",
            f"/internal/wildlife/refunds/{refund['refund_id']}/decision",
            json={"status": "approved"},
            actor=as_warden(),
        )
        assert decided.status_code == 200, decided.text
        outcome = [item for item in received if item.get("type") == "refund.decided"]
        assert len(outcome) == 1
        assert outcome[0]["data"]["status"] == "approved"
        assert outcome[0]["data"]["permit_no"] == permit["permit_no"]

        async with get_database().session() as session:
            rows = (
                await session.scalars(
                    select(WebhookDelivery).where(
                        WebhookDelivery.event_type.in_(("booking.disrupted", "refund.decided"))
                    )
                )
            ).all()
            assert {row.status for row in rows} == {"delivered"}
    finally:
        use_webhook_transport(None)


async def test_partner_hears_when_the_closure_is_lifted(gateway: Gateway) -> None:
    """The warden reopened the block before the partner acted: a signed booking.restored
    webhook says the permit stands, with nothing left to do."""
    from cg_gateway.db import get_database
    from cg_gateway.models import Partner
    from cg_gateway.services.webhooks import use_webhook_transport

    received: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        received.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    async with get_database().session() as session:
        partner = await session.get(Partner, "ptr_hillcountry")
        assert partner is not None
        partner.webhook_url = "https://partner.example/webhook"
        await session.commit()

    use_webhook_transport(httpx.MockTransport(handler))
    try:
        agent = await gateway.partner_token(*HILL)
        guest = guest_token()
        consent, tokens = await consent_for(gateway, agent, [PERMIT_ITEM], FAMILY[:2], guest)
        obo = await gateway.obo_token(guest, agent)
        permit = await gateway.tool(
            "wildlife.book_permit", obo, {"slot_id": SLOT, "pax": 2, "travellers": tokens}, consent
        )
        assert "error" not in permit, permit
        await close_block(gateway)
        reopened = await gateway.internal(
            "POST",
            "/internal/state-changes",
            json={"service": "wildlife", "action": "open_block", "target": "yala-b5"},
            actor=as_warden(),
        )
        assert reopened.status_code == 200, reopened.text
        [restored] = [item for item in received if item.get("type") == "booking.restored"]
        assert restored["data"]["ref"] == permit["permit_no"]
        assert restored["data"]["next_steps"] == []
    finally:
        use_webhook_transport(None)
