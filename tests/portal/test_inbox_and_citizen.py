import time

from tests.system import RUN, Gateway


async def test_done_task_leaves_inbox_and_is_audited(gateway: Gateway) -> None:
    admin = await gateway.staff("a.rajapaksha@ceylongate.gov.lk")
    inbox = (await gateway.portal.get("/tasks", headers=admin)).json()
    assert any(item["id"] == "pch_yala_quota" for item in inbox)
    remaining = await gateway.portal.post("/tasks/pch_yala_quota/done", headers=admin)
    assert remaining.status_code == 200
    assert all(item["id"] != "pch_yala_quota" for item in remaining.json())
    assert all(
        item["id"] != "pch_yala_quota"
        for item in (await gateway.portal.get("/tasks", headers=admin)).json()
    )
    again = await gateway.portal.post("/tasks/pch_yala_quota/done", headers=admin)
    assert again.status_code == 404
    audit = (await gateway.internal("GET", "/internal/audit")).json()
    assert any(
        row["action"] == "task.done" and row["resource"] == "pch_yala_quota" for row in audit
    )


async def test_staff_admin_actions_are_audited(gateway: Gateway) -> None:
    admin = await gateway.staff("a.rajapaksha@ceylongate.gov.lk")
    staff = (await gateway.portal.get("/admin/staff", headers=admin)).json()
    target = next(row for row in staff if row["role"] == "warden")
    updated = await gateway.portal.patch(
        f"/admin/staff/{target['id']}", headers=admin, json={"status": "suspended"}
    )
    assert updated.status_code == 200
    audit = (await gateway.internal("GET", "/internal/audit")).json()
    entry = next(row for row in audit if row["action"] == "staff.updated")
    assert entry["resource"] == target["id"] and entry["details"]["role"] == "platform_admin"


async def test_citizen_booking_happens_only_on_confirm(gateway: Gateway) -> None:
    from cg_portal import citizen_agent

    nic = "903450342V"
    conversation = citizen_agent.Conversation(nic=nic, last_seen=time.monotonic())
    pending = citizen_agent.PendingBooking(
        id="pbk_test",
        tool="railways.book_seats",
        args={"run_id": RUN, "travellers": [nic, f"{nic}-G1"]},
        summary="Two seats on the 08:45 to Ella",
    )
    conversation.pending[pending.id] = pending
    citizen_agent._conversations["ses_test"] = conversation
    citizen = await gateway.citizen(nic)
    stranger = await gateway.citizen("198845601234")
    try:
        taken = await gateway.portal.post(
            "/citizen/sessions/ses_test/pending/pbk_test/confirm", headers=stranger
        )
        assert taken.status_code == 404
        before = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
        confirmed = await gateway.portal.post(
            "/citizen/sessions/ses_test/pending/pbk_test/confirm", headers=citizen
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["fee_lkr"] == 0 and confirmed.json()["seats"] == 2
        after = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
        run_before = next(row for row in before if row["run_id"] == RUN)
        run_after = next(row for row in after if row["run_id"] == RUN)
        assert run_after["booked_citizen"] == run_before["booked_citizen"] + 2
        replay = await gateway.portal.post(
            "/citizen/sessions/ses_test/pending/pbk_test/confirm", headers=citizen
        )
        assert replay.status_code == 404
    finally:
        citizen_agent._conversations.pop("ses_test", None)
