import asyncio
import json
import math
import os
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from cg_common.internal import IDENTITY_HEADER, TOKEN_HEADER, Actor, sign_actor
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from httpx import AsyncClient

CINNAMON = ("cl_cinnamon_concierge_01", "cinnamon-dev-secret")
CITIZEN_NIC = "903450342V"
GUEST_EMAIL = "anna@example.de"


@dataclass
class Clients:
    gateway: AsyncClient
    portal: AsyncClient
    sovereign: AsyncClient
    hotel: AsyncClient
    internal_token: str
    mcp_url: str
    mcp_client_factory: Any = None


@dataclass
class StepResult:
    number: int
    title: str
    detail: str


@dataclass
class Scenario:
    clients: Clients
    today: date
    results: list[StepResult] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)

    @property
    def internal(self) -> dict[str, str]:
        return {TOKEN_HEADER: self.clients.internal_token}

    def as_citizen(self, nic: str) -> dict[str, str]:
        """Stands in for the portal acting for a signed-in citizen."""
        return {**self.internal, IDENTITY_HEADER: sign_actor(Actor(kind="citizen", id=nic))}

    async def web_token(self, email: str) -> str:
        response = await self.clients.portal.post("/auth/demo-login", json={"email": email})
        response.raise_for_status()
        return str(response.json()["access_token"])

    async def staff(self, email: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {await self.web_token(email)}"}

    async def citizen(self) -> dict[str, str]:
        response = await self.clients.portal.post("/auth/demo-login", json={"nic": CITIZEN_NIC})
        response.raise_for_status()
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    async def partner_token(self, client_id: str, secret: str) -> str:
        response = await self.clients.gateway.post(
            "/local/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": secret,
            },
        )
        response.raise_for_status()
        return response.json()["access_token"]

    async def obo_token(self, guest: str, agent: str) -> str:
        response = await self.clients.gateway.post(
            "/local/oauth2/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                "subject_token": guest,
                "actor_token": agent,
            },
        )
        response.raise_for_status()
        return response.json()["access_token"]

    async def mcp(
        self, tool: str, args: dict[str, Any], token: str, consent: str | None = None
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {token}"}
        if consent:
            headers["X-CG-Consent"] = consent
        kwargs: dict[str, Any] = {"headers": headers}
        if self.clients.mcp_client_factory is not None:
            kwargs["httpx_client_factory"] = self.clients.mcp_client_factory
        async with Client(StreamableHttpTransport(self.clients.mcp_url, **kwargs)) as client:
            result = await client.call_tool(tool, args, raise_on_error=False)
        if result.is_error:
            text = result.content[0].text if result.content else "{}"
            return json.loads(text)
        return dict(result.structured_content or json.loads(result.content[0].text))

    async def a2a(
        self, body: dict[str, Any], token: str, consent: str | None = None
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {token}", "A2A-Version": "1.0"}
        if consent:
            headers["X-CG-Consent"] = consent
        response = await self.clients.gateway.post("/a2a/sovereign", headers=headers, json=body)
        response.raise_for_status()
        return response.json()

    async def runs(self, day: date) -> list[dict[str, Any]]:
        response = await self.clients.gateway.get(
            "/internal/railways/runs", headers=self.internal, params={"date": day.isoformat()}
        )
        response.raise_for_status()
        return response.json()

    async def run(self, day: date, run_id: str) -> dict[str, Any]:
        return next(row for row in await self.runs(day) if row["run_id"] == run_id)

    async def slot(self, slot_id: str) -> dict[str, Any]:
        block = slot_id.rsplit("-", 4)[0]
        response = await self.clients.gateway.get(
            "/internal/wildlife/slots", headers=self.internal, params={"block": block}
        )
        response.raise_for_status()
        return next(row for row in response.json() if row["slot_id"] == slot_id)

    async def revenue(self) -> dict[str, int]:
        response = await self.clients.gateway.get("/internal/metrics", headers=self.internal)
        response.raise_for_status()
        return response.json()["revenue_by_service"]

    def record(self, number: int, title: str, detail: str) -> None:
        self.results.append(StepResult(number, title, detail))


def _send(data: dict[str, Any], task: dict[str, Any] | None = None) -> dict[str, Any]:
    message: dict[str, Any] = {
        "messageId": str(uuid.uuid4()),
        "role": "ROLE_USER",
        "parts": [{"data": data}],
    }
    if task:
        message["taskId"] = task["id"]
        message["contextId"] = task["contextId"]
    return {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "SendMessage",
        "params": {"message": message},
    }


def _code(result: dict[str, Any]) -> str | None:
    return result.get("error", {}).get("code") or result.get("error", {}).get("data", {}).get(
        "code"
    )


async def step_1_admin_approves(s: Scenario) -> None:
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    scopes = [
        "railways:read",
        "railways:book",
        "wildlife:read",
        "wildlife:book",
        "immigration:eta.submit",
        "wildlife:group.request",
    ]
    response = await s.clients.portal.post(
        "/admin/applications/app_cinnamon/approve",
        headers=admin,
        json={"scopes": scopes, "rate_limit_per_min": 60},
    )
    assert response.json()["status"] == "approved", response.text
    partners = (await s.clients.portal.get("/admin/partners", headers=admin)).json()
    cinnamon = next(row for row in partners if row["id"] == "ptr_cinnamon")
    assert cinnamon["status"] == "active" and set(cinnamon["scopes"]) == set(scopes)
    s.record(1, "Admin approves Cinnamon Life", f"active with {len(scopes)} scopes")


async def step_2_warden_closes_block(s: Scenario) -> None:
    warden = await s.staff("k.perera@wildlife.gov.lk")
    interpreted = await s.clients.portal.post(
        "/command-box/interpret",
        headers=warden,
        json={"text": "Close Yala Block 1 for 10 days due to flooding; keep Block 5 open."},
    )
    if interpreted.status_code == 503:
        # No AI model: the warden closes the block on Park & blocks instead.
        closed = await s.clients.portal.post(
            "/command-box/blocks/yala-b1/status",
            headers=warden,
            json={
                "status": "closed",
                "from_date": s.today.isoformat(),
                "to_date": (s.today + timedelta(days=9)).isoformat(),
                "reason": "Flooding",
            },
        )
        assert closed.status_code == 200, closed.text
        how = "Park & blocks, no AI model"
    else:
        draft = interpreted.json()
        assert draft["changes"][0]["action"] == "close_block", draft
        confirmed = (
            await s.clients.portal.post(
                f"/command-box/{draft['id']}/confirm", headers=warden, json={}
            )
        ).json()
        assert confirmed["status"] == "confirmed"
        how = "Command Box"
    blocks = (await s.clients.portal.get("/command-box/park-status", headers=warden)).json()
    block_one = next(block for block in blocks if block["block_id"] == "yala-b1")
    assert block_one["status"] == "closed"
    assert block_one["closed_to"] == (s.today + timedelta(days=9)).isoformat()
    events = (
        await s.clients.gateway.get(
            "/internal/events", headers=s.internal, params={"type": "state.changed"}
        )
    ).json()
    assert any(event["data"]["target"] == "yala-b1" for event in events), events
    s.record(
        2, "Warden closes Block 1", f"{how}: closed until {block_one['closed_to']}, event sent"
    )


async def step_3_partner_plans(s: Scenario) -> None:
    login = await s.clients.hotel.post(
        "/api/concierge/demo-login",
        json={
            "username": os.environ.get("HOTEL_DEMO_USERNAME", "ceylongate-demo"),
            "password": os.environ.get("HOTEL_DEMO_PASSWORD", "ceylongate-demo"),
        },
    )
    login.raise_for_status()
    guest = {"Authorization": f"Bearer {login.json()['access_token']}"}
    arrival = s.today + timedelta(days=1)
    chat = await s.clients.hotel.post(
        "/api/concierge/chat",
        headers=guest,
        json={
            "message": (
                f"Plan a 5-day trip for 3 people from {arrival.day} {arrival:%B}: the Kandy to "
                "Ella train in first class and a morning Yala safari in Block 1, with ETAs."
            )
        },
    )
    assert chat.status_code == 200, chat.text
    trip = chat.json()
    assert trip["stage"] == "proposed", trip["reply"]
    safaris = [item for item in trip["plan"] if item["source"] == "wildlife"]
    assert safaris and all(item["title"].endswith("Block 5") for item in safaris), safaris
    assert "Block 1 is closed" in (safaris[0]["adapted_note"] or ""), safaris
    reads = [step["name"] for step in trip["tool_trace"]]
    assert reads.index("wildlife.get_park_status") < reads.index("wildlife.search_slots")
    assert "railways.search_trains" in reads
    ella = next(
        item
        for item in trip["plan"]
        if item["source"] == "railways" and item["title"].endswith("Kandy to Ella")
    )
    train_no = ella["title"].split()[1]
    train_day = date.fromisoformat(ella["detail"][:10])
    safari_day = date.fromisoformat(safaris[0]["detail"][:10])
    held = await s.clients.hotel.post(
        f"/api/concierge/sessions/{trip['session_id']}/hold", headers=guest
    )
    assert held.status_code == 200, held.text
    trip = held.json()
    assert trip["stage"] == "awaiting_consent", trip["reply"]
    trains = sum(1 for item in trip["plan"] if item["source"] == "railways")
    s.state.update(
        agent=await s.partner_token(*CINNAMON),
        guest=guest,
        trip=trip["session_id"],
        consent_request=trip["consent"]["request_id"],
        consent_items=trains + len(safaris) + 1,
        trains=trains,
        permits=len(safaris),
        train_day=train_day,
        run=f"{train_no}-{train_day.isoformat()}-first",
        slot=f"yala-b5-{safari_day.isoformat()}-morning",
    )
    s.record(
        3,
        "Partner agent plans the package",
        f"read live state, {len(safaris)} safaris avoid Block 1, train {train_no}, rooms held",
    )


async def step_4_consent(s: Scenario) -> None:
    request_id = s.state["consent_request"]
    on_ceylongate = await s.staff(GUEST_EMAIL)
    hotel_token = await s.clients.gateway.get(
        f"/consents/requests/{request_id}", headers=s.state["guest"]
    )
    assert hotel_token.status_code in (401, 403), "a hotel token must not open the consent page"
    view = (
        await s.clients.gateway.get(f"/consents/requests/{request_id}", headers=on_ceylongate)
    ).json()
    assert len(view["items"]) == s.state["consent_items"] and view["status"] == "pending", view
    approved = await s.clients.gateway.post(
        f"/consents/requests/{request_id}/approve", headers=on_ceylongate
    )
    approved.raise_for_status()
    consent_id = approved.json()["consent_id"]
    log = (await s.clients.gateway.get("/internal/consents", headers=s.internal)).json()
    consent = next(row for row in log if row["id"] == consent_id)
    assert consent["status"] == "in_use" and len(consent["items"]) == s.state["consent_items"]
    s.state["consent"] = consent_id
    s.record(
        4, "Consent requested and approved", f"{consent_id} with {s.state['consent_items']} items"
    )


async def step_5_bookings(s: Scenario) -> None:
    run_before = await s.run(s.state["train_day"], s.state["run"])
    revenue_before = await s.revenue()
    executed = await s.clients.hotel.post(
        f"/api/concierge/sessions/{s.state['trip']}/execute", headers=s.state["guest"]
    )
    assert executed.status_code == 200, executed.text
    # Booking runs in the background so the chat stays free; the trip page polls for it.
    done = executed.json()
    for _ in range(120):
        if done["stage"] != "booking":
            break
        await asyncio.sleep(0.25)
        done = (
            await s.clients.hotel.get(
                f"/api/concierge/sessions/{s.state['trip']}", headers=s.state["guest"]
            )
        ).json()
    assert done["stage"] == "booked", done["messages"][-1]
    sources = {booking["source"] for booking in done["bookings"]}
    assert sources == {"hotel", "railways", "wildlife", "fleet"}, done["bookings"]
    permits = [b["reference"] for b in done["bookings"] if b["source"] == "wildlife"]
    seats = [b["reference"] for b in done["bookings"] if b["source"] == "railways"]
    assert len(permits) == s.state["permits"] and len(seats) == s.state["trains"]
    assert all(permit.startswith("YL-B5-") for permit in permits), permits
    run_after = await s.run(s.state["train_day"], s.state["run"])
    assert run_after["booked_partner"] == run_before["booked_partner"] + 3
    assert run_after["booked_citizen"] == run_before["booked_citizen"]
    revenue = await s.revenue()
    fees = 50 * (len(seats) + len(permits))
    # LKR 50 per booking; the fleet agent's live re-checks add a few LKR 1 reads on top.
    for service, booked in (("railways", len(seats)), ("wildlife", len(permits))):
        paid = revenue.get(service, 0) - revenue_before.get(service, 0)
        assert 50 * booked <= paid < 50 * booked + 50, (service, paid)
    s.state.update(executed=done, task_id=done["tasks"][0]["task_id"])
    s.record(
        5,
        "Trains and permits booked",
        f"{', '.join(seats)} and {', '.join(permits)}, LKR {fees}",
    )


async def step_6_and_7_eta(s: Scenario) -> None:
    task_id = s.state["task_id"]
    assert s.state["executed"]["tasks"][0]["state"] == "working"
    waiting = (
        await s.clients.sovereign.get(
            "/internal/cases", headers=s.internal, params={"state": "awaiting_officer"}
        )
    ).json()
    case = next(row for row in waiting if row["a2a_task_id"] == task_id)
    assert case["travellers"] == 3 and case["flagged"] == 1
    officer = await s.staff("r.jayasinghe@immigration.gov.lk")
    detail = (await s.clients.portal.get(f"/workbench/cases/{case['id']}", headers=officer)).json()
    states = [event["to_state"] for event in detail["timeline"]]
    asked = states.index("input_required")
    assert "working" in states[asked + 1 :], states
    answered_by_partner = any(
        step["name"] == "proof_of_accommodation" for step in s.state["executed"]["tool_trace"]
    )
    assert answered_by_partner
    s.state["case"] = case["id"]
    s.record(6, "ETA submitted", "2 travellers auto-approved, 1 with an officer (R2)")
    s.record(7, "Proof of accommodation", "hotel agent answered input-required, no guest input")


async def step_8_officer(s: Scenario) -> None:
    officer = await s.staff("r.jayasinghe@immigration.gov.lk")
    detail = (
        await s.clients.portal.get(f"/workbench/cases/{s.state['case']}", headers=officer)
    ).json()
    decided = (
        await s.clients.portal.post(
            f"/workbench/cases/{s.state['case']}/decision",
            headers=officer,
            json={"decision": "approve", "note": "Spelling variant of the same name"},
        )
    ).json()
    assert decided["summary"]["state"] == "completed"
    # Without an AI model there is no recommendation, so no decision overrides it
    recommendation = (detail.get("brief") or {}).get("recommendation")
    assert decided["override"] == (recommendation not in (None, "approve"))
    status = (
        await s.clients.hotel.get(
            f"/api/concierge/sessions/{s.state['trip']}/status", headers=s.state["guest"]
        )
    ).json()
    travellers = status["tasks"][0]["travellers"]
    assert len(travellers) == 3
    assert all(item["status"] == "approved" and item["verified"] for item in travellers)
    assert (await s.revenue()).get("immigration") == 50
    s.record(
        8, "Officer approves", f"hotel verified 3 signed outcomes, override={decided['override']}"
    )


async def step_9_citizen(s: Scenario) -> None:
    run_id = s.state["run"].replace("-first", "-second")
    run_before = await s.run(s.state["train_day"], run_id)
    slot_before = await s.slot(s.state["slot"])
    group = [CITIZEN_NIC, f"{CITIZEN_NIC}-G1", f"{CITIZEN_NIC}-G2", f"{CITIZEN_NIC}-G3"]
    train = await s.clients.gateway.post(
        "/internal/citizen/tools/railways.book_seats",
        headers=s.as_citizen(CITIZEN_NIC),
        json={"args": {"run_id": run_id, "travellers": group}},
    )
    closed_slot = s.state["slot"].replace("yala-b5", "yala-b1")
    refused = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.book_permit",
        headers=s.as_citizen(CITIZEN_NIC),
        json={"args": {"slot_id": closed_slot, "pax": 4}},
    )
    permit = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.book_permit",
        headers=s.as_citizen(CITIZEN_NIC),
        json={"args": {"slot_id": s.state["slot"], "pax": 4}},
    )
    assert train.json()["fee_lkr"] == 0, train.text
    assert refused.json()["error"]["code"] == "BLOCK_CLOSED"
    assert permit.json()["fee_lkr"] == 0 and permit.json()["permit_no"].startswith("YL-B5-")
    run_after = await s.run(s.state["train_day"], run_id)
    slot_after = await s.slot(s.state["slot"])
    for before, after, units in ((run_before, run_after, 4), (slot_before, slot_after, 1)):
        assert after["booked_citizen"] == before["booked_citizen"] + units
        assert after["booked_partner"] == before["booked_partner"]
        assert after["booked_citizen"] <= after["citizen_quota"]
    s.record(9, "Citizen books the same train and park", "citizen quota used, Block 5, LKR 0")


async def step_10_capacity(s: Scenario) -> None:
    supervisor = await s.staff("n.wickramasinghe@railway.gov.lk")
    target_day = s.today + timedelta(days=4)
    run_id = f"1005-{target_day.isoformat()}-second"
    batch = 0
    while True:
        runs = (
            await s.clients.gateway.get(
                "/internal/railways/runs",
                headers=s.internal,
                params={"date": target_day.isoformat()},
            )
        ).json()
        run = next(row for row in runs if row["run_id"] == run_id)
        if run["load_factor"] >= 0.85:
            break
        batch += 1
        group = [f"SC{batch:02d}{index:02d}" for index in range(min(12, run["available_citizen"]))]
        await s.clients.gateway.post(
            "/internal/citizen/tools/railways.book_seats",
            headers=s.as_citizen("198845601234"),
            json={"args": {"run_id": run_id, "travellers": group}},
        )
    await s.clients.portal.post("/supervisor/scan", headers=supervisor)
    open_items = (
        await s.clients.portal.get(
            "/supervisor/suggestions", headers=supervisor, params={"status": "open"}
        )
    ).json()
    suggestion = next(item for item in open_items if item["target"] == run_id)
    approved = (
        await s.clients.portal.post(
            f"/supervisor/suggestions/{suggestion['id']}/approve", headers=supervisor
        )
    ).json()
    assert approved["run"]["capacity"] == run["capacity"] + 60
    assert approved["run"]["citizen_quota"] == run["citizen_quota"] + 18
    s.record(10, "Supervisor approves a carriage", "60 seats: 18 citizens, 42 partners")


async def step_11_revoke(s: Scenario) -> None:
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    agent = await s.partner_token("cl_test_agent", "test-dev-secret")
    await s.clients.portal.post("/admin/partners/ptr_test/revoke", headers=admin)
    result = await s.mcp(
        "railways.search_trains",
        {"origin": "Kandy", "destination": "Ella", "date": s.today.isoformat()},
        agent,
    )
    assert _code(result) == "PARTNER_REVOKED", result
    s.record(11, "Admin revokes a test partner", "next call refused with PARTNER_REVOKED")


async def step_12_audit(s: Scenario) -> None:
    auditor = await s.staff("d.silva@ceylongate.gov.lk")
    report = (await s.clients.portal.get("/auditor/verify", headers=auditor)).json()
    assert report["ok"], report
    s.record(12, "Audit chain verified", f"{report['entries']} entries, intact")


async def step_13_read_only_key(s: Scenario) -> None:
    owner = await s.staff("s.demel@cinnamon.demo")
    created = await s.clients.gateway.post(
        "/partner/credentials",
        headers=owner,
        json={"name": "Front desk lookups", "scopes": ["railways:read"]},
    )
    created.raise_for_status()
    key = created.json()
    token = await s.partner_token(key["credential"]["client_id"], key["client_secret"])
    search = await s.mcp(
        "railways.search_trains",
        {"origin": "Kandy", "destination": "Ella", "date": s.today.isoformat()},
        token,
    )
    booking = await s.mcp(
        "railways.book_seats", {"run_id": s.state["run"], "travellers": ["trv_x"]}, token
    )
    assert "runs" in search and _code(booking) == "SCOPE_MISSING", booking
    s.record(13, "Read-only agent key", "search works, booking refused with SCOPE_MISSING")


async def step_14_group_permit(s: Scenario) -> None:
    organiser = await s.web_token("organiser@example.com")
    # After Anna's trip, so the tour group does not compete with her Block 5 safaris.
    day = s.today + timedelta(days=7)
    created = await s.clients.gateway.post(
        "/consents/requests",
        headers={"Authorization": f"Bearer {s.state['agent']}"},
        json={
            "purpose": "Group safari",
            "items": [
                {
                    "action": "wildlife.group_permit_request",
                    "label": "Request 10 jeeps",
                    "detail": f"Block 5 on {day:%d %b}",
                    "pax": 1,
                    "block_id": "yala-b5",
                    "date": day.isoformat(),
                }
            ],
            "travellers": [{"document_no": "N88213409", "name": "Tour organiser"}],
        },
    )
    created.raise_for_status()
    approved = await s.clients.gateway.post(
        f"/consents/requests/{created.json()['consent_request_id']}/approve",
        headers={"Authorization": f"Bearer {organiser}"},
    )
    consent = approved.json()["consent_id"]
    obo = await s.obo_token(organiser, s.state["agent"])
    submitted = await s.a2a(
        _send(
            {
                "skill": "group_permit_request",
                "block": "yala-b5",
                "date": day.isoformat(),
                "jeeps": 10,
                "preferred_start": "06:00",
                "organiser": created.json()["traveller_tokens"][0]["token"],
            }
        ),
        obo,
        consent,
    )
    task = submitted["result"]["task"]
    warden = await s.staff("k.perera@wildlife.gov.lk")
    inbox = (await s.clients.portal.get("/tasks", headers=warden)).json()
    item = next(row for row in inbox if row["type"] == "group_permit")
    offered = (
        await s.clients.portal.post(
            f"/workbench/cases/{item['id']}/decision",
            headers=warden,
            json={
                "decision": "counter_offer",
                "start_time": "06:30",
                "note": "Spread gate traffic",
            },
        )
    ).json()
    assert offered["summary"]["state"] == "input_required"
    accepted = await s.a2a(_send({"accept": True}, task), obo)
    assert accepted["result"]["task"]["status"]["state"] == "TASK_STATE_COMPLETED", accepted
    permits = accepted["result"]["task"]["artifacts"][-1]["parts"][0]["data"]["permit_nos"]
    assert len(permits) == 10
    metrics = (await s.clients.gateway.get("/internal/metrics", headers=s.internal)).json()
    assert metrics["revenue_by_service"]["wildlife"] >= 200
    s.record(14, "Group permit request", "warden counter-offers 06:30, partner accepts, LKR 200")


async def _propose_quota(s: Scenario, staff: dict[str, str], value: float, day: date) -> dict:
    proposed = await s.clients.portal.post(
        "/admin/policies/changes",
        headers=staff,
        json={
            "key": "citizen_quota.wildlife",
            "new_value": value,
            "effective_from": day.isoformat(),
            "reason": "Citizen requests refused on busy weekends",
        },
    )
    proposed.raise_for_status()
    return proposed.json()


async def step_15_policy(s: Scenario) -> None:
    dept_admin = await s.staff("m.fernando@wildlife.gov.lk")
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    slot_id = f"yala-b2-{(s.today + timedelta(days=3)).isoformat()}-morning"
    before = await s.slot(slot_id)

    change = await _propose_quota(s, dept_admin, 0.35, s.today)
    own = await s.clients.portal.post(
        f"/admin/policies/changes/{change['id']}/approve", headers=dept_admin
    )
    assert own.status_code == 403
    approved = (
        await s.clients.portal.post(
            f"/admin/policies/changes/{change['id']}/approve", headers=admin
        )
    ).json()
    assert approved["status"] == "approved" and approved["applied"], approved
    after = await s.slot(slot_id)
    assert after["citizen_quota"] == math.ceil(after["capacity"] * 0.35) > before["citizen_quota"]

    later = await _propose_quota(s, dept_admin, 0.4, s.today + timedelta(days=30))
    waiting = (
        await s.clients.portal.post(f"/admin/policies/changes/{later['id']}/approve", headers=admin)
    ).json()
    assert waiting["status"] == "approved" and not waiting["applied"]
    gateway_values = (await s.clients.gateway.get("/internal/policies", headers=s.internal)).json()
    assert gateway_values["citizen_quota.wildlife"] == 0.35
    assert (await s.slot(slot_id))["citizen_quota"] == after["citizen_quota"]
    s.record(
        15,
        "Policy change",
        f"Yala quota 35% applied ({after['citizen_quota']} of {after['capacity']}); "
        "40% waits for its date",
    )


async def step_16_service_switch(s: Scenario) -> None:
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    await s.clients.portal.post(
        "/admin/services/wildlife/disable", headers=admin, json={"reason": "Flood emergency"}
    )
    partner = await s.mcp("wildlife.get_park_status", {"park": "yala"}, s.state["agent"])
    citizen = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.get_park_status",
        headers=s.as_citizen(CITIZEN_NIC),
        json={"args": {"park": "yala"}},
    )
    assert (
        _code(partner) == "SERVICE_PAUSED" and citizen.json()["error"]["code"] == "SERVICE_PAUSED"
    )
    await s.clients.portal.post(
        "/admin/services/wildlife/enable", headers=admin, json={"reason": "Water receded"}
    )
    restored = await s.mcp("wildlife.get_park_status", {"park": "yala"}, s.state["agent"])
    assert "blocks" in restored
    s.record(16, "Service switch", "SERVICE_PAUSED for partners and citizens, then restored")


async def step_17_data_log(s: Scenario) -> None:
    citizen = await s.citizen()
    log = (await s.clients.portal.get("/citizen/data-log", headers=citizen)).json()["entries"]
    actions = {entry["what"] for entry in log}
    assert "Booked train seats" in actions
    assert "Issued a safari permit" in actions
    assert (await s.clients.portal.get("/citizen/consents", headers=citizen)).json() == []
    s.record(17, "Citizen data log", f"{len(log)} entries, no partner consents")


STEPS: list[Callable[[Scenario], Awaitable[None]]] = [
    step_1_admin_approves,
    step_2_warden_closes_block,
    step_3_partner_plans,
    step_4_consent,
    step_5_bookings,
    step_6_and_7_eta,
    step_8_officer,
    step_9_citizen,
    step_10_capacity,
    step_11_revoke,
    step_12_audit,
    step_13_read_only_key,
    step_14_group_permit,
    step_15_policy,
    step_16_service_switch,
    step_17_data_log,
]


async def run_scenario(clients: Clients, today: date) -> list[StepResult]:
    scenario = Scenario(clients=clients, today=today)
    for step in STEPS:
        await step(scenario)
    return scenario.results
