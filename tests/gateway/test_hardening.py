from datetime import UTC, datetime, timedelta

import pytest

from tests.gateway.test_pipeline import FAMILY, HILL, TRAIN_ITEM, consent_for
from tests.system import RUN, Gateway, as_citizen, as_officer, as_supervisor, guest_token


async def _set_credential(**values) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import PartnerCredential

    async with get_database().session() as session:
        key = await session.get(PartnerCredential, "key_hillcountry")
        for name, value in values.items():
            setattr(key, name, value)
        await session.commit()


async def test_consent_request_made_for_one_guest_cannot_be_taken_by_another(
    gateway: Gateway,
) -> None:
    agent = await gateway.partner_token(*HILL)
    anna = guest_token()
    obo = await gateway.obo_token(anna, agent)
    created = await gateway.client.post(
        "/consents/requests",
        headers={"Authorization": f"Bearer {obo}"},
        json={"purpose": "Family trip", "items": [TRAIN_ITEM], "travellers": FAMILY},
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["consent_request_id"]
    stranger = {"Authorization": f"Bearer {guest_token('mallory', 'm@example.com')}"}
    assert (
        await gateway.client.get(f"/consents/requests/{request_id}", headers=stranger)
    ).status_code == 403
    taken = await gateway.client.post(f"/consents/requests/{request_id}/approve", headers=stranger)
    assert taken.status_code == 403
    approved = await gateway.client.post(
        f"/consents/requests/{request_id}/approve", headers={"Authorization": f"Bearer {anna}"}
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"


async def test_consent_refuses_expired_too_many_people_and_fee_over_limit(
    gateway: Gateway,
) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import Consent

    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    obo = await gateway.obo_token(guest, agent)
    two_people = {**TRAIN_ITEM, "pax": 2}
    consent, tokens = await consent_for(gateway, agent, [two_people], FAMILY, guest)
    crowded = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert crowded["error"] == "CONSENT_EXCEEDED"

    capped = {**TRAIN_ITEM, "max_amount_lkr": 10}
    consent, tokens = await consent_for(gateway, agent, [capped], FAMILY, guest)
    pricey = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert pricey["error"] == "CONSENT_EXCEEDED"

    consent, tokens = await consent_for(gateway, agent, [TRAIN_ITEM], FAMILY, guest)
    async with get_database().session() as session:
        record = await session.get(Consent, consent)
        record.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await session.commit()
    expired = await gateway.tool(
        "railways.book_seats", obo, {"run_id": RUN, "travellers": tokens}, consent
    )
    assert expired["error"] == "CONSENT_INVALID"


async def test_expired_key_and_address_outside_allow_list_are_refused(gateway: Gateway) -> None:
    from cg_common.auth import verify_token
    from cg_common.errors import CGError
    from cg_gateway.invoke import invoke_tool

    token = await gateway.partner_token(*HILL)
    principal = await verify_token(token)
    await _set_credential(ip_allowlist=["10.0.0.0/8"])
    try:
        await invoke_tool("wildlife.get_park_status", {}, principal, client_ip="192.168.1.5")
        raise AssertionError("call from outside the allow-list was accepted")
    except CGError as error:
        assert error.code == "IP_NOT_ALLOWED"
    inside = await invoke_tool("wildlife.get_park_status", {}, principal, client_ip="10.1.2.3")
    assert "blocks" in inside
    await _set_credential(ip_allowlist=[], expires_at=datetime.now(UTC) - timedelta(days=1))
    assert (await gateway.tool("wildlife.get_park_status", token, {}))["error"] == "KEY_EXPIRED"


async def test_partner_status_is_checked_before_scope(gateway: Gateway) -> None:
    token = await gateway.partner_token("cl_test_agent", "test-dev-secret")
    await gateway.internal(
        "POST",
        "/internal/partners/ptr_test/revoke",
        actor=as_officer("stf_admin"),
    )
    assert (await gateway.tool("wildlife.get_park_status", token, {}))["error"] == (
        "PARTNER_REVOKED"
    )


async def test_sandbox_key_bookings_are_simulated(gateway: Gateway) -> None:
    owner = {"Authorization": f"Bearer {guest_token('hill.owner', 'ops@hillcountry.demo')}"}
    created = await gateway.client.post(
        "/partner/credentials",
        headers=owner,
        json={"name": "Test bench", "scopes": ["railways:read"], "environment": "sandbox"},
    )
    key = created.json()
    token = await gateway.partner_token(key["credential"]["client_id"], key["client_secret"])
    delegated = await gateway.tool(
        "railways.search_trains", token, {"origin": "Kandy"}, environment="sandbox"
    )
    assert delegated["fee_lkr"] == 0
    before = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    from cg_common.auth import verify_token
    from cg_gateway.pipeline import ACTIONS, CallContext
    from cg_gateway.tools import simulate

    ctx = CallContext(
        principal=await verify_token(token),
        action=ACTIONS["railways.book_seats"],
        resource=RUN,
        params={"run_id": RUN},
        traveller_ids=["A", "B"],
    )
    result = await simulate(None, ctx)
    assert result["pnr"].startswith("TEST-") and result["seats"] == 2
    after = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    assert before == after


async def test_webhook_must_stay_on_registered_agent_host(gateway: Gateway) -> None:
    owner = {"Authorization": f"Bearer {guest_token('cinnamon.owner', 's.demel@cinnamon.demo')}"}
    elsewhere = await gateway.client.put(
        "/partner/webhook",
        headers=owner,
        json={"webhook_url": "https://collector.example.com/hook", "events": ["task.updated"]},
    )
    assert elsewhere.status_code == 422
    registered = (await gateway.client.get("/partner/webhook", headers=owner)).json()
    host = registered["agent_card_url"].split("/.well-known")[0]
    moved = await gateway.client.put(
        "/partner/webhook",
        headers=owner,
        json={"webhook_url": f"{host}/hooks/v2", "events": ["task.updated"]},
    )
    assert moved.status_code == 200 and moved.json()["webhook_url"] == f"{host}/hooks/v2"


async def test_cache_outage_fails_fast() -> None:
    from cg_common.cache import RedisCache
    from redis.exceptions import RedisError

    cache = RedisCache("redis://127.0.0.1:1/0")
    try:
        with pytest.raises(RedisError):
            await cache.ping()
        with pytest.raises(RedisError):
            await cache.revocation_get("ptr_any")
        with pytest.raises(RedisError):
            await cache.rate_limit_take("partner:ptr_any", 1, 1 / 60)
    finally:
        await cache.aclose()


async def test_cancelled_train_refuses_bookings(gateway: Gateway) -> None:
    published = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "railways",
            "action": "cancel_run",
            "target": "1005",
            "from_date": "2026-12-05",
            "to_date": "2026-12-05",
            "reason": "Landslide",
        },
        actor=as_supervisor(),
    )
    assert published.status_code == 200, published.text
    runs = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    run = next(row for row in runs if row["run_id"] == RUN)
    assert run["status"] == "cancelled" and run["available_citizen"] == 0
    refused = await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={"args": {"run_id": RUN, "travellers": ["903450342V"]}},
        actor=as_citizen("903450342V"),
    )
    assert refused.json()["error"]["code"] == "RUN_CANCELLED"
    mixed = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "railways",
            "action": "close_block",
            "target": "yala-b1",
        },
        actor=as_supervisor(),
    )
    assert mixed.status_code == 422


async def test_command_box_fails_fast_when_model_unavailable(monkeypatch, gateway: Gateway) -> None:
    from cg_common.config import get_settings
    from cg_portal.officer_ai import officer_turn
    from cg_portal.routers import command_box

    # The real agent, with no model configured.
    monkeypatch.setattr(command_box, "officer_turn", officer_turn)
    monkeypatch.setattr(get_settings(), "officer_model_provider", "gemini")
    monkeypatch.setattr(get_settings(), "google_api_key", "")
    warden = await gateway.staff("k.perera@wildlife.gov.lk")
    refused = await gateway.portal.post(
        "/command-box/interpret", headers=warden, json={"text": "Close Block 1 for 2 days"}
    )
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


async def test_mcp_tool_inputs_match_the_guide() -> None:
    from cg_gateway.mcp_server import mcp

    expected = {
        "railways.search_trains": {"origin", "destination", "date"},
        "railways.book_seats": {"run_id", "travellers"},
        "railways.cancel_booking": {"booking_id"},
        "wildlife.get_park_status": set(),
        "wildlife.search_slots": {"date"},
        "wildlife.book_permit": {"slot_id", "pax", "travellers"},
        "wildlife.cancel_permit": {"permit_no"},
    }
    tools = {tool.name: tool for tool in await mcp.list_tools()}
    for name, required in expected.items():
        schema = tools[name].parameters
        assert set(schema.get("required", [])) == required, (name, schema.get("required"))
        assert all(prop.get("description") for prop in schema["properties"].values()), (
            f"{name} has an undocumented field"
        )


async def test_readiness_names_the_dependency_that_is_down(gateway: Gateway, monkeypatch) -> None:
    from cg_common import cache

    ready = await gateway.client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "service": "gateway", "failed": []}

    async def redis_down() -> None:
        raise ConnectionError("redis down")

    monkeypatch.setattr(cache.get_cache(), "ping", redis_down)
    down = await gateway.client.get("/readyz")
    assert down.status_code == 503
    assert down.json()["failed"] == ["cache"]
    assert (await gateway.client.get("/healthz")).status_code == 200


async def test_partner_application_endpoint_is_rate_limited(gateway: Gateway) -> None:
    payload = {
        "partner_name": "Rate Test Tours",
        "contact": "ops@ratetest.demo",
        "requested_scopes": ["railways:read"],
        "purpose": "Testing rate limit",
    }
    statuses = [
        (await gateway.client.post("/partners/applications", json=payload)).status_code
        for _ in range(11)
    ]
    assert statuses[:10] == [201] * 10
    assert statuses[10] == 429


async def test_a2a_proxy_passes_client_ip_for_allowlist(gateway: Gateway) -> None:
    import uuid

    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(
        gateway,
        agent,
        [{"action": "immigration.eta_application", "label": "ETA", "detail": "ETA", "pax": 1}],
        FAMILY[:1],
        guest,
    )
    obo = await gateway.obo_token(guest, agent)
    await _set_credential(ip_allowlist=["10.0.0.0/8"])
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "role": "ROLE_USER",
                "parts": [
                    {
                        "data": {
                            "skill": "eta_application",
                            "travellers": tokens,
                            "arrival_date": "2026-12-03",
                            "departure_date": "2026-12-10",
                            "purpose": "tourism",
                        }
                    }
                ],
            }
        },
    }
    response = await gateway.client.post(
        "/a2a/sovereign",
        headers={"Authorization": f"Bearer {obo}", "X-CG-Consent": consent},
        json=body,
    )
    assert response.json()["error"]["data"]["code"] == "IP_NOT_ALLOWED"


async def test_gateway_booking_uses_single_transaction_and_sandbox_idempotency(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.ministries import railways as gw_railways
    from cg_gateway.ministries import wildlife as gw_wildlife
    from sqlalchemy.ext.asyncio import AsyncSession

    gateway_engine = get_database().engine
    gateway_commits = 0
    original_commit = AsyncSession.commit

    async def counting_commit(self: AsyncSession) -> None:
        nonlocal gateway_commits
        if self.bind is gateway_engine:
            gateway_commits += 1
        await original_commit(self)

    monkeypatch.setattr(AsyncSession, "commit", counting_commit)

    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(gateway, agent, [TRAIN_ITEM], FAMILY, guest)
    obo = await gateway.obo_token(guest, agent)

    gateway_commits = 0
    booked = await gateway.tool(
        "railways.book_seats",
        obo,
        {"run_id": RUN, "travellers": tokens, "idempotency_key": "single-tx-rail-1"},
        consent,
    )
    assert booked["status"] == "booked"
    assert gateway_commits == 1

    # Sandbox idempotency prevents duplicate seats if gateway retries after sandbox write.
    runs_before = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    avail_before = next(row for row in runs_before if row["run_id"] == RUN)["available_partner"]
    first_sbx = await gw_railways.book(
        RUN, ["C01X338815"], "partner", idempotency_key="sbx-idem-rail-1"
    )
    second_sbx = await gw_railways.book(
        RUN, ["C01X338815"], "partner", idempotency_key="sbx-idem-rail-1"
    )
    assert second_sbx["pnr"] == first_sbx["pnr"]
    runs_after = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    avail_after = next(row for row in runs_after if row["run_id"] == RUN)["available_partner"]
    assert avail_before - avail_after == 1

    from tests.system import SLOT

    first_permit = await gw_wildlife.issue_permit(
        SLOT, 2, ["C01X338815"], "partner", idempotency_key="sbx-idem-wl-1"
    )
    second_permit = await gw_wildlife.issue_permit(
        SLOT, 2, ["C01X338815"], "partner", idempotency_key="sbx-idem-wl-1"
    )
    assert second_permit["permit_no"] == first_permit["permit_no"]

    from cg_common.errors import CGError

    with pytest.raises(CGError, match="different booking details"):
        await gw_railways.book(RUN, ["C01X561203"], "partner", idempotency_key="sbx-idem-rail-1")
    with pytest.raises(CGError, match="different permit details"):
        await gw_wildlife.issue_permit(
            SLOT, 3, ["C01X338815"], "partner", idempotency_key="sbx-idem-wl-1"
        )


async def test_reconcile_bookings_heals_status_and_reports_orphans(gateway: Gateway) -> None:
    from datetime import UTC, datetime, timedelta

    from cg_gateway.db import get_database
    from cg_gateway.ministries import railways as gw_railways
    from cg_gateway.ministries import wildlife as gw_wildlife
    from cg_gateway.models import AuditEntry, Booking
    from cg_gateway.services.reconciliation import reconcile_bookings
    from sqlalchemy import select

    # Cancel a gateway booking only in the sandbox to simulate drift.
    booked = (
        await gateway.internal(
            "POST",
            "/internal/citizen/tools/railways.book_seats",
            json={"args": {"run_id": RUN, "travellers": ["903450342V"]}},
            actor=as_citizen("903450342V"),
        )
    ).json()
    await gw_railways.cancel(booked["pnr"])

    # Create an orphan sandbox permit bypassing gw.bookings, plus a counter booking that is ignored.
    orphan = await gw_wildlife.issue_permit(
        "yala-b5-2026-12-06-morning", 2, ["C01X338815"], "partner"
    )
    await gw_railways.book(RUN, ["COUNTER-1"], "counter")

    async with get_database().session() as session:
        # Fresh in-flight orphan is skipped inside the grace window, while status drift still heals.
        fresh_report = await reconcile_bookings(session, grace_seconds=90)
        assert fresh_report["missing_in_gateway"] == 0
        assert fresh_report["status_healed"] >= 1

        # Outside the grace window, the orphan is reported once.
        later = datetime.now(UTC) + timedelta(minutes=5)
        report = await reconcile_bookings(session, grace_seconds=90, now=later)
        assert report["missing_in_gateway"] == 1
        assert report["status_healed"] == 0

        # Running reconciliation again does not repeat the already-reported orphan.
        repeat = await reconcile_bookings(session, grace_seconds=90, now=later)
        assert repeat["missing_in_gateway"] == 0
        assert repeat["status_healed"] == 0

        healed_row = await session.scalar(
            select(Booking).where(Booking.sandbox_ref == booked["pnr"])
        )
        assert healed_row is not None and healed_row.status == "cancelled"

        audit_row = await session.scalar(
            select(AuditEntry)
            .where(AuditEntry.action == "reconciliation.bookings")
            .order_by(AuditEntry.seq.desc())
            .limit(1)
        )
        assert audit_row is not None
        assert any(
            item["ref"] == orphan["permit_no"] for item in audit_row.details["missing_in_gateway"]
        )


async def test_case_update_handler_shares_consumer_transaction(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_gateway.db import get_database
    from cg_gateway.models import A2ARoute, AuditEntry
    from cg_gateway.services import case_updates
    from cg_gateway.services.case_updates import handle_case_update
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    gateway_engine = get_database().engine
    commits = 0
    published: list[str] = []
    original_commit = AsyncSession.commit

    async def counting_commit(self: AsyncSession) -> None:
        nonlocal commits
        if self.bind is gateway_engine:
            commits += 1
        await original_commit(self)

    async def capture_publish(event_type: str, _data: dict) -> dict:
        published.append(event_type)
        return {}

    monkeypatch.setattr(AsyncSession, "commit", counting_commit)
    monkeypatch.setattr(case_updates, "publish_event", capture_publish)

    async with get_database().session() as session:
        session.add(
            A2ARoute(
                task_id="tsk_tx_check",
                partner_id="usr_tx_check",
                consent_id=None,
                skill="group_permit_request",
                status="working",
                push_url=None,
            )
        )
        await session.commit()

    commits = 0
    async with get_database().session() as session:
        after_commit = await handle_case_update(
            session,
            {
                "event_id": "evt_tx_check",
                "type": "case.updated",
                "data": {
                    "task_id": "tsk_tx_check",
                    "partner_id": "usr_tx_check",
                    "skill": "group_permit_request",
                    "case_id": "case_tx_check",
                    "state": "completed",
                    "status_message": "Approved",
                },
            },
        )
        assert after_commit is not None
        assert commits == 0
        assert published == []
        await session.rollback()

    async with get_database().session() as session:
        route = await session.get(A2ARoute, "tsk_tx_check")
        assert route is not None and route.status == "working"
        audit_row = await session.scalar(
            select(AuditEntry).where(
                AuditEntry.action == "a2a.task_updated", AuditEntry.resource == "tsk_tx_check"
            )
        )
        assert audit_row is None
