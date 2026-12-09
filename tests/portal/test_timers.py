from datetime import UTC, datetime, timedelta

from cg_common.ids import user_ref
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.requests import PARK_CLOSURE, list_requests, open_request
from cg_portal.db import get_database
from cg_portal.models import CitizenPendingAction, StaffNotification, utcnow
from cg_portal.office_calendar import working_days_between
from cg_portal.timers import run_timers
from sqlalchemy import select

from tests.portal.test_officer_inbox import eta_with_an_officer
from tests.system import Gateway, acting_as, as_officer

NIC = "903450342V"
OWNER = user_ref(NIC)


def colombo(day: str, hour: int = 10) -> datetime:
    return datetime.fromisoformat(f"{day}T{hour:02d}:00:00+05:30").astimezone(UTC)


def test_working_days_skip_weekends_and_holidays() -> None:
    # Sent on Friday; Monday is the first working day after it.
    assert working_days_between(colombo("2026-12-04"), colombo("2026-12-08")) == 1
    # Unduvap Poya (23rd) and Christmas (25th) are not working days.
    assert working_days_between(colombo("2026-12-22"), colombo("2026-12-28")) == 1


async def waiting_closure() -> tuple[str, str]:
    chat = await store.chat_for_background(OWNER, "en", "Park closure: safari permit WLP-1")
    choice = await store.create_pending_for(
        OWNER, chat, "wildlife.refund", {"permit_no": "WLP-1", "reason": "Block closure"}, "Refund"
    )
    await open_request(
        owner_ref=OWNER,
        kind=PARK_CLOSURE,
        external_ref="bkg_1:2026-12-06",
        title="Park closure: safari permit WLP-1",
        detail={"permit_no": "WLP-1", "date": "2026-12-06", "choices": [choice.id]},
        state="input-required",
        session_id=chat,
    )
    return chat, choice.id


async def test_a_citizen_is_reminded_once_then_the_request_expires(gateway: Gateway) -> None:
    chat, choice_id = await waiting_closure()
    async with get_database().session() as session:
        assert (await run_timers(session, utcnow() + timedelta(days=1)))["reminded"] == 0
        assert (await run_timers(session, utcnow() + timedelta(days=4)))["reminded"] == 1
        assert (await run_timers(session, utcnow() + timedelta(days=5)))["reminded"] == 0
    await gateway.deliver_events()
    citizen = await gateway.citizen(NIC)
    sent = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert {item["channel"] for item in sent if item["event_type"] == "request.reminder"} == {
        "email",
        "sms",
    }

    async with get_database().session() as session:
        assert (await run_timers(session, utcnow() + timedelta(days=8)))["expired"] == 1
        choice = await session.get(CitizenPendingAction, choice_id)
        assert choice is not None and choice.status == "withdrawn"
    [task] = await list_requests(OWNER)
    assert task.state == "expired" and task.waiting_on == "none" and task.unread
    assert "choices" not in task.detail
    notes = [msg.content for msg in await store.load_messages(chat) if msg.role == "system"]
    assert any(note.startswith("Reminder:") for note in notes)
    assert any("has closed because we did not hear from you" in note for note in notes)


async def test_a_case_left_two_working_days_is_escalated_once(gateway: Gateway) -> None:
    _headers, _task, case_id = await eta_with_an_officer(gateway)
    later = utcnow() + timedelta(days=7)
    async with get_database().session() as session:
        assert (await run_timers(session, utcnow()))["escalated"] == 0
        assert (await run_timers(session, later))["escalated"] == 1
        assert (await run_timers(session, later))["escalated"] == 0
        rows = list(
            await session.scalars(
                select(StaffNotification).where(StaffNotification.case_id == case_id)
            )
        )
    kinds = {(row.staff_id, row.kind) for row in rows}
    assert ("stf_herath", "escalated") in kinds
    assert ("stf_jayasinghe", "overdue") in kinds
    assert all(row.staff_id != "stf_fernando" for row in rows)


async def test_expired_counter_offer_adds_note_to_warden_case(gateway: Gateway) -> None:
    citizen = await gateway.citizen(NIC)
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    [case] = (
        await gateway.sovereign.get(
            "/internal/cases?state=awaiting_officer&skill=group_permit_request"
        )
    ).json()
    decided = await gateway.sovereign.post(
        f"/internal/cases/{case['id']}/decision",
        json={"decision": "counter_offer", "start_time": "07:30", "note": "Congestion"},
        headers=acting_as(as_officer("stf_warden")),
    )
    assert decided.status_code == 200, decided.text
    await gateway.deliver_events()

    async with get_database().session() as session:
        assert (await run_timers(session, utcnow() + timedelta(days=8)))["expired"] == 1
    await gateway.deliver_events()

    detail = (await gateway.sovereign.get(f"/internal/cases/{case['id']}")).json()
    assert detail["summary"]["state"] == "rejected"
    assert any(
        entry["note"] == "Citizen did not answer, request closed." for entry in detail["timeline"]
    )

    from cg_gateway.db import get_database as gw_db
    from cg_gateway.models import A2ARoute

    async with gw_db().session() as session:
        route = await session.get(A2ARoute, created.json()["task_id"])
        assert route is not None and route.status == "rejected"

    [task] = await list_requests(OWNER)
    assert task.state == "expired" and task.waiting_on == "none"
    notices = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert not any(
        item["event_type"] == "a2a.updated" and "rejected" in item["subject"] for item in notices
    )
