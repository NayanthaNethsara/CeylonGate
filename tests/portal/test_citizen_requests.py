from datetime import timedelta

from cg_common.ids import user_ref
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.requests import (
    GROUP_PERMIT,
    REFUND,
    apply_update,
    format_requests,
    list_requests,
    open_request,
)
from cg_portal.db import get_database
from cg_portal.models import (
    CitizenMemory,
    CitizenMessage,
    CitizenNotification,
    CitizenSession,
    CitizenTask,
    utcnow,
)
from cg_portal.retention import purge
from sqlalchemy import select

from tests.system import Gateway

NIC = "903450342V"
OWNER = user_ref(NIC)


async def open_permit(ref: str, session_id: str | None, language: str = "en") -> CitizenTask:
    return await open_request(
        owner_ref=OWNER,
        kind=GROUP_PERMIT,
        external_ref=ref,
        title="Group safari: 3 jeep(s) at yala-b1 on 2026-12-20",
        detail={"block": "yala-b1", "date": "2026-12-20", "jeeps": 3, "start_time": "06:00"},
        state="working",
        session_id=session_id,
        language=language,
    )


async def chat_notes(session_id: str) -> list[str]:
    return [msg.content for msg in await store.load_messages(session_id) if msg.role == "system"]


async def test_an_officer_update_is_noted_once_in_the_citizens_language(
    gateway: Gateway,
) -> None:
    session_row, _ = await store.get_or_create_session(NIC, "si", None)
    await open_permit("tsk_si", session_row.id, language="si")
    notes = await chat_notes(session_row.id)
    assert len(notes) == 1 and "වනජීවී" in notes[0]

    for _ in range(2):
        await apply_update(
            kind=GROUP_PERMIT,
            external_ref="tsk_si",
            state="input-required",
            detail={"start_time": "07:30"},
        )
    notes = await chat_notes(session_row.id)
    assert len(notes) == 2 and "07:30" in notes[1]
    [task] = await list_requests(OWNER)
    assert task.waiting_on == "citizen" and task.unread


async def test_the_citizens_own_reply_is_not_marked_unread(gateway: Gateway) -> None:
    await open_permit("tsk_own", None)
    task = await apply_update(
        kind=GROUP_PERMIT,
        external_ref="tsk_own",
        state="completed",
        detail={"permit_nos": ["WLP-1", "WLP-2"]},
        from_citizen=True,
    )
    assert task is not None
    assert task.unread is False and task.closed_at is not None and task.waiting_on == "none"


async def test_the_assistant_sees_what_waits_and_since_when(gateway: Gateway) -> None:
    await open_permit("tsk_wait", None)
    now = utcnow() + timedelta(days=3)
    block = format_requests(await list_requests(OWNER), now=now)
    assert "ref=tsk_wait" in block
    assert "waiting on officer" in block and "3 day(s) ago" in block
    assert format_requests([]) == "Requests: none open."


async def test_an_update_for_an_unknown_request_changes_nothing(gateway: Gateway) -> None:
    assert await apply_update(kind=REFUND, external_ref="RF-NONE", state="approved") is None


async def test_a_chat_can_be_continued_for_the_retention_period(gateway: Gateway) -> None:
    session_row, _ = await store.get_or_create_session(NIC, "en", None)
    assert session_row.expires_at - session_row.last_seen_at == timedelta(days=30)
    again, _ = await store.get_or_create_session(NIC, "en", session_row.id)
    assert again.id == session_row.id


async def test_the_assistant_reads_the_latest_messages_of_a_long_chat(gateway: Gateway) -> None:
    session_row, _ = await store.get_or_create_session(NIC, "en", None)
    for idx in range(8):
        await store.append_message(session_row.id, "user", f"message {idx}")
    latest = await store.load_messages(session_row.id, limit=3)
    assert [msg.content for msg in latest] == ["message 5", "message 6", "message 7"]


async def test_retention_keeps_chats_with_live_requests(gateway: Gateway) -> None:
    old = utcnow() - timedelta(days=40)
    stale, _ = await store.get_or_create_session(NIC, "en", None)
    linked, _ = await store.get_or_create_session(NIC, "en", None)
    await store.append_message(stale.id, "user", "old question")
    await open_permit("tsk_live", linked.id)
    await open_request(
        owner_ref=OWNER,
        kind=REFUND,
        external_ref="RF-OLD",
        title="Closure refund for permit WLP-9",
        detail={"permit_no": "WLP-9"},
        state="approved",
    )
    async with get_database().session() as db:
        for row in await db.scalars(select(CitizenSession)):
            row.last_seen_at = old
        refund = await db.scalar(select(CitizenTask).where(CitizenTask.external_ref == "RF-OLD"))
        refund.closed_at = utcnow() - timedelta(days=100)
        db.add(
            CitizenNotification(
                id="ntf_old",
                event_id="evt_old",
                user_ref=OWNER,
                channel="email",
                provider="mock-email",
                recipient_label="x",
                subject="old",
                body="old",
                event_type="test",
                created_at=utcnow() - timedelta(days=100),
            )
        )
        await db.commit()

        counts = await purge(db)
        assert counts == {"chats": 1, "requests": 1, "messages": 1}
        assert await db.get(CitizenSession, stale.id) is None
        assert await db.get(CitizenSession, linked.id) is not None
        messages = await db.scalars(
            select(CitizenMessage).where(CitizenMessage.session_id == stale.id)
        )
        assert list(messages) == []
        assert [task.external_ref for task in await db.scalars(select(CitizenTask))] == ["tsk_live"]


async def test_a_citizen_can_make_the_assistant_forget_them(gateway: Gateway) -> None:
    citizen = await gateway.citizen(NIC)
    session_row, _ = await store.get_or_create_session(NIC, "en", None)
    await store.record_trip_fact(OWNER, {"type": "railways.book_seats", "summary": "Kandy->Ella"})
    await open_permit("tsk_open", session_row.id)
    await open_permit("tsk_done", session_row.id)
    await apply_update(kind=GROUP_PERMIT, external_ref="tsk_done", state="rejected")

    response = await gateway.portal.delete("/citizen/memory", headers=citizen)
    assert response.status_code == 204
    assert (await gateway.portal.get("/citizen/sessions", headers=citizen)).json() == []
    async with get_database().session() as db:
        assert await db.get(CitizenMemory, OWNER) is None
        tasks = list(await db.scalars(select(CitizenTask)))
    assert [(task.external_ref, task.origin_session_id) for task in tasks] == [("tsk_open", None)]
