"""Ways to reach a citizen. Each provider sends one message on one channel.

Only mock providers exist: they write the message to `portal.citizen_notifications`, which the
citizen app shows as their inbox. A real SMS gateway or mail service is a new class with the same
`send`, registered in `PROVIDERS`; it should pass `message.key` to the service as an idempotency
key, because a message can be handed to the provider again after a crash.
"""

from dataclasses import dataclass
from typing import Protocol

from cg_common.ids import new_id
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import CitizenNotification

# Two SMS segments in Unicode (Sinhala and Tamil need it): 2 x 67 characters.
SMS_MAX_CHARS = 134


@dataclass(frozen=True)
class Message:
    key: str
    user_ref: str
    event_type: str
    subject: str
    body: str
    ref_id: str | None


class Provider(Protocol):
    channel: str
    name: str

    async def send(self, session: AsyncSession, message: Message) -> None: ...


async def _record(
    session: AsyncSession, provider: Provider, message: Message, recipient: str, body: str
) -> None:
    sent = await session.scalar(
        select(CitizenNotification.id).where(
            CitizenNotification.event_id == message.key,
            CitizenNotification.channel == provider.channel,
        )
    )
    if sent is not None:
        return
    session.add(
        CitizenNotification(
            id=new_id("ntf"),
            event_id=message.key,
            user_ref=message.user_ref,
            channel=provider.channel,
            provider=provider.name,
            recipient_label=recipient,
            subject=message.subject[:200],
            body=body,
            event_type=message.event_type,
            ref_id=message.ref_id,
        )
    )


class MockEmail:
    channel = "email"
    name = "mock-email"

    async def send(self, session: AsyncSession, message: Message) -> None:
        recipient = f"citizen-{message.user_ref[:12]}@ceylongate.local"
        await _record(session, self, message, recipient, message.body)


class MockSms:
    channel = "sms"
    name = "mock-sms"

    async def send(self, session: AsyncSession, message: Message) -> None:
        text = message.body
        if len(text) > SMS_MAX_CHARS:
            text = f"{text[: SMS_MAX_CHARS - 1].rstrip()}…"
        await _record(session, self, message, "Registered mobile", text)


PROVIDERS: dict[str, Provider] = {"email": MockEmail(), "sms": MockSms()}
