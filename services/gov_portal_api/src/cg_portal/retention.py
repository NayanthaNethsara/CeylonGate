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
    ImpactCounter,
    StaffNotification,
    utcnow,
)
from cg_portal.policies import read_value

_COMPLETED_STATES = {
    "group_permit": "completed",
    "refund": "approved",
    "park_closure": "resolved",
    "train_cancelled": "resolved",
}


async def _increment_counters(session: AsyncSession, deltas: dict[str, int]) -> None:
    non_zero = {key: value for key, value in deltas.items() if value > 0}
    if not non_zero:
        return
    existing = {
        row.key: row
        for row in await session.scalars(
            select(ImpactCounter).where(ImpactCounter.key.in_(list(non_zero)))
        )
    }
    for key, delta in non_zero.items():
        row = existing.get(key)
        if row is None:
            session.add(ImpactCounter(key=key, count=delta))
        else:
            row.count += delta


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
    stale_sessions = list(
        await session.execute(
            select(CitizenSession.id, CitizenSession.language).where(
                CitizenSession.last_seen_at < chat_cutoff,
                CitizenSession.id.not_in(kept_by_request),
            )
        )
    )
    stale = [row_id for row_id, _ in stale_sessions]
    deltas: dict[str, int] = {}
    for _row_id, lang in stale_sessions:
        normalized = lang if lang in ("si", "ta", "en") else "en"
        deltas[f"session.lang.{normalized}"] = deltas.get(f"session.lang.{normalized}", 0) + 1

    counts = {"chats": len(stale)}
    if stale:
        stale_pending = list(
            await session.scalars(
                select(CitizenPendingAction.status).where(
                    CitizenPendingAction.session_id.in_(stale)
                )
            )
        )
        deltas["pending.offered"] = len(stale_pending)
        deltas["pending.confirmed"] = sum(1 for status in stale_pending if status == "confirmed")
        await session.execute(delete(CitizenMessage).where(CitizenMessage.session_id.in_(stale)))
        await session.execute(
            delete(CitizenPendingAction).where(CitizenPendingAction.session_id.in_(stale))
        )
        await session.execute(delete(CitizenSession).where(CitizenSession.id.in_(stale)))

    expiring_tasks = list(
        await session.execute(
            select(
                CitizenTask.kind,
                CitizenTask.state,
                CitizenTask.waiting_on,
                CitizenTask.detail,
            ).where(CitizenTask.closed_at.is_not(None), CitizenTask.closed_at < request_cutoff)
        )
    )
    for kind, state, waiting, detail in expiring_tasks:
        if _COMPLETED_STATES.get(kind) == state:
            key = f"task.completed.{kind}"
            deltas[key] = deltas.get(key, 0) + 1
        if isinstance(detail, dict) and detail.get("reminded_at"):
            deltas["reminded.sent"] = deltas.get("reminded.sent", 0) + 1
            if waiting != "citizen" and state != "expired":
                deltas["reminded.answered"] = deltas.get("reminded.answered", 0) + 1

    await _increment_counters(session, deltas)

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
