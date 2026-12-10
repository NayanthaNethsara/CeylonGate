"""What an officer does on the staff side reaches whoever it touches, and work that waits on an
officer reaches the right one.

- A booking holder hears about every change to it: a closure or cancellation, its lifting, a
  late train, a new timetable. The officer cannot go around this (no run status edits, no
  deactivating a train through an edit, no cancelling someone else's booking).
- A refund request lands in the inbox of the wardens of the permit's park, and a group safari
  only reaches the wardens of its park.
"""

from typing import Any

from cg_portal.db import get_database
from cg_portal.models import StaffNotification
from cg_portal.officers import case_needs_officer
from sqlalchemy import select

from tests.portal.test_background_agent import chat_with, latest_chat, requests_by_kind
from tests.system import (
    RUN,
    SLOT,
    Gateway,
    as_citizen,
    as_supervisor,
    as_warden,
    close_block,
)

NIC = "903450342V"
TRAIN = RUN.split("-")[0]
ADMIN = "a.rajapaksha@ceylongate.gov.lk"
YALA_WARDEN = "k.perera@wildlife.gov.lk"
UDAWALAWE_WARDEN = "s.bandara@wildlife.gov.lk"


async def book_permit(gateway: Gateway) -> dict[str, Any]:
    booked = await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 2}},
        actor=as_citizen(NIC),
    )
    assert booked.status_code == 200, booked.text
    return booked.json()


async def book_seat(gateway: Gateway) -> dict[str, Any]:
    booked = await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={"args": {"run_id": RUN, "travellers": ["SELF"]}},
        actor=as_citizen(NIC),
    )
    assert booked.status_code == 200, booked.text
    return booked.json()


async def train_change(gateway: Gateway, action: str, **extra: Any) -> None:
    changed = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "railways",
            "action": action,
            "target": TRAIN,
            "from_date": "2026-12-05",
            "to_date": "2026-12-05",
            **extra,
        },
        actor=as_supervisor(),
    )
    assert changed.status_code == 200, changed.text


async def sent(gateway: Gateway, citizen: dict[str, str], event_type: str) -> list[dict[str, Any]]:
    rows = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    return [row for row in rows if row["event_type"] == event_type]


async def inbox(gateway: Gateway, email: str) -> list[dict[str, Any]]:
    headers = await gateway.staff(email)
    return (await gateway.portal.get("/me/notifications", headers=headers)).json()


async def udawalawe_warden(gateway: Gateway) -> None:
    """A warden at another park, signed in once so their account is active."""
    admin = await gateway.staff(ADMIN)
    invited = await gateway.portal.post(
        "/admin/staff",
        headers=admin,
        json={
            "name": "S. Bandara",
            "email": UDAWALAWE_WARDEN,
            "office_id": "off_udawalawe",
            "role": "warden",
        },
    )
    assert invited.status_code == 201, invited.text
    await gateway.staff(UDAWALAWE_WARDEN)


async def test_reopening_a_block_lifts_the_closure_and_withdraws_the_choices(
    gateway: Gateway,
) -> None:
    """The warden reopened the block before the citizen chose: their permit stands, the
    choices are gone, and they are told so they do not cancel for nothing."""
    citizen = await gateway.citizen(NIC)
    await book_permit(gateway)
    await close_block(gateway)
    await gateway.deliver_events()
    chat = await latest_chat(gateway, citizen)
    assert len(chat["pending"]) == 2

    reopened = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={"service": "wildlife", "action": "open_block", "target": "yala-b5"},
        actor=as_warden(),
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["affected"]["citizen"] == 1
    await gateway.deliver_events()

    closure = (await requests_by_kind(gateway, citizen))["park_closure"]
    assert closure["state"] == "lifted" and closure["waiting_on"] == "none"
    assert "open again" in closure["note"]
    after = await chat_with(gateway, citizen, chat["session_id"])
    assert after["pending"] == []
    assert any("open again" in msg["content"] for msg in after["messages"])
    assert {row["channel"] for row in await sent(gateway, citizen, "booking.restored")} == {
        "email",
        "sms",
    }


async def test_a_restored_train_lifts_the_cancellation_but_a_quiet_restore_says_nothing(
    gateway: Gateway,
) -> None:
    citizen = await gateway.citizen(NIC)
    await book_seat(gateway)
    await train_change(gateway, "restore_run")
    await gateway.deliver_events()
    assert await sent(gateway, citizen, "booking.restored") == []

    await train_change(gateway, "cancel_run", reason="Track repairs")
    await gateway.deliver_events()
    await train_change(gateway, "restore_run")
    await gateway.deliver_events()

    train = (await requests_by_kind(gateway, citizen))["train_cancelled"]
    assert train["state"] == "lifted"
    assert (await latest_chat(gateway, citizen))["pending"] == []
    assert len(await sent(gateway, citizen, "booking.restored")) == 2  # email and SMS


async def test_a_late_train_is_news_not_a_request(gateway: Gateway) -> None:
    citizen = await gateway.citizen(NIC)
    await book_seat(gateway)
    await train_change(gateway, "delay_run", delay_minutes=45, reason="Signal fault")
    await gateway.deliver_events()

    assert "train_cancelled" not in await requests_by_kind(gateway, citizen)
    delayed = await sent(gateway, citizen, "booking.delayed")
    assert {row["channel"] for row in delayed} == {"email", "sms"}
    assert all("45 min" in row["body"] for row in delayed)


async def test_a_new_timetable_reaches_the_passengers_and_retiring_is_not_an_edit(
    gateway: Gateway,
) -> None:
    citizen = await gateway.citizen(NIC)
    await book_seat(gateway)
    supervisor = as_supervisor()
    trains = (await gateway.internal("GET", "/internal/railways/trains")).json()
    current = next(row for row in trains if row["train_no"] == TRAIN)
    hour = (int(str(current["depart_time"])[:2]) + 1) % 24
    retimed = await gateway.internal(
        "PATCH",
        f"/internal/railways/trains/{TRAIN}",
        json={"depart_time": f"{hour:02d}:15"},
        actor=supervisor,
    )
    assert retimed.status_code == 200, retimed.text
    await gateway.deliver_events()
    [email] = [
        row for row in await sent(gateway, citizen, "booking.retimed") if row["channel"] == "email"
    ]
    assert f"leaves at {hour:02d}:15" in email["body"]

    renamed = await gateway.internal(
        "PATCH", f"/internal/railways/trains/{TRAIN}", json={"name": "Udarata"}, actor=supervisor
    )
    assert renamed.status_code == 200, renamed.text
    await gateway.deliver_events()
    assert len(await sent(gateway, citizen, "booking.retimed")) == 2  # still the one change

    hidden = await gateway.internal(
        "PATCH", f"/internal/railways/trains/{TRAIN}", json={"active": False}, actor=supervisor
    )
    assert hidden.status_code == 422, hidden.text


async def test_officers_cannot_go_around_the_holders(gateway: Gateway) -> None:
    """A run's status changes only through the state change, and an online booking is
    cancelled only by its holder; counter sales stay the station's to cancel."""
    supervisor = as_supervisor()
    status = await gateway.internal(
        "PATCH", f"/internal/railways/runs/{RUN}", json={"status": "cancelled"}, actor=supervisor
    )
    assert status.status_code == 422, status.text
    platform = await gateway.internal(
        "PATCH", f"/internal/railways/runs/{RUN}", json={"platform": "3"}, actor=supervisor
    )
    assert platform.status_code == 200, platform.text

    online = await book_seat(gateway)
    refused = await gateway.internal(
        "POST", f"/internal/railways/bookings/{online['pnr']}/cancel", actor=supervisor
    )
    assert refused.status_code == 403, refused.text
    counter = await gateway.internal(
        "POST",
        "/internal/railways/bookings",
        json={"run_id": RUN, "seats": 1, "passenger_ref": "WALKIN"},
        actor=supervisor,
    )
    assert counter.status_code == 201, counter.text
    cancelled = await gateway.internal(
        "POST", f"/internal/railways/bookings/{counter.json()['pnr']}/cancel", actor=supervisor
    )
    assert cancelled.status_code == 200, cancelled.text


async def test_a_refund_request_waits_in_the_park_wardens_inbox(gateway: Gateway) -> None:
    await udawalawe_warden(gateway)
    booked = await book_permit(gateway)
    await close_block(gateway)
    requested = await gateway.internal(
        "POST",
        "/internal/wildlife/refunds",
        json={"permit_no": booked["permit_no"], "reason": "Block closure"},
        actor=as_citizen(NIC),
    )
    assert requested.status_code == 201, requested.text
    await gateway.deliver_events()

    [item] = [row for row in await inbox(gateway, YALA_WARDEN) if row["kind"] == "refund_requested"]
    assert booked["permit_no"] in item["body"] and "Yala Block 5" in item["body"]
    assert item["link"] == "/staff#refunds"
    assert await inbox(gateway, UDAWALAWE_WARDEN) == []

    work = (await gateway.portal.get("/tasks", headers=await gateway.staff(YALA_WARDEN))).json()
    refunds = next(row for row in work if row["type"] == "closure_refund")
    assert refunds["dismissible"] is False


async def test_a_group_safari_reaches_only_the_wardens_of_its_park(gateway: Gateway) -> None:
    await udawalawe_warden(gateway)
    event = {
        "type": "case.needs_officer",
        "data": {
            "case_id": "case_test",
            "skill": "group_permit_request",
            "partner_name": "Cinnamon Life",
            "reason": "answered",
            "asked_by": "stf_somebody_who_left",
            "sla_due_at": None,
            "block": "yala-b5",
        },
    }
    async with get_database().session() as session:
        await case_needs_officer(session, event)
        await session.commit()
        rows = list(
            await session.scalars(
                select(StaffNotification).where(StaffNotification.case_id == "case_test")
            )
        )
    assert [row.staff_id for row in rows] == ["stf_perera"]
    [item] = await inbox(gateway, YALA_WARDEN)
    assert item["link"] == "/staff/workbench?case=case_test"


async def test_a_warden_decision_is_on_the_record_under_their_name(gateway: Gateway) -> None:
    """The decision is the officer's, so the audit chain names the officer, not the agent: it
    shows in their own activity and in the auditor's views."""
    citizen = await gateway.citizen(NIC)
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    warden = await gateway.staff(YALA_WARDEN)
    [case] = (await gateway.portal.get("/workbench/cases", headers=warden)).json()
    decided = await gateway.portal.post(
        f"/workbench/cases/{case['id']}/decision", headers=warden, json={"decision": "approve"}
    )
    assert decided.status_code == 200, decided.text
    await gateway.deliver_events()

    mine = (await gateway.portal.get("/auditor/audit?limit=100", headers=warden)).json()
    row = next(entry for entry in mine if entry["action"] == "case.decided")
    assert row["resource"] == case["id"]
    assert row["details"]["decision"] == "approve" and row["details"]["override"] is False


async def test_my_work_shows_the_figures_for_each_role(gateway: Gateway) -> None:
    async def keys(email: str) -> list[str]:
        summary = await gateway.portal.get("/home/summary", headers=await gateway.staff(email))
        assert summary.status_code == 200, summary.text
        return [stat["key"] for stat in summary.json()["stats"]]

    assert await keys(YALA_WARDEN) == [
        "tasks_waiting",
        "bookings_today",
        "active_closures",
        "refunds_pending",
    ]
    assert await keys("n.wickramasinghe@railway.gov.lk") == [
        "tasks_waiting",
        "bookings_today",
        "runs_disrupted_today",
        "capacity_suggestions",
    ]
    assert await keys("r.jayasinghe@immigration.gov.lk") == [
        "tasks_waiting",
        "cases_waiting",
        "decided_by_policy",
        "cases_overdue",
    ]
    assert await keys(ADMIN) == ["tasks_waiting", "partner_applications", "policy_changes"]


async def test_officers_see_who_a_change_reaches_before_confirming(gateway: Gateway) -> None:
    await udawalawe_warden(gateway)
    await book_permit(gateway)
    await book_seat(gateway)
    warden = await gateway.staff(YALA_WARDEN)
    effect = await gateway.portal.get(
        "/command-box/effect?target=yala-b5&date_from=2026-12-06", headers=warden
    )
    assert effect.status_code == 200, effect.text
    assert effect.json()["citizen"] == 1
    other = await gateway.portal.get(
        "/command-box/effect?target=yala-b5&date_from=2026-12-06",
        headers=await gateway.staff(UDAWALAWE_WARDEN),
    )
    assert other.status_code == 403
    train = await gateway.portal.get(
        f"/command-box/effect?target={TRAIN}&date_from=2026-12-05",
        headers=await gateway.staff("n.wickramasinghe@railway.gov.lk"),
    )
    assert train.status_code == 200 and train.json()["citizen"] == 1
    assert (
        await gateway.portal.get(
            f"/command-box/effect?target={TRAIN}&date_from=2026-12-05", headers=warden
        )
    ).status_code == 403
