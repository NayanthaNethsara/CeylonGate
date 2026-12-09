"""Deletes citizen data the portal no longer needs, on the periods set in policy.

- A chat is deleted `retention.chat_days` after its last use, unless a request sent from it is
  still open or closed less than that long ago: the citizen can still read how it went.
- A closed request is deleted `retention.closed_request_days` after it closed.
- An email or SMS to a citizen, and an officer's inbox item, is deleted
  `retention.notification_days` after it was sent.
"""

from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import (
    CitizenMessage,
    CitizenNotification,
    CitizenPendingAction,
    CitizenSession,
    CitizenTask,
    StaffNotification,
    utcnow,
)
from cg_portal.policies import read_value


async def _days(session: AsyncSession, key: str) -> timedelta:
    return timedelta(days=float(await read_value(session, key)))


async def purge(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """Delete what is past its period. Returns how many rows of each kind went."""
    moment = now or utcnow()
    chat_cutoff = moment - await _days(session, "retention.chat_days")
    request_cutoff = moment - await _days(session, "retention.closed_request_days")
    notification_cutoff = moment - await _days(session, "retention.notification_days")

    kept_by_request = (
        select(CitizenTask.origin_session_id)
        .where(
            CitizenTask.origin_session_id.is_not(None),
            or_(CitizenTask.closed_at.is_(None), CitizenTask.closed_at >= chat_cutoff),
        )
        .scalar_subquery()
    )
    stale = list(
        await session.scalars(
            select(CitizenSession.id).where(
                CitizenSession.last_seen_at < chat_cutoff,
                CitizenSession.id.not_in(kept_by_request),
            )
        )
    )
    counts = {"chats": len(stale)}
    if stale:
        await session.execute(delete(CitizenMessage).where(CitizenMessage.session_id.in_(stale)))
        await session.execute(
            delete(CitizenPendingAction).where(CitizenPendingAction.session_id.in_(stale))
        )
        await session.execute(delete(CitizenSession).where(CitizenSession.id.in_(stale)))

    requests = await session.execute(
        delete(CitizenTask).where(
            CitizenTask.closed_at.is_not(None), CitizenTask.closed_at < request_cutoff
        )
    )
    sent = await session.execute(
        delete(CitizenNotification).where(CitizenNotification.created_at < notification_cutoff)
    )
    counts["requests"] = requests.rowcount or 0
    inbox = await session.execute(
        delete(StaffNotification).where(StaffNotification.created_at < notification_cutoff)
    )
    counts["messages"] = (sent.rowcount or 0) + (inbox.rowcount or 0)
    await session.commit()
    return counts
