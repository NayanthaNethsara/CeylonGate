import json
from typing import Any

from cg_common.cache import get_cache
from cg_common.outbox import add_event, relay
from cg_common.streams import DEAD_LETTER_STREAM, MAX_DELIVERIES, Consumer
from cg_gateway.db import get_database
from cg_gateway.models import OutboxEvent, ProcessedEvent
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.system import Gateway, acting_as, as_officer

STREAM = "cg.test"


def recording_consumer(seen: list[str], fail: bool = False) -> Consumer:
    async def handler(_session: AsyncSession, event: dict[str, Any]) -> None:
        seen.append(event["event_id"])
        if fail:
            raise RuntimeError("handler down")

    return Consumer(
        group="test-group",
        stream=STREAM,
        handler=handler,
        database=get_database,
        processed=ProcessedEvent,
        reclaim_idle_ms=0,
    )


async def publish(subject: str) -> str:
    async with get_database().session() as session:
        row = add_event(session, OutboxEvent, stream=STREAM, type="test", subject=subject, data={})
        await session.commit()
        await relay(session, OutboxEvent, "gateway")
    return row.id


async def test_an_event_exists_only_if_its_change_commits(gateway: Gateway) -> None:
    async with get_database().session() as session:
        add_event(session, OutboxEvent, stream=STREAM, type="test", subject="x", data={})
        await session.rollback()
        assert await relay(session, OutboxEvent, "gateway") == 0
        add_event(session, OutboxEvent, stream=STREAM, type="test", subject="y", data={"n": 1})
        await session.commit()
        assert await relay(session, OutboxEvent, "gateway") == 1
        assert await relay(session, OutboxEvent, "gateway") == 0
    entries = await get_cache().client().xrange(STREAM)
    event = json.loads(entries[0][1]["event"])
    assert len(entries) == 1
    assert event["subject"] == "y" and event["producer"] == "gateway" and event["version"] == 1


async def test_an_event_delivered_twice_is_handled_once(gateway: Gateway) -> None:
    seen: list[str] = []
    consumer = recording_consumer(seen)
    event_id = await publish("once")
    entries = await get_cache().client().xrange(STREAM)
    await get_cache().client().xadd(STREAM, entries[0][1])
    assert await consumer.process_once() == 2
    assert seen == [event_id]
    assert await consumer.process_once() == 0


async def test_a_failing_event_is_retried_then_dead_lettered(gateway: Gateway) -> None:
    seen: list[str] = []
    consumer = recording_consumer(seen, fail=True)
    event_id = await publish("broken")
    for _ in range(MAX_DELIVERIES + 1):
        await consumer.process_once()
    assert seen == [event_id] * MAX_DELIVERIES
    dead = await get_cache().client().xrange(DEAD_LETTER_STREAM)
    assert len(dead) == 1 and json.loads(dead[0][1]["event"])["event_id"] == event_id
    pending = await get_cache().client().xpending(STREAM, "test-group")
    assert pending["pending"] == 0


async def test_a_warden_decision_reaches_a_citizen_whose_portal_was_down(
    gateway: Gateway,
) -> None:
    """The portal is not reading when the warden decides; the update waits in the stream and
    reaches the citizen once, however often it is delivered."""
    from cg_portal.citizen_ai.notifications import list_notifications
    from cg_portal.db import get_database as portal_database
    from cg_portal.jobs import consumers as portal_consumers
    from cg_portal.models import OutboxEvent as PortalOutbox
    from cg_sovereign.db import get_database as sovereign_database
    from cg_sovereign.models import OutboxEvent as SovereignOutbox

    nic = "903450342V"
    citizen = await gateway.citizen(nic)
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    task_id = created.json()["task_id"]
    waiting = (
        await gateway.sovereign.get(
            "/internal/cases?state=awaiting_officer&skill=group_permit_request"
        )
    ).json()
    decided = await gateway.sovereign.post(
        f"/internal/cases/{waiting[0]['id']}/decision",
        json={"decision": "counter_offer", "start_time": "07:30", "note": "Congestion"},
        headers=acting_as(as_officer("stf_warden")),
    )
    assert decided.status_code == 200, decided.text

    # Sovereign agent and gateway do their part while the portal is down.
    from cg_gateway.jobs import consumers as gateway_consumers

    # Two case events: the request reached the warden, then the warden decided.
    async with sovereign_database().session() as session:
        assert await relay(session, SovereignOutbox, "sovereign-agent") == 2
    assert await gateway_consumers()[0].process_once() == 2
    async with get_database().session() as session:
        assert await relay(session, OutboxEvent, "gateway") == 1

    from cg_common.ids import user_ref

    def updates(sent: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [item for item in sent if item["event_type"] == "a2a.updated"]

    assert updates(await list_notifications(user_ref(nic))) == []

    # The portal comes back; the same update is also delivered a second time.
    redis = get_cache().client()
    entry = (await redis.xrange("cg.tasks"))[0]
    await redis.xadd("cg.tasks", entry[1])
    by_group = {consumer.group: consumer for consumer in portal_consumers()}
    tasks, notifier = by_group["portal-tasks"], by_group["portal-notifier"]
    assert await tasks.process_once() == 2
    async with portal_database().session() as session:
        await relay(session, PortalOutbox, "gov-portal-api")
    await notifier.process_once()
    sent = updates(await list_notifications(user_ref(nic)))
    assert {item["channel"] for item in sent} == {"email", "sms"}
    assert all(item["ref_id"] == task_id and "07:30" in item["body"] for item in sent)
    from cg_portal.models import ProcessedEvent as PortalProcessed

    async with portal_database().session() as session:
        handled = await session.scalar(
            select(func.count())
            .select_from(PortalProcessed)
            .where(PortalProcessed.consumer == "portal-tasks")
        )
    assert handled == 1
