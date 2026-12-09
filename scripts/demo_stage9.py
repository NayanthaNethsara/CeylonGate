"""Stage 9 end-to-end demo scenario covering background workflows, timers, and notifications."""

import asyncio
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from cg_common.cache import set_cache
from cg_common.config import get_settings
from cg_common.internal import IDENTITY_HEADER, Actor, sign_actor
from cg_portal.db import get_database as portal_database
from cg_portal.models import utcnow
from cg_portal.timers import run_timers
from httpx import ASGITransport, AsyncClient

NIC = "903450342V"
HILL = ("cl_hillcountry_agent", "hillcountry-dev-secret")
WARDEN_ID = "stf_warden"
OFFICER_EMAIL = "r.jayasinghe@immigration.gov.lk"
OFFICER_ID = "stf_jayasinghe"

FAMILY = [
    {"document_no": "C01X338815", "name": "Anna Müller"},
    {"document_no": "C01X561203", "name": "Jonas Müller"},
    {"document_no": "C01X449271", "name": "Lena Müller"},
]
ETA_ITEM = {
    "action": "immigration.eta_application",
    "label": "Apply for travel authorisation (ETA)",
    "detail": "Anna, Jonas and Lena Müller",
    "pax": 3,
}
ACCOMMODATION = {
    "property_name": "Cinnamon Life Colombo",
    "booking_ref": "CL-1",
    "check_in": "2026-12-03",
    "check_out": "2026-12-05",
    "guest_count": 3,
}


@dataclass(frozen=True)
class DemoStep:
    number: int
    title: str
    detail: str


def _send_a2a(message: dict[str, Any], task_id: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", **message}
    if task_id:
        body["taskId"] = task_id
    return {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": body}}


def _as_citizen(nic: str) -> Actor:
    return Actor(kind="citizen", id=nic)


def _as_officer(staff_id: str) -> Actor:
    return Actor(kind="officer", id=staff_id, role="demo")


def _as_yala_warden(staff_id: str) -> Actor:
    """Only the office that runs a park may change its blocks."""
    return Actor(
        kind="officer", id=staff_id, role="warden", department="wildlife", office="off_yala"
    )


def _acting_as(actor: Actor) -> dict[str, str]:
    return {IDENTITY_HEADER: sign_actor(actor)}


async def _find_request(
    gateway: Any, citizen: dict[str, str], kind: str, *, ref: str | None = None
) -> dict[str, Any]:
    rows = (await gateway.portal.get("/citizen/requests", headers=citizen)).json()
    for row in rows:
        if row["kind"] == kind and (ref is None or row["ref"] == ref):
            return row
    raise AssertionError(f"Expected citizen request {kind} (ref={ref}), found {rows}")


async def run_demo_stage9(gateway: Any, *, base_date: date | None = None) -> list[DemoStep]:
    """Run all four judge-facing async demo flows and verify their outcomes."""
    day = ((base_date or date(2026, 11, 26)) + timedelta(days=10)).isoformat()
    slot_id = f"yala-b5-{day}-morning"
    citizen = await gateway.citizen(NIC)
    steps: list[DemoStep] = []

    # 1. Closure -> SMS -> one tap
    booked = await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": slot_id, "pax": 2}},
        actor=_as_citizen(NIC),
    )
    assert booked.status_code == 200, booked.text
    closed = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "wildlife",
            "action": "close_block",
            "target": "yala-b5",
            "from_date": day,
            "to_date": day,
            "reason": "Flooded track",
        },
        actor=_as_yala_warden("stf_perera"),
    )
    assert closed.status_code == 200, closed.text
    assert await gateway.deliver_events() > 0

    sent = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    closure_channels = {
        item["channel"] for item in sent if item["event_type"] == "booking.disrupted"
    }
    assert closure_channels == {"email", "sms"}

    closure = await _find_request(gateway, citizen, "park_closure")
    assert closure["chat_id"]
    chat = (
        await gateway.portal.get(f"/citizen/sessions/{closure['chat_id']}", headers=citizen)
    ).json()
    tools = {item["tool"]: item for item in chat["pending"]}
    assert set(tools) == {"wildlife.reschedule_permit", "wildlife.refund"}

    moved = await gateway.portal.post(
        f"/citizen/sessions/{closure['chat_id']}/pending/"
        f"{tools['wildlife.reschedule_permit']['id']}/confirm",
        headers=citizen,
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "rescheduled"
    closure_after = await _find_request(gateway, citizen, "park_closure")
    assert closure_after["state"] == "resolved"
    steps.append(
        DemoStep(
            1,
            "Park closure -> SMS -> one tap",
            f"SMS+email sent; permit moved to {moved.json().get('slot_id', 'open block')} in 1 tap",
        )
    )

    # 2. Counter-offer -> accept
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": day, "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    task_id = created.json()["task_id"]
    cases = (
        await gateway.sovereign.get(
            "/internal/cases?state=awaiting_officer&skill=group_permit_request"
        )
    ).json()
    case_one = next(item for item in cases if item["a2a_task_id"] == task_id)
    counter = await gateway.sovereign.post(
        f"/internal/cases/{case_one['id']}/decision",
        json={"decision": "counter_offer", "start_time": "07:30", "note": "Congestion"},
        headers=_acting_as(_as_officer(WARDEN_ID)),
    )
    assert counter.status_code == 200, counter.text
    assert await gateway.deliver_events() > 0

    permit_req = await _find_request(gateway, citizen, "group_permit", ref=task_id)
    assert permit_req["chat_id"]
    offer_chat = (
        await gateway.portal.get(f"/citizen/sessions/{permit_req['chat_id']}", headers=citizen)
    ).json()
    offer_choices = {item["summary"].split()[0]: item for item in offer_chat["pending"]}
    assert set(offer_choices) == {"Accept", "Decline"}
    accepted = await gateway.portal.post(
        f"/citizen/sessions/{permit_req['chat_id']}/pending/{offer_choices['Accept']['id']}/confirm",
        headers=citizen,
    )
    assert accepted.status_code == 200, accepted.text
    permit_after = await _find_request(gateway, citizen, "group_permit", ref=task_id)
    assert permit_after["state"] == "completed" and permit_after["waiting_on"] == "none"
    steps.append(
        DemoStep(
            2,
            "Counter-offer -> accept",
            f"Warden offered 07:30 on {case_one['id']}; citizen accepted in 1 tap",
        )
    )

    # 3. Officer question Friday -> answer Monday
    agent_token = await gateway.partner_token(*HILL)
    from cg_common.auth import issue_local_token

    guest = issue_local_token(
        "anna.mueller",
        email="anna@example.de",
        name="Anna Müller",
        azp=get_settings().wso2_ceylongate_client_id,
        email_verified=True,
    )
    consent_req = await gateway.client.post(
        "/consents/requests",
        headers={"Authorization": f"Bearer {agent_token}"},
        json={"purpose": "Family trip", "items": [ETA_ITEM], "travellers": FAMILY},
    )
    assert consent_req.status_code == 201, consent_req.text
    consent_body = consent_req.json()
    approved = await gateway.client.post(
        f"/consents/requests/{consent_body['consent_request_id']}/approve",
        headers={"Authorization": f"Bearer {guest}"},
    )
    assert approved.status_code == 200, approved.text
    consent_id = approved.json()["consent_id"]
    tokens = [item["token"] for item in consent_body["traveller_tokens"]]
    partner_headers = {
        "Authorization": f"Bearer {await gateway.obo_token(guest, agent_token)}",
        "X-CG-Consent": consent_id,
    }
    eta_sent = await gateway.client.post(
        "/a2a/sovereign",
        headers=partner_headers,
        json=_send_a2a(
            {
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
                ]
            }
        ),
    )
    assert eta_sent.status_code == 200, eta_sent.text
    eta_task = eta_sent.json()["result"]["task"]
    await gateway.client.post(
        "/a2a/sovereign",
        headers=partner_headers,
        json=_send_a2a(
            {"parts": [{"data": ACCOMMODATION}], "contextId": eta_task["contextId"]},
            eta_task["id"],
        ),
    )
    eta_cases = (
        await gateway.sovereign.get("/internal/cases?state=awaiting_officer&skill=eta_application")
    ).json()
    eta_case_id = eta_cases[0]["id"]
    asked = await gateway.sovereign.post(
        f"/internal/cases/{eta_case_id}/request-info",
        json={"question": "Please send the return flight number."},
        headers=_acting_as(_as_officer(OFFICER_ID)),
    )
    assert asked.status_code == 200, asked.text
    assert await gateway.deliver_events() > 0

    officer_headers = await gateway.staff(OFFICER_EMAIL)
    await gateway.portal.post("/me/notifications/read", headers=officer_headers)

    await gateway.client.post(
        "/a2a/sovereign",
        headers=partner_headers,
        json=_send_a2a(
            {"parts": [{"data": {"flight": "UL 554"}}], "contextId": eta_task["contextId"]},
            eta_task["id"],
        ),
    )
    assert await gateway.deliver_events() > 0
    officer_inbox = (await gateway.portal.get("/me/notifications", headers=officer_headers)).json()
    unread_answers = [
        item for item in officer_inbox if item["unread"] and item["kind"] == "answered"
    ]
    assert unread_answers and unread_answers[0]["case_id"] == eta_case_id
    steps.append(
        DemoStep(
            3,
            "Officer question Friday -> answer Monday",
            f"Partner reply routed back to {OFFICER_ID} inbox for case {eta_case_id}",
        )
    )

    # 4. Reminder -> expiry (+ warden note)
    created_two = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b2", "date": day, "jeeps": 2, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert created_two.status_code == 200, created_two.text
    task_two_id = created_two.json()["task_id"]
    cases_two = (
        await gateway.sovereign.get(
            "/internal/cases?state=awaiting_officer&skill=group_permit_request"
        )
    ).json()
    case_two = next(item for item in cases_two if item["a2a_task_id"] == task_two_id)
    counter_two = await gateway.sovereign.post(
        f"/internal/cases/{case_two['id']}/decision",
        json={"decision": "counter_offer", "start_time": "08:00", "note": "Morning quota full"},
        headers=_acting_as(_as_officer(WARDEN_ID)),
    )
    assert counter_two.status_code == 200, counter_two.text
    assert await gateway.deliver_events() > 0

    base_now = utcnow()
    async with portal_database().session() as session:
        reminded = await run_timers(session, base_now + timedelta(days=4))
        assert reminded["reminded"] == 1
    assert await gateway.deliver_events() > 0

    async with portal_database().session() as session:
        expired = await run_timers(session, base_now + timedelta(days=8))
        assert expired["expired"] == 1
    assert await gateway.deliver_events() > 0

    expired_req = await _find_request(gateway, citizen, "group_permit", ref=task_two_id)
    assert expired_req["state"] == "expired" and expired_req["waiting_on"] == "none"
    case_detail = (await gateway.sovereign.get(f"/internal/cases/{case_two['id']}")).json()
    assert case_detail["summary"]["state"] == "rejected"
    assert any(
        entry["note"] == "Citizen did not answer, request closed."
        for entry in case_detail["timeline"]
    )
    steps.append(
        DemoStep(
            4,
            "Reminder -> expiry (+ warden note)",
            f"Reminder sent day 4, expired day 8; {case_two['id']} noted for warden",
        )
    )
    return steps


async def _run_cli() -> int:
    import os

    from cg_gateway import db as gateway_db
    from cg_gateway.main import app as gateway_app
    from cg_gateway.ministries.client import use_transport
    from cg_gateway.models import SCHEMA as GATEWAY_SCHEMA
    from cg_gateway.models import Base as GatewayBase
    from cg_gateway.seed import reset_and_seed as seed_gateway
    from cg_gateway.services.a2a_routing import use_sovereign_transport
    from cg_portal import clients as portal_clients
    from cg_portal import clock as portal_clock
    from cg_portal import db as portal_db
    from cg_portal.main import app as portal_app
    from cg_portal.models import SCHEMA as PORTAL_SCHEMA
    from cg_portal.models import Base as PortalBase
    from cg_portal.seed import reset_and_seed as seed_portal
    from cg_sandboxes import common as sandbox_common
    from cg_sandboxes import db as sandbox_db
    from cg_sandboxes.main import app as sandbox_app
    from cg_sandboxes.models import SCHEMA as SANDBOX_SCHEMA
    from cg_sandboxes.models import Base as SandboxBase
    from cg_sandboxes.seed import reset_and_seed as seed_sandbox
    from cg_sovereign import a2a_app as sovereign_a2a
    from cg_sovereign import clients as sovereign_clients
    from cg_sovereign import db as sovereign_db
    from cg_sovereign.main import app as sovereign_app
    from cg_sovereign.models import SCHEMA as SOVEREIGN_SCHEMA
    from cg_sovereign.models import Base as SovereignBase

    from tests.pg_test_db import (
        TEST_CACHE_URL,
        TEST_DATABASE_URL,
        ensure_test_database,
        flush_test_redis,
        reset_schemas,
    )
    from tests.system import Gateway

    os.environ["AUTH_PROVIDER"] = "local"
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ["CACHE_URL"] = TEST_CACHE_URL
    os.environ["INTERNAL_TOKEN_PORTAL"] = "test-portal-token"
    os.environ["INTERNAL_TOKEN_GATEWAY"] = "test-gateway-token"
    os.environ["INTERNAL_TOKEN_SOVEREIGN"] = "test-sovereign-token"
    os.environ["PII_HASH_KEY"] = os.environ.get("PII_HASH_KEY") or "demo-pii-key"
    os.environ["LOCAL_JWT_SECRET"] = (
        os.environ.get("LOCAL_JWT_SECRET") or "demo-local-jwt-secret-0123456789abcdef"
    )
    os.environ["WSO2_STAFF_CLIENT_ID"] = ""
    os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""
    get_settings.cache_clear()
    await ensure_test_database()
    redis_cache = await flush_test_redis()
    set_cache(redis_cache)

    today = date(2026, 11, 26)
    fixed_now = datetime.combine(today, time(9, 0), tzinfo=sandbox_common.COLOMBO)
    sandbox_common.now_colombo = lambda: fixed_now  # type: ignore[assignment]
    portal_clock.today = lambda: today  # type: ignore[assignment]

    databases = (gateway_db, sandbox_db, sovereign_db, portal_db)
    for module in databases:
        module.get_database.cache_clear()
    sovereign_a2a.task_store.cache_clear()
    await reset_schemas(sandbox_db.get_database(), (SANDBOX_SCHEMA,))
    await reset_schemas(gateway_db.get_database(), (GATEWAY_SCHEMA,))
    await reset_schemas(sovereign_db.get_database(), (SOVEREIGN_SCHEMA,))
    await reset_schemas(portal_db.get_database(), (PORTAL_SCHEMA,))
    await sandbox_db.get_database().create_all(SandboxBase)
    await gateway_db.get_database().create_all(GatewayBase)
    await sovereign_db.get_database().create_all(SovereignBase)
    await portal_db.get_database().create_all(PortalBase)

    async with portal_db.get_database().session() as session:
        await seed_portal(session, today=today)
    async with sandbox_db.get_database().session() as session:
        await seed_sandbox(session, today=today)
    async with gateway_db.get_database().session() as session:
        await seed_gateway(session)

    use_transport(ASGITransport(app=sandbox_app))
    use_sovereign_transport(ASGITransport(app=sovereign_app))
    sovereign_clients.use_transport(ASGITransport(app=gateway_app))
    portal_clients.use_transport("gateway", ASGITransport(app=gateway_app))
    portal_clients.use_transport("sovereign", ASGITransport(app=sovereign_app))

    try:
        async with (
            AsyncClient(transport=ASGITransport(app=gateway_app), base_url="http://gw") as client,
            AsyncClient(
                transport=ASGITransport(app=sovereign_app),
                base_url="http://sov",
                headers={"X-Internal-Token": "test-portal-token"},
            ) as sovereign,
            AsyncClient(
                transport=ASGITransport(app=portal_app), base_url="http://portal"
            ) as portal,
        ):
            gw = Gateway(client, sovereign, portal)
            steps = await run_demo_stage9(gw, base_date=today)
            impact = (await portal.get("/impact")).json()
    finally:
        use_transport(None)
        use_sovereign_transport(None)
        sovereign_clients.use_transport(None)
        portal_clients.use_transport("gateway", None)
        portal_clients.use_transport("sovereign", None)
        for module in databases:
            await module.get_database().dispose()
            module.get_database.cache_clear()
        await redis_cache.aclose()
        set_cache(None)
        sovereign_a2a.task_store.cache_clear()
        get_settings.cache_clear()

    for step in steps:
        print(f"{step.number}. {step.title}: {step.detail}")
    print(f"\nImpact summary: {impact['office_trips_avoided']}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_run_cli()))
