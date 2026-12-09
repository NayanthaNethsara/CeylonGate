"""Cross-role end-to-end integration test spanning Citizen and Officer workflows."""

from tests.system import TODAY, Gateway


async def test_citizen_and_officer_end_to_end_workflow(gateway: Gateway) -> None:
    """Exercise trilingual preferences, manual booking, officer disruption, recovery, and A2A."""
    nic = "903450342V"
    citizen_headers = await gateway.citizen(nic)
    warden_headers = await gateway.staff("k.perera@wildlife.gov.lk")
    railways_headers = await gateway.staff("n.wickramasinghe@railway.gov.lk")

    # 1. Persist Sinhala and Tamil UI language preferences in citizen profile.
    for lang in ("si", "ta"):
        patched = await gateway.portal.patch(
            "/citizen/me", json={"preferred_language": lang}, headers=citizen_headers
        )
        assert patched.status_code == 200, patched.text
        assert patched.json()["preferred_language"] == lang

        profile = await gateway.portal.get("/citizen/me", headers=citizen_headers)
        assert profile.status_code == 200, profile.text
        assert profile.json()["preferred_language"] == lang

    # 2. Manual Railways search and booking as citizen.
    trains_res = await gateway.portal.get(
        "/citizen/trains/search",
        params={"origin": "Kandy", "destination": "Ella", "date": "2026-12-05", "pax": 2},
        headers=citizen_headers,
    )
    assert trains_res.status_code == 200, trains_res.text
    runs = trains_res.json()
    available_runs = [run for run in runs if run["available_for_you"] >= 2]
    assert len(available_runs) >= 2
    first_run_id = available_runs[0]["run_id"]
    alt_run_id = available_runs[1]["run_id"]

    train_book_res = await gateway.portal.post(
        "/citizen/trains/book",
        json={"run_id": first_run_id, "people": 2, "companion_nics": ["941112233V"]},
        headers=citizen_headers,
    )
    assert train_book_res.status_code == 200, train_book_res.text
    train_booking = train_book_res.json()
    assert train_booking["pnr"]
    assert train_booking["seats"] == 2

    # Verify railways supervisor sees the platform summary reflect live runs/bookings.
    rail_summary = await gateway.portal.get("/railways/summary", headers=railways_headers)
    assert rail_summary.status_code == 200, rail_summary.text
    assert rail_summary.json()["bookings_total"] >= 1

    # 3. Manual Wildlife slot search and Block 1 booking as citizen.
    slots_res = await gateway.portal.get(
        "/citizen/wildlife/slots",
        params={"park": "yala", "date": "2026-12-06"},
        headers=citizen_headers,
    )
    assert slots_res.status_code == 200, slots_res.text
    slots = slots_res.json()
    b1_slot = next(
        item
        for item in slots
        if item["block_id"] == "yala-b1"
        and item["block_status"] == "open"
        and item["available_for_you"] >= 1
    )
    alt_slot = next(
        item
        for item in slots
        if item["block_id"] != "yala-b1"
        and item["block_status"] == "open"
        and item["available_for_you"] >= 1
    )

    safari_book_res = await gateway.portal.post(
        "/citizen/wildlife/book",
        json={"slot_id": b1_slot["slot_id"], "people": 2, "companion_nics": ["941112233V"]},
        headers=citizen_headers,
    )
    assert safari_book_res.status_code == 200, safari_book_res.text
    safari_booking = safari_book_res.json()
    assert safari_booking["permit_no"]

    # 4. Wildlife warden closes Block 1 -> park status reflects closure & citizen acks alert.
    close_res = await gateway.portal.post(
        "/command-box/blocks/yala-b1/status",
        json={
            "status": "closed",
            "from_date": TODAY.isoformat(),
            "to_date": "2026-12-07",
            "reason": "Heavy rain",
        },
        headers=warden_headers,
    )
    assert close_res.status_code == 200, close_res.text
    close_payload = close_res.json()
    assert close_payload["block"]["status"] == "closed"
    assert close_payload["affected"]["citizen"] >= 1

    park_status_res = await gateway.portal.get("/citizen/park-status", headers=citizen_headers)
    assert park_status_res.status_code == 200, park_status_res.text
    closed_b1 = next(item for item in park_status_res.json() if item["block_id"] == "yala-b1")
    assert closed_b1["status"] == "closed"
    assert closed_b1["reason"] == "Heavy rain"

    alerts_res = await gateway.portal.get("/citizen/alerts", headers=citizen_headers)
    assert alerts_res.status_code == 200, alerts_res.text
    alerts = alerts_res.json()
    assert len(alerts) >= 1
    first_alert_id = alerts[0]["alert_id"]
    ack_res = await gateway.portal.post(
        f"/citizen/alerts/{first_alert_id}/ack", headers=citizen_headers
    )
    assert ack_res.status_code == 200, ack_res.text
    assert ack_res.json()["acknowledged"] is True

    # 5. Citizen reschedules affected safari permit and rebooks train run.
    reschedule_res = await gateway.portal.post(
        f"/citizen/bookings/{safari_booking['booking_id']}/reschedule",
        json={"new_slot_id": alt_slot["slot_id"]},
        headers=citizen_headers,
    )
    assert reschedule_res.status_code == 200, reschedule_res.text
    assert reschedule_res.json()["status"] == "rescheduled"

    rebook_res = await gateway.portal.post(
        f"/citizen/bookings/{train_booking['booking_id']}/rebook",
        json={"new_run_id": alt_run_id},
        headers=citizen_headers,
    )
    assert rebook_res.status_code == 200, rebook_res.text
    assert rebook_res.json()["run_id"] == alt_run_id

    bookings_res = await gateway.portal.get("/citizen/bookings", headers=citizen_headers)
    assert bookings_res.status_code == 200, bookings_res.text
    targets_by_id = {row["id"]: row["target"] for row in bookings_res.json()}
    assert targets_by_id[safari_booking["booking_id"]] == alt_slot["slot_id"]
    assert targets_by_id[train_booking["booking_id"]] == alt_run_id

    # 6. Warden reopens Block 1 and collaborates with Citizen over A2A group safari request.
    reopen_res = await gateway.portal.post(
        "/command-box/blocks/yala-b1/status",
        json={"status": "open"},
        headers=warden_headers,
    )
    assert reopen_res.status_code == 200, reopen_res.text
    assert reopen_res.json()["block"]["status"] == "open"

    group_create_res = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen_headers,
    )
    assert group_create_res.status_code == 200, group_create_res.text
    task_id = group_create_res.json()["task_id"]
    assert group_create_res.json()["state"] == "working"

    cases_res = await gateway.portal.get(
        "/workbench/cases",
        params={"state": "awaiting_officer"},
        headers=warden_headers,
    )
    assert cases_res.status_code == 200, cases_res.text
    awaiting_cases = cases_res.json()
    matching_case = next(case for case in awaiting_cases if case["a2a_task_id"] == task_id)

    decide_res = await gateway.portal.post(
        f"/workbench/cases/{matching_case['id']}/decision",
        json={
            "decision": "counter_offer",
            "start_time": "07:30",
            "note": "Staggered entry to reduce morning congestion",
        },
        headers=warden_headers,
    )
    assert decide_res.status_code == 200, decide_res.text
    assert await gateway.deliver_events() > 0

    group_list_res = await gateway.portal.get(
        "/citizen/wildlife/group-requests", headers=citizen_headers
    )
    assert group_list_res.status_code == 200, group_list_res.text
    updated_task = next(item for item in group_list_res.json() if item["task_id"] == task_id)
    assert updated_task["state"] == "input-required"
    assert updated_task["start_time"] == "07:30"

    accept_res = await gateway.portal.post(
        f"/citizen/wildlife/group-requests/{task_id}/reply",
        json={"accept": True},
        headers=citizen_headers,
    )
    assert accept_res.status_code == 200, accept_res.text
    final_group = accept_res.json()
    assert final_group["state"] == "completed"
    assert final_group["fee_lkr"] == 0
    assert len(final_group["outcome"]["permit_nos"]) == 3

    # 7. Audit transparency data log records every citizen booking, change, and A2A action.
    log_res = await gateway.portal.get("/citizen/data-log", headers=citizen_headers)
    assert log_res.status_code == 200, log_res.text
    logged_actions = {entry["action"] for entry in log_res.json()["entries"]}
    assert {
        "railways.book_seats",
        "railways.rebook_booking",
        "wildlife.book_permit",
        "wildlife.reschedule_permit",
        "wildlife.group_permit_request",
        "a2a.reply",
    } <= logged_actions
