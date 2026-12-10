from cg_common.cache import get_cache
from cg_gateway.db import get_database
from cg_gateway.seed import reset_and_seed

from tests.system import RUN, SLOT, Gateway, as_citizen, as_officer, as_warden, guest_token

HILL = ("cl_hillcountry_agent", "hillcountry-dev-secret")


async def consent_for(
    gateway: Gateway, agent: str, items: list[dict], travellers: list[dict], guest: str
) -> tuple[str, list[str]]:
    created = await gateway.client.post(
        "/consents/requests",
        headers={"Authorization": f"Bearer {agent}"},
        json={"purpose": "Family trip", "items": items, "travellers": travellers},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    approved = await gateway.client.post(
        f"/consents/requests/{body['consent_request_id']}/approve",
        headers={"Authorization": f"Bearer {guest}"},
    )
    assert approved.status_code == 200, approved.text
    return approved.json()["consent_id"], [item["token"] for item in body["traveller_tokens"]]


FAMILY = [
    {"document_no": "C01X338815", "name": "Anna Müller"},
    {"document_no": "C01X561203", "name": "Jonas Müller"},
    {"document_no": "C01X449271", "name": "Lena Müller"},
]
TRAIN_ITEM = {
    "action": "railways.book_seats",
    "label": "Book 3 train seats",
    "detail": "Kandy to Ella, Sat 5 Dec, 08:45",
    "pax": 3,
    "run_id": RUN,
}


async def test_read_tool_for_active_partner_is_billed(gateway: Gateway) -> None:
    token = await gateway.partner_token(*HILL)
    result = await gateway.tool(
        "railways.search_trains",
        token,
        {"origin": "Kandy", "destination": "Ella", "date": "2026-12-05", "pax": 3},
    )
    assert result["fee_lkr"] == 1
    run = next(run for run in result["runs"] if run["run_id"] == RUN)
    assert run["available_for_you"] == 6
    assert "available_citizen" not in run


async def test_unauthenticated_and_pending_partner_refused(gateway: Gateway) -> None:
    assert (await gateway.tool("wildlife.get_park_status", None, {}))["error"] == "UNAUTHENTICATED"
    token = await gateway.partner_token("cl_cinnamon_concierge_01", "cinnamon-dev-secret")
    assert (await gateway.tool("wildlife.get_park_status", token, {}))["error"] == "PARTNER_PENDING"
    approved = await gateway.internal(
        "POST",
        "/internal/applications/app_cinnamon/approve",
        json={"scopes": ["wildlife:read", "railways:read"]},
        actor=as_officer("stf_admin"),
    )
    assert approved.status_code == 200
    token = await gateway.partner_token("cl_cinnamon_concierge_01", "cinnamon-dev-secret")
    assert "blocks" in await gateway.tool("wildlife.get_park_status", token, {})


async def test_revoked_partner_refused_and_refusal_audited(gateway: Gateway) -> None:
    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    await gateway.internal(
        "POST",
        "/internal/partners/ptr_test/revoke",
        actor=as_officer("stf_admin"),
    )
    result = await gateway.tool("railways.search_trains", token, {"origin": "Kandy"})
    assert result["error"] == "PARTNER_REVOKED"
    refused = (await gateway.internal("GET", "/internal/audit?refused_only=true")).json()
    assert refused[0]["outcome"] == "refused:PARTNER_REVOKED"
    assert (await gateway.internal("GET", "/internal/audit/verify")).json()["ok"]


async def test_a_reset_lets_a_previously_revoked_partner_back_in(gateway: Gateway) -> None:
    await gateway.internal(
        "POST", "/internal/partners/ptr_test/revoke", actor=as_officer("stf_admin")
    )
    async with get_database().session() as session:
        await reset_and_seed(session)
    assert await get_cache().revocation_get("ptr_test") is False
    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    search = {"origin": "Kandy", "destination": "Ella", "date": "2026-12-05", "pax": 1}
    assert "runs" in await gateway.tool("railways.search_trains", token, search)


async def test_scope_and_service_switch(gateway: Gateway) -> None:
    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    assert (await gateway.tool("wildlife.get_park_status", token, {}))["error"] == "SCOPE_MISSING"
    hill = await gateway.partner_token(*HILL)
    await gateway.internal(
        "POST",
        "/internal/services/wildlife/disable",
        json={"reason": "Flood response"},
        actor=as_officer("stf_admin"),
    )
    assert (await gateway.tool("wildlife.get_park_status", hill, {}))["error"] == "SERVICE_PAUSED"
    await gateway.internal(
        "POST",
        "/internal/services/wildlife/enable",
        json={"reason": "Resolved"},
        actor=as_officer("stf_admin"),
    )
    assert "blocks" in await gateway.tool("wildlife.get_park_status", hill, {})


async def test_consent_flow_books_and_enforces_limits(gateway: Gateway) -> None:
    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(gateway, agent, [TRAIN_ITEM], FAMILY, guest)
    obo = await gateway.obo_token(guest, agent)

    missing = await gateway.tool("railways.book_seats", obo, {"run_id": RUN, "travellers": tokens})
    assert missing["error"] == "CONSENT_REQUIRED"
    other_partner = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    not_theirs = await gateway.tool(
        "railways.book_seats", other_partner, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert not_theirs["error"] == "CONSENT_INVALID"
    other_guest = await gateway.obo_token(guest_token("someone.else"), agent)
    wrong_user = await gateway.tool(
        "railways.book_seats", other_guest, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert wrong_user["error"] == "CONSENT_INVALID"
    wrong_run = await gateway.tool(
        "railways.book_seats",
        obo,
        {"run_id": "1015-2026-12-05-second", "travellers": tokens},
        consent,
    )
    assert wrong_run["error"] == "CONSENT_EXCEEDED"

    booked = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert booked["seats"] == 3 and booked["fee_lkr"] == 50
    reused = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens[:1]}, consent
    )
    assert reused["error"] == "CONSENT_EXCEEDED"


async def test_partner_agent_books_with_the_guests_approval(gateway: Gateway) -> None:
    """The guest's approval on CeylonGate is the delegation: the partner presents it with its
    own token, and the gateway still acts for the guest who approved."""
    agent = await gateway.partner_token(*HILL)
    consent, tokens = await consent_for(gateway, agent, [TRAIN_ITEM], FAMILY, guest_token())
    booked = await gateway.tool(
        "railways.book_seats", agent, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert booked["seats"] == 3 and booked["fee_lkr"] == 50
    reused = await gateway.tool(
        "railways.book_seats", agent, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert reused["error"] == "CONSENT_EXCEEDED"
    no_consent = await gateway.tool(
        "railways.book_seats", agent, {"run_id": RUN, "travellers": tokens}
    )
    assert no_consent["error"] == "CONSENT_REQUIRED"


async def test_partner_cannot_take_citizen_quota(gateway: Gateway) -> None:
    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    group = [{"document_no": f"X{n}", "name": f"Guest {n}"} for n in range(7)]
    item = {**TRAIN_ITEM, "pax": 7}
    consent, tokens = await consent_for(gateway, agent, [item], group, guest)
    obo = await gateway.obo_token(guest, agent)
    result = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert result["error"] == "NO_PARTNER_AVAILABILITY"


async def test_citizen_channel_is_free_and_identity_limited(gateway: Gateway) -> None:
    first = await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={"args": {"run_id": RUN}},
        actor=as_citizen("903450342V"),
    )
    assert first.status_code == 200, first.text
    assert first.json()["fee_lkr"] == 0
    second = await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={"args": {"run_id": RUN}},
        actor=as_citizen("903450342V"),
    )
    assert second.json()["error"]["code"] == "IDENTITY_LIMIT"


async def test_permit_in_closed_block_is_refused(gateway: Gateway) -> None:
    await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "wildlife",
            "action": "close_block",
            "target": "yala-b1",
            "from_date": "2026-12-04",
            "to_date": "2026-12-06",
            "reason": "flooding",
        },
        actor=as_warden("stf_warden"),
    )
    closed = await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": "yala-b1-2026-12-06-morning", "pax": 4}},
        actor=as_citizen("903450342V"),
    )
    assert closed.json()["error"]["code"] == "BLOCK_CLOSED"
    open_block = await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 4}},
        actor=as_citizen("903450342V"),
    )
    assert open_block.json()["permit_no"].startswith("YL-B5-")


async def test_rate_limit(gateway: Gateway) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import Partner

    async with get_database().session() as session:
        partner = await session.get(Partner, "ptr_hillcountry")
        partner.rate_limit_per_min = 2
        await session.commit()
    token = await gateway.partner_token(*HILL)
    results = [await gateway.tool("wildlife.get_park_status", token, {}) for _ in range(3)]
    assert results[2]["error"] == "RATE_LIMITED"


async def test_partner_keys_subset_revoke_and_sandbox_billing(gateway: Gateway) -> None:
    owner = guest_token("hill.owner", "ops@hillcountry.demo")
    headers = {"Authorization": f"Bearer {owner}"}
    too_wide = await gateway.client.post(
        "/partner/credentials",
        headers={"Authorization": f"Bearer {guest_token('t', 'nobody@x')}"},
        json={"name": "Not mine", "scopes": ["railways:read"]},
    )
    assert too_wide.status_code == 403
    created = await gateway.client.post(
        "/partner/credentials",
        headers=headers,
        json={"name": "Read only", "scopes": ["railways:read"], "environment": "sandbox"},
    )
    assert created.status_code == 201, created.text
    key = created.json()
    token = await gateway.partner_token(key["credential"]["client_id"], key["client_secret"])
    production = await gateway.tool("railways.search_trains", token, {"origin": "Kandy"})
    assert production["error"] == "WRONG_ENVIRONMENT"
    search = await gateway.tool(
        "railways.search_trains", token, {"origin": "Kandy"}, environment="sandbox"
    )
    assert search["fee_lkr"] == 0
    paused = await gateway.tool("wildlife.get_park_status", token, {}, environment="sandbox")
    assert paused["error"] == "SCOPE_MISSING"
    await gateway.client.post(
        f"/partner/credentials/{key['credential']['id']}/revoke", headers=headers
    )
    revoked = await gateway.tool("railways.search_trains", token, {}, environment="sandbox")
    assert revoked["error"] == "KEY_REVOKED"


async def test_metrics_and_mcp_tool_list(gateway: Gateway) -> None:
    from cg_gateway.mcp_server import mcp

    names = sorted(tool.name for tool in await mcp.list_tools())
    assert names == sorted(
        [
            "railways.search_trains",
            "railways.get_train_schedule",
            "railways.get_booking",
            "railways.book_seats",
            "railways.rebook_booking",
            "railways.cancel_booking",
            "wildlife.list_parks",
            "wildlife.get_park_status",
            "wildlife.search_slots",
            "wildlife.get_permit",
            "wildlife.book_permit",
            "wildlife.reschedule_permit",
            "wildlife.cancel_permit",
            "wildlife.request_closure_refund",
        ]
    )
    token = await gateway.partner_token(*HILL)
    schedule = await gateway.tool("railways.get_train_schedule", token, {"train_no": "1005"})
    assert schedule["train"]["fares_lkr"]["second"] == 1500
    assert schedule["upcoming_runs"]
    await gateway.tool("wildlife.get_park_status", token, {})
    metrics = (await gateway.internal("GET", "/internal/metrics")).json()
    assert metrics["partner_calls"] == 2 and metrics["revenue_lkr"] == 2


async def test_partner_id_resolved_from_client_id_claim(gateway: Gateway) -> None:
    from cg_common.auth import issue_local_token

    token = issue_local_token(
        "agent-uuid-hill",
        ["railways:read"],
        aut="AGENT",
        aud="http://localhost:8000/mcp",
        client_id="cl_hillcountry_agent",
    )
    # Without explicit cg_partner_id, gateway resolves partner_id via PartnerCredential.client_id
    token_by_sub = issue_local_token(
        "cl_hillcountry_agent", ["railways:read"], aut="AGENT", aud="http://localhost:8000/mcp"
    )
    res = await gateway.tool("railways.search_trains", token_by_sub, {"origin": "Kandy"})
    assert "runs" in res
    assert (await gateway.tool("railways.search_trains", token, {"origin": "Kandy"}))["error"] == (
        "FORBIDDEN"
    )


async def test_retried_booking_with_same_idempotency_key_returns_first_result(
    gateway: Gateway,
) -> None:
    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(gateway, agent, [TRAIN_ITEM], FAMILY, guest)
    obo = await gateway.obo_token(guest, agent)
    args = {"run_id": RUN, "travellers": tokens, "idempotency_key": "trip-42-train"}

    first = await gateway.tool("railways.book_seats", obo, args, consent)
    retry = await gateway.tool("railways.book_seats", obo, args, consent)

    assert first["seats"] == 3
    assert retry.get("error") is None, retry
    assert retry["booking_id"] == first["booking_id"] and retry["pnr"] == first["pnr"]
