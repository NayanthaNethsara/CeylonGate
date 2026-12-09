"""Aggregated public and auditor impact metrics with small-count suppression.

Every count below `MIN_PUBLIC_COUNT` (5) is suppressed as `None` so neither the public
`/impact` page nor `/auditor/impact` leaks small cohorts. Secondary suppression hides a
second cell whenever hiding only one cell would allow recovery by subtraction from a visible total.
"""

from datetime import UTC, datetime
from statistics import median
from typing import Any

from cg_common.errors import CGError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.clients import gateway
from cg_portal.models import (
    CitizenPendingAction,
    CitizenSession,
    CitizenTask,
    ImpactCounter,
    utcnow,
)

MIN_PUBLIC_COUNT = 5

# Openly stated assumptions for office trips avoided per finished online request.
VISIT_ASSUMPTIONS: tuple[tuple[str, str, int, str], ...] = (
    (
        "group_permit",
        "Group safari requests",
        2,
        "Application submission and permit collection at the park office",
    ),
    (
        "refund",
        "Closure refunds",
        2,
        "Refund application and follow-up visit at the wildlife office",
    ),
    (
        "park_closure",
        "Park closure reschedules & refunds",
        1,
        "In-person visit to reschedule or request a refund after a block closure",
    ),
    (
        "train_cancelled",
        "Cancelled train settlements",
        1,
        "Station counter visit to cancel or change a cancelled train booking",
    ),
    (
        "rebook",
        "Direct train rebookings",
        1,
        "Station counter visit to change a train departure",
    ),
    (
        "reschedule",
        "Direct safari reschedules",
        1,
        "Park office visit to move a safari permit slot",
    ),
)


def suppress(count: int) -> int | None:
    return count if count >= MIN_PUBLIC_COUNT else None


def _suppress_group(counts: dict[str, int], total_visible: bool) -> dict[str, int | None]:
    """Apply primary `< 5` suppression and secondary suppression to prevent differencing."""
    out = {key: suppress(value) for key, value in counts.items()}
    if not total_visible:
        return out
    hidden = [key for key, value in out.items() if value is None]
    if len(hidden) == 1:
        visible = [(value, key) for key, value in out.items() if value is not None]
        if visible:
            _, smallest_key = min(visible)
            out[smallest_key] = None
    return out


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _ratio(numerator: int, denominator: int) -> float | None:
    if numerator < MIN_PUBLIC_COUNT or denominator < MIN_PUBLIC_COUNT:
        return None
    return round(numerator / denominator, 4)


async def _gateway_booking_changes() -> dict[str, int]:
    try:
        data = await gateway("GET", "/internal/impact")
    except (CGError, Exception):
        return {"rebooks": 0, "reschedules": 0}
    if not isinstance(data, dict):
        return {"rebooks": 0, "reschedules": 0}
    return {
        "rebooks": int(data.get("rebooks", 0) or 0),
        "reschedules": int(data.get("reschedules", 0) or 0),
    }


async def compute_impact(session: AsyncSession) -> dict[str, Any]:
    """Compute platform-wide impact totals with SQL aggregation and privacy suppression."""
    archived = {row.key: row.count for row in await session.scalars(select(ImpactCounter))}

    task_counts: dict[tuple[str, str], int] = {}
    for kind, state, count in (
        await session.execute(
            select(CitizenTask.kind, CitizenTask.state, func.count()).group_by(
                CitizenTask.kind, CitizenTask.state
            )
        )
    ).all():
        task_counts[(str(kind), str(state))] = int(count)

    duration_rows = (
        await session.execute(
            select(CitizenTask.kind, CitizenTask.created_at, CitizenTask.closed_at).where(
                CitizenTask.closed_at.is_not(None), CitizenTask.state != "expired"
            )
        )
    ).all()
    reminder_rows = (
        await session.execute(
            select(CitizenTask.state, CitizenTask.waiting_on, CitizenTask.detail).where(
                CitizenTask.detail.is_not(None)
            )
        )
    ).all()

    pending_counts: dict[str, int] = {}
    for status, count in (
        await session.execute(
            select(CitizenPendingAction.status, func.count()).group_by(CitizenPendingAction.status)
        )
    ).all():
        pending_counts[str(status)] = int(count)

    lang_rows = (
        await session.execute(
            select(CitizenSession.language, func.count()).group_by(CitizenSession.language)
        )
    ).all()

    gw_changes = await _gateway_booking_changes()

    completed_by_kind: dict[str, int] = {
        "group_permit": task_counts.get(("group_permit", "completed"), 0)
        + archived.get("task.completed.group_permit", 0),
        "refund": task_counts.get(("refund", "approved"), 0)
        + archived.get("task.completed.refund", 0),
        "park_closure": task_counts.get(("park_closure", "resolved"), 0)
        + archived.get("task.completed.park_closure", 0),
        "train_cancelled": task_counts.get(("train_cancelled", "resolved"), 0)
        + archived.get("task.completed.train_cancelled", 0),
    }
    # Subtract closure/cancellation settlements already counted above to avoid double-counting.
    completed_by_kind["rebook"] = max(
        0, gw_changes["rebooks"] - completed_by_kind["train_cancelled"]
    )
    completed_by_kind["reschedule"] = max(
        0, gw_changes["reschedules"] - completed_by_kind["park_closure"]
    )

    trips_by_kind = {
        kind: completed_by_kind.get(kind, 0) * visits for kind, _, visits, _ in VISIT_ASSUMPTIONS
    }
    raw_total_completed = sum(completed_by_kind.get(kind, 0) for kind, _, _, _ in VISIT_ASSUMPTIONS)
    raw_total_trips = sum(trips_by_kind.values())

    visible_completed = _suppress_group(
        {kind: completed_by_kind.get(kind, 0) for kind, _, _, _ in VISIT_ASSUMPTIONS},
        raw_total_completed >= MIN_PUBLIC_COUNT,
    )
    visible_trips = _suppress_group(trips_by_kind, raw_total_trips >= MIN_PUBLIC_COUNT)

    by_kind_rows = []
    for kind, label, visits, assumption in VISIT_ASSUMPTIONS:
        completed_val = visible_completed[kind]
        trips_val = visible_trips[kind] if completed_val is not None else None
        by_kind_rows.append(
            {
                "kind": kind,
                "label": label,
                "visits_per_request": visits,
                "assumption": assumption,
                "completed": completed_val,
                "trips_avoided": trips_val,
            }
        )

    durations_by_kind: dict[str, list[float]] = {}
    for kind, created_at, closed_at in duration_rows:
        minutes = (_aware(closed_at) - _aware(created_at)).total_seconds() / 60.0
        durations_by_kind.setdefault(str(kind), []).append(max(0.0, minutes))

    time_to_decision = []
    for kind, label, _visits, _assumption in VISIT_ASSUMPTIONS:
        if kind not in durations_by_kind and kind not in {
            "group_permit",
            "refund",
            "park_closure",
            "train_cancelled",
        }:
            continue
        samples = durations_by_kind.get(kind, [])
        time_to_decision.append(
            {
                "kind": kind,
                "label": label,
                "count": suppress(len(samples)),
                "median_minutes": round(median(samples), 1)
                if len(samples) >= MIN_PUBLIC_COUNT
                else None,
            }
        )

    offered = sum(pending_counts.values()) + archived.get("pending.offered", 0)
    confirmed = pending_counts.get("confirmed", 0) + archived.get("pending.confirmed", 0)

    lang_counts = {
        "si": archived.get("session.lang.si", 0),
        "ta": archived.get("session.lang.ta", 0),
        "en": archived.get("session.lang.en", 0),
    }
    for lang, count in lang_rows:
        key = str(lang) if lang in lang_counts else "en"
        lang_counts[key] += int(count)
    total_chats = sum(lang_counts.values())
    si_ta_chats = lang_counts["si"] + lang_counts["ta"]

    reminded = [
        (state, waiting)
        for state, waiting, detail in reminder_rows
        if isinstance(detail, dict) and detail.get("reminded_at")
    ]
    reminders_sent = len(reminded) + archived.get("reminded.sent", 0)
    reminders_answered = sum(
        1 for state, waiting in reminded if waiting != "citizen" and state != "expired"
    ) + archived.get("reminded.answered", 0)

    return {
        "min_count": MIN_PUBLIC_COUNT,
        "generated_at": utcnow().isoformat(),
        "office_trips_avoided": {
            "total": suppress(raw_total_trips),
            "requests_completed": suppress(raw_total_completed),
            "by_kind": by_kind_rows,
        },
        "time_to_decision": time_to_decision,
        "one_tap": {
            "confirmed": suppress(confirmed),
            "offered": suppress(offered),
            "rate": _ratio(confirmed, offered),
        },
        "languages": {
            "total_chats": suppress(total_chats),
            "sinhala_tamil_chats": suppress(si_ta_chats),
            "sinhala_tamil_share": _ratio(si_ta_chats, total_chats),
            "by_language": _suppress_group(lang_counts, total_chats >= MIN_PUBLIC_COUNT),
        },
        "reminders": {
            "sent": suppress(reminders_sent),
            "answered": suppress(reminders_answered),
            "rate": _ratio(reminders_answered, reminders_sent),
        },
    }
