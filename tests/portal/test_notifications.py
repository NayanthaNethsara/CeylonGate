import json

from cg_common.cache import get_cache
from cg_common.ids import user_ref
from cg_portal.citizen_ai.notifications import (
    NOTIFY_STREAM,
    add_notification,
    deliver,
    list_notifications,
    queue_notification,
)
from cg_portal.citizen_ai.notifications.providers import SMS_MAX_CHARS
from cg_portal.db import get_database

from tests.system import Gateway

OWNER = user_ref("903450342V")


async def test_a_message_is_sent_only_if_its_change_commits(gateway: Gateway) -> None:
    async with get_database().session() as session:
        add_notification(session, OWNER, "test", "Dropped", "never sent")
        await session.rollback()
    await queue_notification(OWNER, "test", "Kept", "sent once")
    await gateway.deliver_events()
    sent = await list_notifications(OWNER)
    assert [(item["subject"], item["channel"]) for item in sent] == [("Kept", "email")]


async def test_an_sms_goes_with_the_email_and_is_short(gateway: Gateway) -> None:
    long_text = "Your group safari is approved. " * 10
    await queue_notification(OWNER, "test", "Approved", long_text, ref_id="tsk_1", sms=long_text)
    await gateway.deliver_events()
    by_channel = {item["channel"]: item for item in await list_notifications(OWNER)}
    assert by_channel["email"]["body"] == long_text
    assert len(by_channel["sms"]["body"]) <= SMS_MAX_CHARS
    assert by_channel["sms"]["recipient_label"] == "Registered mobile"


async def test_identity_numbers_never_reach_a_message(gateway: Gateway) -> None:
    await queue_notification(OWNER, "test", "For 903450342V", "NIC 903450342V", sms="903450342V")
    await gateway.deliver_events()
    for item in await list_notifications(OWNER):
        assert "903450342V" not in item["subject"] + item["body"]


async def test_a_message_handed_over_twice_is_sent_once(gateway: Gateway) -> None:
    await queue_notification(OWNER, "test", "Once", "body", sms="body")
    from cg_common.outbox import relay
    from cg_portal.models import OutboxEvent

    async with get_database().session() as session:
        await relay(session, OutboxEvent, "gov-portal-api")
    [(_, fields)] = await get_cache().client().xrange(NOTIFY_STREAM)
    event = json.loads(fields["event"])
    for _ in range(2):
        async with get_database().session() as session:
            await deliver(session, event)
            await session.commit()
    assert sorted(item["channel"] for item in await list_notifications(OWNER)) == ["email", "sms"]
