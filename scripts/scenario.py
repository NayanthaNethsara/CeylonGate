import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from cg_common.auth import issue_local_token
from cg_common.signing import verify_claims
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from httpx import AsyncClient

CINNAMON = ("cl_cinnamon_concierge_01", "cinnamon-dev-secret")
HILL = ("cl_hillcountry_agent", "hillcountry-dev-secret")
CITIZEN_NIC = "903450342V"
FAMILY = [
    {"document_no": "C01X338815", "name": "Anna Müller"},
    {"document_no": "C01X561203", "name": "Jonas Müller"},
    {"document_no": "C01X449271", "name": "Lena Müller"},
]
ACCOMMODATION = {
    "property_name": "Cinnamon Life Colombo",
    "booking_ref": "CL-20419",
    "guest_count": 3,
}


@dataclass
class Clients:
    gateway: AsyncClient
    portal: AsyncClient
    sovereign: AsyncClient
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
        return {"X-Internal-Token": self.clients.internal_token}

    async def staff(self, email: str) -> dict[str, str]:
        response = await self.clients.portal.post("/auth/demo-login", json={"email": email})
        response.raise_for_status()
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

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
    draft = (
        await s.clients.portal.post(
            "/command-box/interpret",
            headers=warden,
            json={"text": "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open."},
        )
    ).json()
    assert draft["changes"][0]["action"] == "close_block", draft
    confirmed = (
        await s.clients.portal.post(f"/command-box/{draft['id']}/confirm", headers=warden, json={})
    ).json()
    assert confirmed["status"] == "confirmed"
    blocks = (await s.clients.portal.get("/command-box/park-status", headers=warden)).json()
    block_one = next(block for block in blocks if block["block_id"] == "yala-b1")
    assert block_one["status"] == "closed"
    assert block_one["closed_to"] == (s.today + timedelta(days=2)).isoformat()
    s.record(2, "Warden closes Block 1", f"closed until {block_one['closed_to']}")


async def step_3_partner_plans(s: Scenario) -> None:
    agent = await s.partner_token(*CINNAMON)
    safari_day = s.today + timedelta(days=2)
    status = await s.mcp(
        "wildlife.get_park_status", {"park": "yala", "date": safari_day.isoformat()}, agent
    )
    closed = {block["block_id"] for block in status["blocks"] if block["status"] == "closed"}
    slots = await s.mcp("wildlife.search_slots", {"date": safari_day.isoformat(), "pax": 3}, agent)
    choice = next(
        slot
        for slot in slots["slots"]
        if slot["session"] == "morning"
        and slot["block_id"] not in closed
        and slot["available_for_you"] > 0
        and slot["block_id"] == "yala-b5"
    )
    train_day = s.today + timedelta(days=1)
    trains = await s.mcp(
        "railways.search_trains",
        {
            "origin": "Kandy",
            "destination": "Ella",
            "date": train_day.isoformat(),
            "pax": 3,
            "travel_class": "first",
        },
        agent,
    )
    run = next(run for run in trains["runs"] if run["train_no"] == "1005")
    assert "yala-b1" in closed and choice["block_id"] == "yala-b5"
    s.state.update(agent=agent, slot=choice["slot_id"], run=run["run_id"], train_day=train_day)
    s.record(3, "Partner agent plans the package", f"avoids Block 1, picks {choice['slot_id']}")


async def step_4_consent(s: Scenario) -> None:
    guest = issue_local_token("anna.mueller", email="anna@example.de", name="Anna Müller")
    items = [
        {
            "action": "railways.book_seats",
            "label": "Book 3 train seats",
            "detail": f"Kandy to Ella, {s.state['train_day']:%a %d %b}, 08:45, first class",
            "pax": 3,
            "run_id": s.state["run"],
        },
        {
            "action": "wildlife.book_permit",
            "label": "Book a Yala safari permit",
            "detail": "Block 5, morning, 3 people",
            "pax": 3,
            "slot_id": s.state["slot"],
        },
        {
            "action": "immigration.eta_application",
            "label": "Apply for travel authorisation (ETA)",
            "detail": "Anna, Jonas and Lena Müller",
            "pax": 3,
        },
    ]
    created = await s.clients.gateway.post(
        "/consents/requests",
        headers={"Authorization": f"Bearer {s.state['agent']}"},
        json={"purpose": "5-day Sri Lanka trip", "items": items, "travellers": FAMILY},
    )
    created.raise_for_status()
    request = created.json()
    approved = await s.clients.gateway.post(
        f"/consents/requests/{request['consent_request_id']}/approve",
        headers={"Authorization": f"Bearer {guest}"},
    )
    approved.raise_for_status()
    consent_id = approved.json()["consent_id"]
    log = (await s.clients.gateway.get("/internal/consents", headers=s.internal)).json()
    consent = next(row for row in log if row["id"] == consent_id)
    assert consent["status"] == "in_use" and len(consent["items"]) == 3
    s.state.update(
        guest=guest,
        consent=consent_id,
        tokens=[item["token"] for item in request["traveller_tokens"]],
        obo=await s.obo_token(guest, s.state["agent"]),
    )
    s.record(4, "Consent requested and approved", f"{consent_id} with 3 items, 30 min")


async def step_5_bookings(s: Scenario) -> None:
    before = (
        await s.clients.gateway.get(
            "/internal/railways/runs",
            headers=s.internal,
            params={"date": s.state["train_day"].isoformat()},
        )
    ).json()
    run_before = next(run for run in before if run["run_id"] == s.state["run"])
    seats = await s.mcp(
        "railways.book_seats",
        {
            "run_id": s.state["run"],
            "travellers": s.state["tokens"],
            "idempotency_key": "trip-train-1",
        },
        s.state["obo"],
        s.state["consent"],
    )
    permit = await s.mcp(
        "wildlife.book_permit",
        {
            "slot_id": s.state["slot"],
            "pax": 3,
            "travellers": s.state["tokens"],
            "idempotency_key": "trip-safari-1",
        },
        s.state["obo"],
        s.state["consent"],
    )
    assert seats["seats"] == 3 and seats["fee_lkr"] == 50, seats
    assert permit["permit_no"].startswith("YL-B5-") and permit["fee_lkr"] == 50, permit
    after = (
        await s.clients.gateway.get(
            "/internal/railways/runs",
            headers=s.internal,
            params={"date": s.state["train_day"].isoformat()},
        )
    ).json()
    run_after = next(run for run in after if run["run_id"] == s.state["run"])
    assert run_after["booked_citizen"] == run_before["booked_citizen"]
    s.record(5, "Train and permit booked", f"{seats['pnr']} and {permit['permit_no']}, LKR 100")


async def step_6_and_7_eta(s: Scenario) -> None:
    arrival = s.today + timedelta(days=1)
    submitted = await s.a2a(
        _send(
            {
                "skill": "eta_application",
                "travellers": s.state["tokens"],
                "arrival_date": arrival.isoformat(),
                "departure_date": (arrival + timedelta(days=7)).isoformat(),
                "purpose": "tourism",
            }
        ),
        s.state["obo"],
        s.state["consent"],
    )
    task = submitted["result"]["task"]
    assert task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED", submitted
    answer = {
        **ACCOMMODATION,
        "check_in": arrival.isoformat(),
        "check_out": (arrival + timedelta(days=2)).isoformat(),
    }
    answered = await s.a2a(_send(answer, task), s.state["obo"])
    working = answered["result"]["task"]
    assert working["status"]["state"] == "TASK_STATE_WORKING"
    waiting = (
        await s.clients.sovereign.get(
            "/internal/cases", headers=s.internal, params={"state": "awaiting_officer"}
        )
    ).json()
    case = next(row for row in waiting if row["a2a_task_id"] == task["id"])
    assert case["travellers"] == 3 and case["flagged"] == 1
    s.state.update(task=task, case=case["id"])
    s.record(6, "ETA submitted", "2 travellers auto-approved, 1 with an officer (R2)")
    s.record(7, "Proof of accommodation", "input-required answered by the partner agent")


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
    assert decided["override"] == (detail["brief"]["recommendation"] != "approve")
    final = await s.a2a(
        {
            "jsonrpc": "2.0",
            "id": "get",
            "method": "GetTask",
            "params": {"id": s.state["task"]["id"]},
        },
        s.state["obo"],
    )
    outcome = final["result"]["artifacts"][-1]["parts"][0]["data"]
    claims = [verify_claims(item["outcome_jws"]) for item in outcome["travellers"]]
    assert all(claim["status"] == "approved" for claim in claims)
    metrics = (await s.clients.gateway.get("/internal/metrics", headers=s.internal)).json()
    assert metrics["revenue_by_service"].get("immigration") == 50
    s.record(
        8, "Officer approves", f"signed outcomes verify, override={decided['override']}, LKR 50"
    )


async def step_9_citizen(s: Scenario) -> None:
    run_id = s.state["run"].replace("-first", "-second")
    train = await s.clients.gateway.post(
        "/internal/citizen/tools/railways.book_seats",
        headers=s.internal,
        json={
            "nic": CITIZEN_NIC,
            "args": {
                "run_id": run_id,
                "travellers": [
                    CITIZEN_NIC,
                    f"{CITIZEN_NIC}-G1",
                    f"{CITIZEN_NIC}-G2",
                    f"{CITIZEN_NIC}-G3",
                ],
            },
        },
    )
    closed_slot = s.state["slot"].replace("yala-b5", "yala-b1")
    refused = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.book_permit",
        headers=s.internal,
        json={"nic": CITIZEN_NIC, "args": {"slot_id": closed_slot, "pax": 4}},
    )
    permit = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.book_permit",
        headers=s.internal,
        json={"nic": CITIZEN_NIC, "args": {"slot_id": s.state["slot"], "pax": 4}},
    )
    assert train.json()["fee_lkr"] == 0, train.text
    assert refused.json()["error"]["code"] == "BLOCK_CLOSED"
    assert permit.json()["fee_lkr"] == 0 and permit.json()["permit_no"].startswith("YL-B5-")
    s.record(9, "Citizen books the same train and park", "citizen quota, Block 5, LKR 0")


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
            headers=s.internal,
            json={"nic": "198845601234", "args": {"run_id": run_id, "travellers": group}},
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
    owner = issue_local_token("cinnamon.owner", email="s.demel@cinnamon.demo", name="S. de Mel")
    created = await s.clients.gateway.post(
        "/partner/credentials",
        headers={"Authorization": f"Bearer {owner}"},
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
    guest = issue_local_token(
        "tour.organiser", email="organiser@example.com", name="Tour organiser"
    )
    day = s.today + timedelta(days=5)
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
        headers={"Authorization": f"Bearer {guest}"},
    )
    consent = approved.json()["consent_id"]
    obo = await s.obo_token(guest, s.state["agent"])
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


async def step_15_policy(s: Scenario) -> None:
    dept_admin = await s.staff("m.fernando@wildlife.gov.lk")
    proposed = await s.clients.portal.post(
        "/admin/policies/changes",
        headers=dept_admin,
        json={
            "key": "fee.wildlife.group_permit_request",
            "new_value": 250,
            "effective_from": (s.today + timedelta(days=30)).isoformat(),
            "reason": "Cover warden time for large groups",
        },
    )
    proposed.raise_for_status()
    change = proposed.json()
    own = await s.clients.portal.post(
        f"/admin/policies/changes/{change['id']}/approve", headers=dept_admin
    )
    assert own.status_code == 403
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    approved = (
        await s.clients.portal.post(
            f"/admin/policies/changes/{change['id']}/approve", headers=admin
        )
    ).json()
    assert approved["status"] == "approved" and not approved["applied"]
    gateway_values = (await s.clients.gateway.get("/internal/policies", headers=s.internal)).json()
    assert gateway_values["fee.wildlife.group_permit_request"] == 200
    s.state["policy_change"] = change["id"]
    s.record(15, "Policy change", "proposer cannot approve; approved value waits for its date")


async def step_16_service_switch(s: Scenario) -> None:
    admin = await s.staff("a.rajapaksha@ceylongate.gov.lk")
    await s.clients.portal.post(
        "/admin/services/wildlife/disable", headers=admin, json={"reason": "Flood emergency"}
    )
    partner = await s.mcp("wildlife.get_park_status", {"park": "yala"}, s.state["agent"])
    citizen = await s.clients.gateway.post(
        "/internal/citizen/tools/wildlife.get_park_status",
        headers=s.internal,
        json={"nic": CITIZEN_NIC, "args": {"park": "yala"}},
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
    log = (await s.clients.portal.get("/citizen/data-log", headers=citizen)).json()
    actions = {entry["what"] for entry in log}
    assert "Railways booked train seats for you" in actions
    assert "Wildlife issued your safari permit" in actions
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
