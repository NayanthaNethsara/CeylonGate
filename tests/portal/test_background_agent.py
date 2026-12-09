from typing import Any

from tests.system import (
    RUN,
    SLOT,
    Gateway,
    acting_as,
    as_citizen,
    as_officer,
    as_supervisor,
    close_block,
)

NIC = "903450342V"


async def requests_by_kind(gateway: Gateway, citizen: dict[str, str]) -> dict[str, Any]:
    rows = (await gateway.portal.get("/citizen/requests", headers=citizen)).json()
    return {row["kind"]: row for row in rows}


async def chat_with(gateway: Gateway, citizen: dict[str, str], session_id: str) -> dict[str, Any]:
    return (await gateway.portal.get(f"/citizen/sessions/{session_id}", headers=citizen)).json()


async def latest_chat(gateway: Gateway, citizen: dict[str, str]) -> dict[str, Any]:
    [summary, *_] = (await gateway.portal.get("/citizen/sessions", headers=citizen)).json()
    return await chat_with(gateway, citizen, summary["session_id"])


async def test_a_park_closure_waits_in_chat_as_ready_choices(gateway: Gateway) -> None:
    """The citizen was away when the warden closed the block. They find the closure explained
    in a chat, with a move to an open block and a refund ready; one tap settles it."""
    citizen = await gateway.citizen(NIC)
    await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 2}},
        actor=as_citizen(NIC),
    )
    [booking] = (await gateway.portal.get("/citizen/bookings", headers=citizen)).json()
    await close_block(gateway)
    assert await gateway.deliver_events() > 0

    closure = (await requests_by_kind(gateway, citizen))["park_closure"]
    assert closure["waiting_on"] == "citizen" and closure["unread"] is True
    assert closure["detail"]["permit_no"] == booking["sandbox_ref"]
    chat = await latest_chat(gateway, citizen)
    assert any("Flooded track" in msg["content"] for msg in chat["messages"])
    tools = {item["tool"]: item for item in chat["pending"]}
    assert set(tools) == {"wildlife.reschedule_permit", "wildlife.refund"}

    sent = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    channels = {item["channel"] for item in sent if item["event_type"] == "booking.disrupted"}
    assert channels == {"email", "sms"}

    moved = await gateway.portal.post(
        f"/citizen/sessions/{chat['session_id']}/pending/"
        f"{tools['wildlife.reschedule_permit']['id']}/confirm",
        headers=citizen,
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "rescheduled"
    assert (await requests_by_kind(gateway, citizen))["park_closure"]["state"] == "resolved"
    assert (await chat_with(gateway, citizen, chat["session_id"]))["pending"] == []


async def test_a_cancelled_train_offers_a_refund_and_help(gateway: Gateway) -> None:
    citizen = await gateway.citizen(NIC)
    booked = await gateway.internal(
        "POST",
        "/internal/citizen/tools/railways.book_seats",
        json={"args": {"run_id": RUN, "travellers": ["SELF"]}},
        actor=as_citizen(NIC),
    )
    assert booked.status_code == 200, booked.text
    cancelled = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={
            "service": "railways",
            "action": "cancel_run",
            "target": RUN.split("-")[0],
            "from_date": "2026-12-05",
            "to_date": "2026-12-05",
            "reason": "Track repairs",
        },
        actor=as_supervisor("stf_railways"),
    )
    assert cancelled.status_code == 200, cancelled.text
    assert await gateway.deliver_events() > 0

    train = (await requests_by_kind(gateway, citizen))["train_cancelled"]
    assert train["waiting_on"] == "citizen"
    chat = await latest_chat(gateway, citizen)
    assert [item["tool"] for item in chat["pending"]] == ["railways.cancel_booking"]
    assert any("another train" in msg["content"] for msg in chat["messages"])


async def test_a_counter_offer_waits_as_accept_or_decline(gateway: Gateway) -> None:
    citizen = await gateway.citizen(NIC)
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    task_id = created.json()["task_id"]
    [case] = (
        await gateway.sovereign.get(
            "/internal/cases?state=awaiting_officer&skill=group_permit_request"
        )
    ).json()
    await gateway.sovereign.post(
        f"/internal/cases/{case['id']}/decision",
        json={"decision": "counter_offer", "start_time": "07:30", "note": "Congestion"},
        headers=acting_as(as_officer("stf_warden")),
    )
    assert await gateway.deliver_events() > 0

    chat = await latest_chat(gateway, citizen)
    permit_before_accept = (await requests_by_kind(gateway, citizen))["group_permit"]
    assert permit_before_accept["chat_id"] == chat["session_id"]
    assert any(msg["role"] == "system" and "07:30" in msg["content"] for msg in chat["messages"])
    choices = {item["summary"].split()[0]: item for item in chat["pending"]}
    assert set(choices) == {"Accept", "Decline"}
    assert all("07:30" in item["summary"] for item in choices.values())

    accepted = await gateway.portal.post(
        f"/citizen/sessions/{chat['session_id']}/pending/{choices['Accept']['id']}/confirm",
        headers=citizen,
    )
    assert accepted.status_code == 200, accepted.text
    permit = (await requests_by_kind(gateway, citizen))["group_permit"]
    assert permit["ref"] == task_id and permit["waiting_on"] == "none"
    assert "choices" not in permit["detail"]
    assert (await chat_with(gateway, citizen, chat["session_id"]))["pending"] == []


async def test_portal_task_handlers_share_consumer_transaction(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_common.ids import user_ref
    from cg_portal.citizen_ai.requests import GROUP_PERMIT, open_request
    from cg_portal.db import get_database
    from cg_portal.jobs import citizen_task_update
    from cg_portal.models import CitizenTask, OutboxEvent
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    portal_engine = get_database().engine
    commits = 0
    original_commit = AsyncSession.commit

    async def counting_commit(self: AsyncSession) -> None:
        nonlocal commits
        if self.bind is portal_engine:
            commits += 1
        await original_commit(self)

    monkeypatch.setattr(AsyncSession, "commit", counting_commit)

    owner = user_ref(NIC)
    await open_request(
        owner_ref=owner,
        kind=GROUP_PERMIT,
        external_ref="tsk_portal_tx",
        title="Group safari tx check",
        detail={"block": "yala-b1", "date": "2026-12-06", "jeeps": 3, "start_time": "06:00"},
        state="working",
    )

    commits = 0
    async with get_database().session() as session:
        await citizen_task_update(
            session,
            {
                "event_id": "evt_portal_disruption_tx",
                "type": "booking.disrupted",
                "data": {
                    "user_ref": owner,
                    "booking_id": "bkg_tx_1",
                    "service": "railways",
                    "ref": "KE1234",
                    "target": "1005",
                    "service_date": "2026-12-05",
                    "reason": "Signal fault",
                },
            },
        )
        await citizen_task_update(
            session,
            {
                "event_id": "evt_portal_a2a_tx",
                "type": "task.updated",
                "data": {
                    "user_ref": owner,
                    "task_id": "tsk_portal_tx",
                    "skill": "group_permit_request",
                    "case_id": "case_missing",
                    "state": "input-required",
                    "status_message": "Offer 07:30",
                },
            },
        )
        assert commits == 0
        await session.rollback()

    async with get_database().session() as session:
        disrupted = await session.scalar(
            select(CitizenTask).where(CitizenTask.external_ref == "bkg_tx_1:2026-12-05")
        )
        assert disrupted is None
        group_task = await session.scalar(
            select(CitizenTask).where(CitizenTask.external_ref == "tsk_portal_tx")
        )
        assert group_task is not None and group_task.state == "working"
        outbox = list(
            await session.scalars(select(OutboxEvent).where(OutboxEvent.subject == owner))
        )
        assert outbox == []
