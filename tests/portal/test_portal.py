from datetime import timedelta

from tests.system import RUN, SLOT, TODAY, Gateway, as_citizen, close_block

WARDEN = "k.perera@wildlife.gov.lk"
OFFICER = "r.jayasinghe@immigration.gov.lk"
SUPERVISOR = "n.wickramasinghe@railway.gov.lk"
ADMIN = "a.rajapaksha@ceylongate.gov.lk"
WILDLIFE_ADMIN = "m.fernando@wildlife.gov.lk"
AUDITOR = "d.silva@ceylongate.gov.lk"


async def test_me_and_menus_follow_role(gateway: Gateway) -> None:
    me = (await gateway.portal.get("/me", headers=await gateway.staff(WARDEN))).json()
    assert me["kind"] == "staff" and me["staff"]["role"] == "warden"
    assert "command_box" in me["tools"] and "park_ops" in me["tools"]
    assert "my_activity" in me["tools"]
    assert "partners" not in me["tools"]
    assert {grant["permission"] for grant in me["permissions"]} == {
        "assist_citizen",
        "publish_field_update",
        "decide_case",
        "read_audit",
    }
    citizen = (await gateway.portal.get("/me", headers=await gateway.citizen())).json()
    assert citizen == {**citizen, "kind": "citizen", "name": "Nimal Perera"}


async def test_routes_refuse_roles_without_permission(gateway: Gateway) -> None:
    officer = await gateway.staff(OFFICER)
    refused = await gateway.portal.post(
        "/command-box/interpret", headers=officer, json={"text": "Close Block 1"}
    )
    assert refused.json()["error"]["code"] == "FORBIDDEN"
    warden = await gateway.staff(WARDEN)
    assert (await gateway.portal.get("/admin/partners", headers=warden)).status_code == 403
    unknown = await gateway.staff("someone@example.com")
    assert (await gateway.portal.get("/tasks", headers=unknown)).status_code == 403


async def test_department_admin_only_sees_own_department(gateway: Gateway) -> None:
    rows = (
        await gateway.portal.get("/admin/staff", headers=await gateway.staff(WILDLIFE_ADMIN))
    ).json()
    assert {row["department_id"] for row in rows} == {"wildlife"}
    refused = await gateway.portal.post(
        "/admin/staff",
        headers=await gateway.staff(WILDLIFE_ADMIN),
        json={
            "name": "New Officer",
            "email": "new@immigration.gov.lk",
            "office_id": "off_imm_kandy",
            "role": "immigration_officer",
        },
    )
    assert refused.json()["error"]["code"] == "FORBIDDEN"


async def test_two_person_rule_and_effective_date(gateway: Gateway) -> None:
    admin = await gateway.staff(ADMIN)
    own = await gateway.portal.post(
        "/admin/policies/changes",
        headers=admin,
        json={
            "key": "consent.lifetime_minutes",
            "new_value": 20,
            "effective_from": (TODAY + timedelta(days=400)).isoformat(),
            "reason": "Shorter consents",
        },
    )
    assert own.status_code == 201
    self_approval = await gateway.portal.post(
        f"/admin/policies/changes/{own.json()['id']}/approve", headers=admin
    )
    assert self_approval.json()["error"]["code"] == "SELF_APPROVAL"
    wildlife_admin = await gateway.staff(WILDLIFE_ADMIN)
    cannot = await gateway.portal.post(
        "/admin/policies/changes/pch_stay_length/approve", headers=wildlife_admin
    )
    assert cannot.status_code == 403

    approved = await gateway.portal.post(
        "/admin/policies/changes/pch_stay_length/approve", headers=admin
    )
    assert approved.json()["status"] == "approved" and approved.json()["applied"] is False
    assert (await gateway.sovereign.get("/internal/rules")).json()["R6_STAY_LENGTH.max_days"] == 30

    from cg_portal.db import get_database
    from cg_portal.policies import apply_due_changes

    async with get_database().session() as session:
        applied = await apply_due_changes(session, today=TODAY + timedelta(days=7))
    assert applied == ["pch_stay_length"]
    assert (await gateway.sovereign.get("/internal/rules")).json()["R6_STAY_LENGTH.max_days"] == 60


async def test_command_box_interprets_then_publishes_on_confirm(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    draft = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=warden,
            json={"text": "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open."},
        )
    ).json()
    assert [change["action"] for change in draft["changes"]] == ["close_block", "no_change"]
    assert draft["status"] == "draft" and draft["source"] == "model"
    status = (await gateway.portal.get("/command-box/park-status", headers=warden)).json()
    assert all(block["closed_to"] is None for block in status)

    published = (
        await gateway.portal.post(f"/command-box/{draft['id']}/confirm", headers=warden, json={})
    ).json()
    assert published["status"] == "confirmed"
    status = (await gateway.portal.get("/command-box/park-status", headers=warden)).json()
    block_one = next(block for block in status if block["block_id"] == "yala-b1")
    assert block_one["status"] == "closed" and block_one["reason"] == "Flooding"
    tasks = (await gateway.portal.get("/tasks", headers=warden)).json()
    assert any(task["type"] == "closure_review" for task in tasks)


async def test_unclear_command_is_not_understood(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    draft = (
        await gateway.portal.post(
            "/command-box/interpret", headers=warden, json={"text": "Elephants near the gate"}
        )
    ).json()
    assert draft["changes"] == [] and draft["message"].startswith("I could not understand")


async def test_capacity_suggestion_and_split(gateway: Gateway) -> None:
    await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={
            "args": {"run_id": RUN, "travellers": ["198845601234", "C2", "C3", "C4", "C5", "C6"]}
        },
        actor=as_citizen("198845601234"),
    )
    from cg_portal.db import get_database
    from cg_portal.demand import scan

    async with get_database().session() as session:
        created = await scan(session, today=TODAY)
    assert created
    supervisor = await gateway.staff(SUPERVISOR)
    suggestions = (
        await gateway.portal.get("/supervisor/suggestions?status=open", headers=supervisor)
    ).json()
    target = next(item for item in suggestions if item["target"] == RUN)
    assert target["evidence"]["seats_for_citizens"] == 18
    approved = (
        await gateway.portal.post(
            f"/supervisor/suggestions/{target['id']}/approve", headers=supervisor
        )
    ).json()
    assert approved["run"]["capacity"] == 180
    assert approved["run"]["citizen_quota"] == 54


async def test_concurrent_scans_add_each_suggestion_once(gateway: Gateway, monkeypatch) -> None:
    import asyncio

    from cg_portal import demand
    from cg_portal.db import get_database
    from cg_portal.demand import scan

    explain = demand.generate_structured

    async def slow_explain(*args, **kwargs):
        await asyncio.sleep(0.05)  # a real model takes seconds, so scans overlap
        return await explain(*args, **kwargs)

    monkeypatch.setattr(demand, "generate_structured", slow_explain)

    await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={
            "args": {"run_id": RUN, "travellers": ["198845601234", "C2", "C3", "C4", "C5", "C6"]}
        },
        actor=as_citizen("198845601234"),
    )

    async def one_scan() -> list[str]:
        async with get_database().session() as session:
            return await scan(session, today=TODAY)

    first, second = await asyncio.gather(one_scan(), one_scan())
    supervisor = await gateway.staff(SUPERVISOR)
    suggestions = (
        await gateway.portal.get("/supervisor/suggestions?status=open", headers=supervisor)
    ).json()
    assert len(first) + len(second) == len(suggestions) > 0
    assert len({item["target"] for item in suggestions}) == len(suggestions)


async def test_scan_suggests_without_a_model_and_explains_later(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_portal import demand
    from cg_portal.db import get_database

    working_model = demand.generate_structured

    async def no_model(*_args, **_kwargs):
        return None

    await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={
            "args": {"run_id": RUN, "travellers": ["198845601234", "C2", "C3", "C4", "C5", "C6"]}
        },
        actor=as_citizen("198845601234"),
    )
    monkeypatch.setattr(demand, "generate_structured", no_model)
    async with get_database().session() as session:
        created = await demand.scan(session, today=TODAY)
    supervisor = await gateway.staff(SUPERVISOR)
    listed = "/supervisor/suggestions?status=open"
    suggestions = (await gateway.portal.get(listed, headers=supervisor)).json()
    assert created and all(item["ai_text"] == "" for item in suggestions)

    monkeypatch.setattr(demand, "generate_structured", working_model)
    async with get_database().session() as session:
        assert sorted(await demand.fill_missing_explanations(session)) == sorted(created)
    suggestions = (await gateway.portal.get(listed, headers=supervisor)).json()
    assert all(item["ai_text"] for item in suggestions)


async def test_partner_onboarding_from_admin(gateway: Gateway) -> None:
    admin = await gateway.staff(ADMIN)
    applications = (await gateway.portal.get("/admin/applications", headers=admin)).json()
    cinnamon = next(item for item in applications if item["partner_name"] == "Cinnamon Life")
    assert cinnamon["ai_summary"]["source"] == "model"
    approved = await gateway.portal.post(
        f"/admin/applications/{cinnamon['id']}/approve",
        headers=admin,
        json={"scopes": ["railways:read", "wildlife:read"], "rate_limit_per_min": 60},
    )
    assert approved.json()["status"] == "approved"
    partners = (await gateway.portal.get("/admin/partners", headers=admin)).json()
    assert next(row for row in partners if row["id"] == "ptr_cinnamon")["status"] == "active"


async def test_citizen_account_and_data_log(gateway: Gateway) -> None:
    citizen = await gateway.citizen()
    blocks = await gateway.portal.get("/citizen/park-status", headers=citizen)
    assert blocks.status_code == 200 and len(blocks.json()) == 5
    await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": "yala-b5-2026-12-06-morning", "pax": 4}},
        actor=as_citizen("903450342V"),
    )
    bookings = (await gateway.portal.get("/citizen/bookings", headers=citizen)).json()
    assert bookings[0]["service"] == "wildlife" and bookings[0]["channel"] == "citizen"
    log = (await gateway.portal.get("/citizen/data-log", headers=citizen)).json()["entries"]
    assert log[0]["what"] == "Issued a safari permit"
    assert log[0]["department"] == "wildlife"
    assert all(entry["action"] != "wildlife.search_slots" for entry in log)
    first = (await gateway.portal.get("/citizen/data-log?limit=1", headers=citizen)).json()
    assert len(first["entries"]) == 1
    if len(log) > 1:
        older = (
            await gateway.portal.get(
                f"/citizen/data-log?limit=1&before={first['next_before']}", headers=citizen
            )
        ).json()
        assert older["entries"][0]["seq"] < first["entries"][0]["seq"]
    by_business = (
        await gateway.portal.get("/citizen/data-log?actor=business", headers=citizen)
    ).json()
    assert all(entry["actor_kind"] == "business" for entry in by_business["entries"])
    assert (await gateway.portal.get("/citizen/consents", headers=citizen)).json() == []
    reply = (
        await gateway.portal.post("/citizen/turn", headers=citizen, json={"message": "hi"})
    ).json()
    assert "not available" in reply["reply"]


async def test_citizen_refund_reaches_the_warden(gateway: Gateway) -> None:
    citizen = await gateway.citizen()
    await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 2}},
        actor=as_citizen("903450342V"),
    )
    booking = (await gateway.portal.get("/citizen/bookings", headers=citizen)).json()[0]
    await close_block(gateway)
    assert await gateway.deliver_events() > 0
    declined = await gateway.portal.post(
        f"/citizen/bookings/{booking['id']}/decline-alternative", headers=citizen
    )
    assert declined.status_code == 200, declined.text
    requests = (await gateway.portal.get("/citizen/requests", headers=citizen)).json()
    by_kind = {item["kind"]: item for item in requests}
    opened = by_kind["refund"]
    assert opened["ref"] == declined.json()["refund_id"]
    # Asking for the refund on the bookings page settles the closure the assistant prepared.
    assert by_kind["park_closure"]["state"] == "resolved"
    assert opened["waiting_on"] == "officer" and opened["unread"] is False

    warden = await gateway.staff(WARDEN)
    pending = (await gateway.portal.get("/workbench/refunds", headers=warden)).json()
    refund = next(row for row in pending if row["permit_no"] == booking["sandbox_ref"])
    approved = await gateway.portal.post(
        "/workbench/refunds/approve", headers=warden, json={"refund_ids": [refund["refund_id"]]}
    )
    assert approved.json()[0]["status"] == "approved"
    entry = (await gateway.internal("GET", "/internal/audit?limit=1")).json()[0]
    assert entry["action"] == "wildlife.refund.approved"
    assert entry["actor_id"] == "stf_perera"

    # The citizen hears about it without asking: the request, an email, and the unread mark.
    assert await gateway.deliver_events() > 0
    decided = next(
        item
        for item in (await gateway.portal.get("/citizen/requests", headers=citizen)).json()
        if item["kind"] == "refund"
    )
    assert decided["state"] == "approved" and decided["waiting_on"] == "none"
    assert decided["unread"] is True and decided["closed_at"] is not None
    emails = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert any(email["event_type"] == "refund.decided" for email in emails)
    read = await gateway.portal.post("/citizen/requests/read", headers=citizen)
    assert read.status_code == 204
    seen = (await gateway.portal.get("/citizen/requests", headers=citizen)).json()
    assert all(item["unread"] is False for item in seen)


async def test_auditor_sees_metrics_and_chain(gateway: Gateway) -> None:
    auditor = await gateway.staff(AUDITOR)
    verify = (await gateway.portal.get("/auditor/verify", headers=auditor)).json()
    assert verify["ok"]
    metrics = (await gateway.portal.get("/auditor/metrics", headers=auditor)).json()
    assert "revenue_lkr" in metrics and "cases" in metrics
    warden = await gateway.staff(WARDEN)
    assert (await gateway.portal.get("/auditor/consents", headers=warden)).json() == []


async def test_railways_command_box_train_status_and_load_filters(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    supervisor = await gateway.staff(SUPERVISOR)

    wildlife_draft = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=warden,
            json={"text": "Close Yala Block 1 for 1 day due to flooding"},
        )
    ).json()
    await gateway.portal.post(
        f"/command-box/{wildlife_draft['id']}/confirm", headers=warden, json={}
    )

    draft = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=supervisor,
            json={"text": "Cancel Podi Menike for 2 days due to track repairs"},
        )
    ).json()
    assert len(draft["changes"]) == 1
    assert draft["changes"][0]["service"] == "railways"
    assert draft["changes"][0]["target"] == "1005"
    assert draft["changes"][0]["action"] == "cancel_run"

    confirmed = (
        await gateway.portal.post(
            f"/command-box/{draft['id']}/confirm", headers=supervisor, json={}
        )
    ).json()
    assert confirmed["status"] == "confirmed"

    statuses = (await gateway.portal.get("/command-box/train-status", headers=supervisor)).json()
    assert len(statuses) == 5
    podi = next(item for item in statuses if item["train_no"] == "1005")
    assert podi["status"] == "cancelled" and len(podi["cancelled_dates"]) >= 2

    rail_history = (await gateway.portal.get("/command-box/history", headers=supervisor)).json()
    assert all(
        all(change["service"] == "railways" for change in entry["changes"])
        for entry in rail_history
    )

    restore = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=supervisor,
            json={"text": "Restore Podi Menike for 2 days"},
        )
    ).json()
    await gateway.portal.post(f"/command-box/{restore['id']}/confirm", headers=supervisor, json={})
    statuses = (await gateway.portal.get("/command-box/train-status", headers=supervisor)).json()
    assert next(item for item in statuses if item["train_no"] == "1005")["status"] == "running"

    load = (
        await gateway.portal.get(
            "/supervisor/load?train_no=1015&travel_class=first", headers=supervisor
        )
    ).json()
    assert load["train_no"] == "1015" and load["travel_class"] == "first"
    assert len(load["trains"]) == 5
    assert load["points"] and all("1015-" in point["run_id"] for point in load["points"])


async def test_railways_fleet_carriage_and_booking_management(gateway: Gateway) -> None:
    supervisor = await gateway.staff(SUPERVISOR)
    warden = await gateway.staff(WARDEN)

    assert (await gateway.portal.get("/railways/trains", headers=warden)).status_code == 403
    assert (await gateway.portal.get("/railways/bookings", headers=warden)).status_code == 403

    created = await gateway.portal.post(
        "/railways/trains",
        headers=supervisor,
        json={
            "train_no": "1099",
            "name": "Kandy Flyer",
            "origin": "Kandy",
            "destination": "Ella",
            "depart_time": "09:15",
            "arrive_time": "15:30",
            "classes": ["first", "second"],
        },
    )
    assert created.status_code == 201 and created.json()["train_no"] == "1099"

    fleet = (await gateway.portal.get("/railways/trains", headers=supervisor)).json()
    assert any(item["train_no"] == "1099" and item["name"] == "Kandy Flyer" for item in fleet)

    updated = await gateway.portal.patch(
        "/railways/trains/1099",
        headers=supervisor,
        json={"name": "Kandy Express", "depart_time": "09:30"},
    )
    assert updated.status_code == 200 and updated.json()["name"] == "Kandy Express"

    load = (
        await gateway.portal.get(
            "/supervisor/load?train_no=1099&travel_class=first", headers=supervisor
        )
    ).json()
    assert len(load["points"]) == 14
    first_run_id = load["points"][0]["run_id"]
    before_capacity = load["points"][0]["capacity"]

    added = await gateway.portal.post(
        f"/railways/runs/{first_run_id}/carriages", headers=supervisor, json={"seats": 60}
    )
    assert added.status_code == 200
    assert added.json()["capacity"] == before_capacity + 60

    first_run_date = load["points"][0]["date"]
    await gateway.portal.post(
        "/railways/trains/1099/status",
        headers=supervisor,
        json={
            "status": "cancelled",
            "date_from": first_run_date,
            "date_to": first_run_date,
            "reason": "Inspection",
        },
    )
    fleet_after = (await gateway.portal.get("/railways/trains", headers=supervisor)).json()
    assert next(item for item in fleet_after if item["train_no"] == "1099")["status"] == "cancelled"
    await gateway.portal.post(
        "/railways/trains/1099/status",
        headers=supervisor,
        json={"status": "running", "date_from": first_run_date, "date_to": first_run_date},
    )

    booked = (
        await gateway.internal(
            "POST",
            "/internal/citizen/tools/railways.book_seats",
            json={"args": {"run_id": RUN, "travellers": ["903450342V"]}},
            actor=as_citizen("903450342V"),
        )
    ).json()
    bookings = (
        await gateway.portal.get(f"/railways/bookings?pnr={booked['pnr']}", headers=supervisor)
    ).json()
    assert len(bookings) == 1
    assert bookings[0]["pnr"] == booked["pnr"] and bookings[0]["status"] == "booked"
    assert "traveller_ids" not in bookings[0]

    # The citizen's booking is theirs to cancel; the station cancels only counter sales.
    refused = await gateway.portal.post(
        f"/railways/bookings/{booked['pnr']}/cancel", headers=supervisor
    )
    assert refused.status_code == 403
    after_refusal = (
        await gateway.portal.get(f"/railways/bookings?pnr={booked['pnr']}", headers=supervisor)
    ).json()
    assert after_refusal[0]["status"] == "booked"


async def test_railways_counter_checkin_summary_and_ai_command_box(gateway: Gateway) -> None:
    supervisor = await gateway.staff(SUPERVISOR)

    counter = await gateway.portal.post(
        "/railways/bookings",
        headers=supervisor,
        json={"run_id": RUN, "seats": 2, "passenger_ref": "KANDY-DESK"},
    )
    assert counter.status_code == 201
    pnr = counter.json()["pnr"]
    assert counter.json()["fare_lkr"] == 3000

    checked = await gateway.portal.post(f"/railways/bookings/{pnr}/check-in", headers=supervisor)
    assert checked.status_code == 200 and checked.json()["status"] == "checked_in"

    delay_draft = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=supervisor,
            json={"text": "Delay Udarata Menike by 45 minutes due to signal fault"},
        )
    ).json()
    assert delay_draft["changes"][0]["action"] == "delay_run"
    assert delay_draft["changes"][0]["target"] == "1015"
    assert delay_draft["changes"][0]["delay_minutes"] == 45
    await gateway.portal.post(
        f"/command-box/{delay_draft['id']}/confirm", headers=supervisor, json={}
    )

    fare_draft = (
        await gateway.portal.post(
            "/command-box/interpret",
            headers=supervisor,
            json={"text": "Set Podi Menike first class fare to 3500"},
        )
    ).json()
    assert fare_draft["changes"][0]["action"] == "update_fare"
    assert fare_draft["changes"][0]["fare_lkr"] == 3500
    await gateway.portal.post(
        f"/command-box/{fare_draft['id']}/confirm", headers=supervisor, json={}
    )

    fleet = (await gateway.portal.get("/railways/trains", headers=supervisor)).json()
    assert next(t for t in fleet if t["train_no"] == "1005")["fares_lkr"]["first"] == 3500
    assert next(t for t in fleet if t["train_no"] == "1015")["status"] == "delayed"

    summary = (await gateway.portal.get("/railways/summary", headers=supervisor)).json()
    assert summary["bookings_checked_in"] >= 1 and summary["fare_revenue_lkr"] >= 3000


async def test_warden_park_slots_endpoint_and_role_guard(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    supervisor = await gateway.staff(SUPERVISOR)

    slots_resp = await gateway.portal.get("/command-box/park-slots?date=2026-12-06", headers=warden)
    assert slots_resp.status_code == 200, slots_resp.text
    slots = slots_resp.json()
    assert len(slots) == 10
    assert all(slot["date"] == "2026-12-06" for slot in slots)
    assert any(slot["block_id"] == "yala-b5" and slot["session"] == "morning" for slot in slots)

    forbidden = await gateway.portal.get(
        "/command-box/park-slots?date=2026-12-06", headers=supervisor
    )
    assert forbidden.status_code == 403


async def test_manual_block_update_without_ai_and_office_rbac(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    supervisor = await gateway.staff(SUPERVISOR)

    forbidden = await gateway.portal.post(
        "/command-box/blocks/yala-b2/status",
        headers=supervisor,
        json={"status": "closed", "reason": "Flooding"},
    )
    assert forbidden.status_code == 403

    closed = await gateway.portal.post(
        "/command-box/blocks/yala-b2/status",
        headers=warden,
        json={
            "status": "closed",
            "from_date": "2026-11-26",
            "to_date": "2026-11-28",
            "reason": "Track maintenance",
        },
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["block"]["status"] == "closed"
    assert closed.json()["block"]["reason"] == "Track maintenance"

    reopened = await gateway.portal.post(
        "/command-box/blocks/yala-b2/status",
        headers=warden,
        json={"status": "open"},
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["block"]["status"] == "open"

    history = (await gateway.portal.get("/command-box/history", headers=warden)).json()
    assert any(entry["source"] == "manual" and "Block 2" in entry["raw_text"] for entry in history)
