import re
from datetime import timedelta

from cg_common.ids import user_ref
from cg_portal.db import get_database as portal_database
from cg_portal.models import AssistedSession, utcnow
from sqlalchemy import select

from tests.system import SLOT, Gateway

NIC = "903450342V"
OWNER = user_ref(NIC)
WARDEN_EMAIL = "k.perera@wildlife.gov.lk"
AUDITOR_EMAIL = "d.silva@ceylongate.gov.lk"


async def test_assisted_sms_otp_flow_audit_receipts_and_blocked_actions(
    gateway: Gateway,
) -> None:
    warden = await gateway.staff(WARDEN_EMAIL)
    citizen = await gateway.citizen(NIC)

    started = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "sms_otp"},
        headers=warden,
    )
    assert started.status_code == 200, started.text
    assist = started.json()
    assert assist["status"] == "pending_otp"
    assert assist["citizen_name"] is None
    assert assist["flagged_for_review"] is False
    assert NIC not in started.text

    req_audits = (
        await gateway.internal("GET", "/internal/audit", params={"on_behalf_of": OWNER})
    ).json()
    assert any(
        row["action"] == "assisted.session_requested" and row["resource"] == assist["id"]
        for row in req_audits
    )

    await gateway.deliver_events()
    notices = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    otp_sms = next(
        item["body"]
        for item in notices
        if item["event_type"] == "assisted.otp" and item["channel"] == "sms"
    )
    match = re.search(r"\b(\d{6})\b", otp_sms)
    assert match is not None
    code = match.group(1)

    wrong = await gateway.portal.post(
        f"/staff/assist/sessions/{assist['id']}/verify",
        json={"code": "000000" if code != "000000" else "111111"},
        headers=warden,
    )
    assert wrong.status_code == 422

    verified = await gateway.portal.post(
        f"/staff/assist/sessions/{assist['id']}/verify",
        json={"code": code},
        headers=warden,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "active"
    assert verified.json()["citizen_name"] == "Nimal Perera"
    assert verified.json()["remaining_seconds"] > 0

    # Prepare a booking proposal inside the citizen's counter chat and confirm via assisted mode.
    from cg_portal.citizen_ai.persistence import store

    chat_row, _vault = await store.get_or_create_session(NIC, "en", None)
    proposal = await store.create_pending_action(
        chat_row.id,
        NIC,
        "wildlife.book_permit",
        {"slot_id": SLOT, "pax": 1, "travellers": [NIC]},
        "Yala morning permit for 1",
    )
    async with portal_database().session() as session:
        row = await session.get(AssistedSession, assist["id"])
        assert row is not None
        row.chat_session_id = chat_row.id
        await session.commit()

    confirmed = await gateway.portal.post(
        f"/staff/assist/sessions/{assist['id']}/pending/{proposal.id}/confirm",
        headers=warden,
    )
    assert confirmed.status_code == 200, confirmed.text
    payload = confirmed.json()
    assert payload["result"]["permit_no"]
    assert payload["receipt"]["officer_name"] == "K. Perera"
    assert payload["receipt"]["reference"] == payload["result"]["permit_no"]

    await gateway.deliver_events()
    notices_after = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    receipt_channels = {
        item["channel"] for item in notices_after if item["event_type"] == "assisted.receipt"
    }
    assert receipt_channels == {"email", "sms"}

    audit_rows = (
        await gateway.internal("GET", "/internal/audit", params={"on_behalf_of": OWNER})
    ).json()
    booking_entry = next(row for row in audit_rows if row["action"] == "wildlife.book_permit")
    assert booking_entry["actor_type"] == "officer"
    assert booking_entry["actor_id"] == "stf_perera"
    assert booking_entry["on_behalf_of"] == OWNER
    assert booking_entry["details"]["assisted_by"] == "stf_perera"

    # Blocked self-service actions in assisted mode:
    assert (
        await gateway.portal.post(f"/staff/assist/sessions/{assist['id']}/consents", headers=warden)
    ).status_code == 403
    assert (
        await gateway.portal.delete(f"/staff/assist/sessions/{assist['id']}/memory", headers=warden)
    ).status_code == 403
    assert (
        await gateway.portal.get(f"/staff/assist/sessions/{assist['id']}/export", headers=warden)
    ).status_code == 403

    consent_proposal = await store.create_pending_action(
        chat_row.id,
        NIC,
        "consent.withdraw",
        {"consent_id": "cns_1"},
        "Withdraw consent",
    )
    blocked_withdraw = await gateway.portal.post(
        f"/staff/assist/sessions/{assist['id']}/pending/{consent_proposal.id}/confirm",
        headers=warden,
    )
    assert blocked_withdraw.status_code == 403

    ended = await gateway.portal.post(f"/staff/assist/sessions/{assist['id']}/end", headers=warden)
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    # The citizen's conversation is not served once the session has ended.
    assert ended.json()["chat"] is None
    reread = await gateway.portal.get(f"/staff/assist/sessions/{assist['id']}", headers=warden)
    assert reread.json()["chat"] is None

    # Days later the block closes: the officer who booked it at the counter hears about it.
    from cg_portal.models import StaffNotification
    from sqlalchemy import select

    from tests.system import close_block

    await close_block(gateway)
    await gateway.deliver_events()
    async with portal_database().session() as session:
        helper = (await session.get(AssistedSession, assist["id"])).staff_id
        notes = (
            await session.scalars(
                select(StaffNotification).where(StaffNotification.kind == "counter_update")
            )
        ).all()
    assert [(note.staff_id, note.title) for note in notes] == [
        (helper, "A safari booked at your counter was hit by a block closure")
    ]


async def test_assisted_in_person_nic_fallback_flags_review_and_enforces_expiry_and_rbac(
    gateway: Gateway,
) -> None:
    warden = await gateway.staff(WARDEN_EMAIL)
    auditor = await gateway.staff(AUDITOR_EMAIL)

    denied_role = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "nic_in_person", "in_person_reason": "No phone"},
        headers=auditor,
    )
    assert denied_role.status_code == 403

    missing_reason = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "nic_in_person", "in_person_reason": "no"},
        headers=warden,
    )
    assert missing_reason.status_code == 422

    started = await gateway.portal.post(
        "/staff/assist/sessions",
        json={
            "nic": NIC,
            "verification_method": "nic_in_person",
            "in_person_reason": "Citizen does not carry a mobile phone",
        },
        headers=warden,
    )
    assert started.status_code == 200, started.text
    assist = started.json()
    assert assist["status"] == "active"
    assert assist["flagged_for_review"] is True

    audit_rows = (
        await gateway.internal("GET", "/internal/audit", params={"on_behalf_of": OWNER})
    ).json()
    started_audit = next(
        row
        for row in audit_rows
        if row["action"] == "assisted.session_started" and row["resource"] == assist["id"]
    )
    assert started_audit["details"]["flagged_for_review"] is True

    reviews = (await gateway.portal.get("/auditor/assisted-reviews", headers=auditor)).json()
    match = next(row for row in reviews if row["id"] == assist["id"])
    assert match["staff_name"] == "K. Perera"
    assert match["in_person_reason"] == "Citizen does not carry a mobile phone"
    assert "citizen_nic_sealed" not in match

    # Force expiry and verify operations are refused.
    async with portal_database().session() as session:
        row = await session.scalar(
            select(AssistedSession).where(AssistedSession.id == assist["id"])
        )
        assert row is not None
        row.expires_at = utcnow() - timedelta(minutes=1)
        await session.commit()

    expired_turn = await gateway.portal.post(
        f"/staff/assist/sessions/{assist['id']}/turn",
        json={"message": "Check trains", "language": "en"},
        headers=warden,
    )
    assert expired_turn.status_code == 403


async def test_assisted_otp_lockout_rate_limit_and_audit_rollback(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_portal.routers import assist as assist_router

    warden = await gateway.staff(WARDEN_EMAIL)

    started = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "sms_otp"},
        headers=warden,
    )
    assert started.status_code == 200
    session_id = started.json()["id"]

    # Attempts 1..4 fail with 422; attempt 5 locks out and expires the session (403).
    for attempt in range(4):
        bad = await gateway.portal.post(
            f"/staff/assist/sessions/{session_id}/verify",
            json={"code": f"00000{attempt}"},
            headers=warden,
        )
        assert bad.status_code == 422

    fifth = await gateway.portal.post(
        f"/staff/assist/sessions/{session_id}/verify",
        json={"code": "000009"},
        headers=warden,
    )
    assert fifth.status_code == 403
    after = (
        await gateway.portal.get(f"/staff/assist/sessions/{session_id}", headers=warden)
    ).json()
    assert after["status"] == "expired"

    # Per-NIC rate limit blocks flooding after 3 starts for the same NIC.
    second = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "sms_otp"},
        headers=warden,
    )
    assert second.status_code == 200
    third = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "sms_otp"},
        headers=warden,
    )
    assert third.status_code == 200
    fourth = await gateway.portal.post(
        "/staff/assist/sessions",
        json={"nic": NIC, "verification_method": "sms_otp"},
        headers=warden,
    )
    assert fourth.status_code == 429

    # Failed gateway audit rolls back activation cleanly on a second citizen NIC.
    from cg_common.errors import CGError

    async def broken_audit(**_kwargs) -> None:
        raise CGError("UPSTREAM_ERROR", "gateway down")

    monkeypatch.setattr(assist_router, "_record_gateway_audit", broken_audit)
    failed_start = await gateway.portal.post(
        "/staff/assist/sessions",
        json={
            "nic": "198845601234",
            "verification_method": "nic_in_person",
            "in_person_reason": "No mobile phone",
        },
        headers=warden,
    )
    assert failed_start.status_code == 502
    async with portal_database().session() as session:
        rows = list(
            await session.scalars(
                select(AssistedSession).where(
                    AssistedSession.citizen_user_ref == user_ref("198845601234")
                )
            )
        )
        assert rows == []


async def test_one_citizen_at_a_time_resumes_after_reload_and_tells_the_citizen(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_portal.routers import assist as assist_router

    warden = await gateway.staff(WARDEN_EMAIL)
    citizen = await gateway.citizen(NIC)
    nothing = await gateway.portal.get("/staff/assist/sessions/current", headers=warden)
    assert nothing.status_code == 200 and nothing.json() is None

    started = (
        await gateway.portal.post(
            "/staff/assist/sessions",
            json={
                "nic": NIC,
                "verification_method": "nic_in_person",
                "in_person_reason": "Phone battery is dead",
            },
            headers=warden,
        )
    ).json()

    # A page reload finds the open session again.
    current = (await gateway.portal.get("/staff/assist/sessions/current", headers=warden)).json()
    assert current["id"] == started["id"] and current["status"] == "active"

    # No second citizen while this one is open.
    second = await gateway.portal.post(
        "/staff/assist/sessions",
        json={
            "nic": "198845601234",
            "verification_method": "nic_in_person",
            "in_person_reason": "No mobile phone",
        },
        headers=warden,
    )
    assert second.status_code == 409
    assert "Nimal Perera" in second.json()["error"]["message"]

    # The citizen hears about a session opened without their SMS code.
    await gateway.deliver_events()
    notices = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert any(item["event_type"] == "assisted.started" for item in notices)

    # The citizen's language comes from what they say, not the officer's screen.
    heard: list[str] = []

    async def fake_turn(_nic, _message, language, session_id, **_kwargs):
        heard.append(language)
        return "ok", session_id or "chat_1", [], []

    monkeypatch.setattr(assist_router, "citizen_turn", fake_turn)
    for message in ("යාල අවසර පත්‍රයක් ඕනේ", "Trains to Ella tomorrow"):
        turn = await gateway.portal.post(
            f"/staff/assist/sessions/{started['id']}/turn",
            json={"message": message, "language": "ta"},
            headers=warden,
        )
        assert turn.status_code == 200, turn.text
    assert heard == ["si", "en"]

    ended = await gateway.portal.post(f"/staff/assist/sessions/{started['id']}/end", headers=warden)
    assert ended.json()["status"] == "ended"
    await gateway.deliver_events()
    notices = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert any(item["event_type"] == "assisted.ended" for item in notices)
    after = await gateway.portal.get("/staff/assist/sessions/current", headers=warden)
    assert after.json() is None


async def test_demo_counter_code_works_only_in_development(gateway: Gateway, monkeypatch) -> None:
    from cg_common.config import get_settings

    warden = await gateway.staff(WARDEN_EMAIL)
    monkeypatch.setattr(get_settings(), "assisted_demo_otp", "000000")

    monkeypatch.setattr(get_settings(), "app_env", "production")
    real = (
        await gateway.portal.post(
            "/staff/assist/sessions",
            json={"nic": NIC, "verification_method": "sms_otp"},
            headers=warden,
        )
    ).json()
    assert real["demo_code"] is None

    monkeypatch.setattr(get_settings(), "app_env", "development")
    demo = (
        await gateway.portal.post(
            "/staff/assist/sessions",
            json={"nic": NIC, "verification_method": "sms_otp"},
            headers=warden,
        )
    ).json()
    assert demo["demo_code"] == "000000"
    verified = await gateway.portal.post(
        f"/staff/assist/sessions/{demo['id']}/verify", json={"code": "000000"}, headers=warden
    )
    assert verified.status_code == 200 and verified.json()["demo_code"] is None


async def test_officer_who_helped_hears_the_decision_on_a_counter_request(
    gateway: Gateway,
) -> None:
    from cg_common.ids import user_ref
    from cg_portal.citizen_ai.requests import REFUND, apply_update, counter_officer, open_request
    from cg_portal.db import get_database
    from cg_portal.models import StaffNotification
    from sqlalchemy import select

    owner = user_ref(NIC)
    await open_request(
        owner_ref=owner,
        kind=REFUND,
        external_ref="rfd_counter_1",
        title="Closure refund for permit WLP-9",
        detail={"permit_no": "WLP-9", **counter_officer("stf_perera")},
        state="pending",
    )
    # A request the citizen sent themselves names no officer.
    await open_request(
        owner_ref=owner,
        kind=REFUND,
        external_ref="rfd_own_1",
        title="Closure refund for permit WLP-10",
        detail={"permit_no": "WLP-10"},
        state="pending",
    )
    for ref in ("rfd_counter_1", "rfd_own_1"):
        await apply_update(
            kind=REFUND, external_ref=ref, state="approved", status_message="Refund approved."
        )
    # The same decision arriving again tells nobody twice.
    await apply_update(kind=REFUND, external_ref="rfd_counter_1", state="approved")

    async with get_database().session() as session:
        notes = (
            await session.scalars(
                select(StaffNotification).where(StaffNotification.kind == "counter_update")
            )
        ).all()
    assert [(note.staff_id, note.title) for note in notes] == [
        ("stf_perera", "Closure refund you helped with: approved")
    ]
    assert "WLP-9" in notes[0].body and NIC not in notes[0].body
