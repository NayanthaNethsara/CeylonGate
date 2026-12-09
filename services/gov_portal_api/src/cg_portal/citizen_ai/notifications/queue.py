"""Messages to citizens, sent through the `cg.notify` stream.

A caller asks for a message with `add_notification` in the same transaction as the change it
reports (or `queue_notification`, which opens its own). The portal's relay job publishes it, and
the `portal-notifier` consumer group hands it to a provider per channel. So a request is never
lost if the portal stops, sending never slows a citizen's request, and any number of portal
workers share the sending. A message that fails is retried, and moved to `cg.dead` after 5 tries.
"""

import logging
from typing import Any

from cg_common.outbox import add_event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.citizen_ai.notifications.providers import PROVIDERS, Message
from cg_portal.citizen_ai.privacy.patterns import (
    INTERNAL_ID_PATTERN,
    NIC_PATTERN,
    PASSPORT_PATTERN,
    PHONE_PATTERN,
)
from cg_portal.db import get_database
from cg_portal.models import CitizenNotification, OutboxEvent

logger = logging.getLogger(__name__)

NOTIFY_STREAM = "cg.notify"


def _scrub(text: str) -> str:
    cleaned = NIC_PATTERN.sub("[REDACTED]", text)
    cleaned = PHONE_PATTERN.sub("[REDACTED]", cleaned)
    cleaned = PASSPORT_PATTERN.sub("[REDACTED]", cleaned)
    return INTERNAL_ID_PATTERN.sub("[REF]", cleaned)


def add_notification(
    session: AsyncSession,
    owner_ref: str,
    event_type: str,
    subject: str,
    body: str,
    *,
    ref_id: str | None = None,
    sms: str | None = None,
) -> None:
    """Ask for an email, and an SMS when `sms` is given, to be sent once `session` commits.

    Text is scrubbed of identity numbers before it is stored. Send an SMS only for what the
    citizen must know without opening the app: a decision, or a question waiting on them."""
    add_event(
        session,
        OutboxEvent,
        stream=NOTIFY_STREAM,
        type="notification.requested",
        subject=owner_ref,
        data={
            "user_ref": owner_ref,
            "event_type": event_type,
            "subject": _scrub(subject)[:200],
            "body": _scrub(body),
            "sms": _scrub(sms) if sms else None,
            "ref_id": ref_id,
        },
    )


async def queue_notification(
    owner_ref: str,
    event_type: str,
    subject: str,
    body: str,
    *,
    ref_id: str | None = None,
    sms: str | None = None,
) -> None:
    """`add_notification` in a transaction of its own, for callers that have none."""
    async with get_database().session() as session:
        add_notification(session, owner_ref, event_type, subject, body, ref_id=ref_id, sms=sms)
        await session.commit()


async def deliver(session: AsyncSession, event: dict[str, Any]) -> None:
    """Hand one requested message to the provider of each channel it asks for."""
    data = event["data"]
    channels = {"email": data["body"]}
    if data.get("sms"):
        channels["sms"] = data["sms"]
    for channel, body in channels.items():
        await PROVIDERS[channel].send(
            session,
            Message(
                key=event["event_id"],
                user_ref=data["user_ref"],
                event_type=data["event_type"],
                subject=data["subject"],
                body=body,
                ref_id=data.get("ref_id"),
            ),
        )
    logger.info("notification %s sent by %s", event["event_id"], ", ".join(channels))


async def list_notifications(owner_ref: str, limit: int = 50) -> list[dict[str, Any]]:
    """A citizen's messages, newest first."""
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenNotification)
            .where(CitizenNotification.user_ref == owner_ref)
            .order_by(CitizenNotification.created_at.desc())
            .limit(limit)
        )
        return [
            {
                "id": row.id,
                "channel": row.channel,
                "recipient_label": row.recipient_label,
                "subject": row.subject,
                "body": row.body,
                "event_type": row.event_type,
                "ref_id": row.ref_id,
                "created_at": row.created_at,
            }
            for row in rows
        ]
