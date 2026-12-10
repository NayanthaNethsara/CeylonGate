from tests.system import RUN, Gateway


async def test_a_decision_stays_until_decided_and_a_reminder_can_be_put_away(
    gateway: Gateway,
) -> None:
    """Marking a decision done would hide it from everyone who could decide it, so only
    reminders can be put away; a decision leaves the list when it is decided."""
    admin = await gateway.staff("a.rajapaksha@ceylongate.gov.lk")
    inbox = (await gateway.portal.get("/tasks", headers=admin)).json()
    approval = next(item for item in inbox if item["id"] == "pch_yala_quota")
    assert approval["dismissible"] is False
    refused = await gateway.portal.post("/tasks/pch_yala_quota/done", headers=admin)
    assert refused.status_code == 409
    assert any(
        item["id"] == "pch_yala_quota"
        for item in (await gateway.portal.get("/tasks", headers=admin)).json()
    )

    sent_back = await gateway.portal.post(
        "/admin/policies/changes/pch_yala_quota/send-back", headers=admin
    )
    assert sent_back.status_code == 200, sent_back.text
    assert all(
        item["id"] != "pch_yala_quota"
        for item in (await gateway.portal.get("/tasks", headers=admin)).json()
    )

    proposer = await gateway.staff("m.fernando@wildlife.gov.lk")
    reminder = next(
        item
        for item in (await gateway.portal.get("/tasks", headers=proposer)).json()
        if item["id"] == "pch_yala_quota"
    )
    assert reminder["type"] == "policy_sent_back" and reminder["dismissible"] is True
    remaining = await gateway.portal.post("/tasks/pch_yala_quota/done", headers=proposer)
    assert remaining.status_code == 200
    assert all(item["id"] != "pch_yala_quota" for item in remaining.json())
    again = await gateway.portal.post("/tasks/pch_yala_quota/done", headers=proposer)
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
    from cg_portal.citizen_ai.persistence import store

    nic = "903450342V"
    session_row, _vault = await store.get_or_create_session(nic, "en", None)
    pending = await store.create_pending_action(
        session_row.id,
        nic,
        "railways.book_seats",
        {"run_id": RUN, "travellers": [nic, f"{nic}-G1"]},
        "Two seats on the 08:45 to Ella",
    )
    confirm_path = f"/citizen/sessions/{session_row.id}/pending/{pending.id}/confirm"
    citizen = await gateway.citizen(nic)
    stranger = await gateway.citizen("198845601234")
    taken = await gateway.portal.post(confirm_path, headers=stranger)
    assert taken.status_code == 404
    before = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    confirmed = await gateway.portal.post(confirm_path, headers=citizen)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["fee_lkr"] == 0 and confirmed.json()["seats"] == 2
    after = (await gateway.internal("GET", "/internal/railways/runs?date=2026-12-05")).json()
    run_before = next(row for row in before if row["run_id"] == RUN)
    run_after = next(row for row in after if row["run_id"] == RUN)
    assert run_after["booked_citizen"] == run_before["booked_citizen"] + 2
    replay = await gateway.portal.post(confirm_path, headers=citizen)
    assert replay.status_code == 404


async def test_citizen_withdraw_all_consents(gateway: Gateway) -> None:
    from datetime import UTC, datetime, timedelta

    from cg_common.ids import user_ref
    from cg_gateway.db import get_database
    from cg_gateway.models import Consent

    nic = "903450342V"
    subject_ref = user_ref(nic)
    now = datetime.now(UTC)
    async with get_database().session() as session:
        session.add_all(
            [
                Consent(
                    id="cns_all_1",
                    request_id="crq_all_1",
                    partner_id="ptr_hillcountry",
                    user_ref=subject_ref,
                    scopes=["railways:book"],
                    purpose="Train trip",
                    limits=[{"label": "Book train seats"}],
                    used={},
                    travellers_enc={},
                    expires_at=now + timedelta(minutes=30),
                ),
                Consent(
                    id="cns_all_2",
                    request_id="crq_all_2",
                    partner_id="ptr_hillcountry",
                    user_ref=subject_ref,
                    scopes=["wildlife:book"],
                    purpose="Safari",
                    limits=[{"label": "Book safari"}],
                    used={},
                    travellers_enc={},
                    expires_at=now + timedelta(minutes=30),
                ),
            ]
        )
        await session.commit()

    citizen = await gateway.citizen(nic)
    revoked = await gateway.portal.post("/citizen/consents/withdraw-all", headers=citizen)
    assert revoked.status_code == 200, revoked.text
    payload = revoked.json()
    assert payload["revoked_count"] == 2
    assert set(payload["consent_ids"]) == {"cns_all_1", "cns_all_2"}

    consents = (await gateway.portal.get("/citizen/consents", headers=citizen)).json()
    assert all(row["status"] == "withdrawn" for row in consents)
    data_log = (await gateway.portal.get("/citizen/data-log", headers=citizen)).json()["entries"]
    assert any(entry["what"] == "You withdrew all business permissions" for entry in data_log)
