"""Aggregated public and auditor impact metrics with small-count suppression.

Every count below `MIN_PUBLIC_COUNT` (5) is suppressed as `None` so neither the public
`/impact` page nor `/auditor/impact` leaks small cohorts.
"""

from datetime import UTC, datetime
from statistics import median
from typing import Any

from cg_common.errors import CGError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.clients import gateway
from cg_portal.models import CitizenPendingAction, CitizenSession, CitizenTask, utcnow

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

_DISRUPTION_SETTLED = {"park_closure", "train_cancelled"}


def suppress(count: int) -> int | None:
    return count if count >= MIN_PUBLIC_COUNT else None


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
    """Compute platform-wide impact totals with privacy suppression for counts under 5."""
    tasks = list(await session.scalars(select(CitizenTask)))
    pending_actions = list(await session.scalars(select(CitizenPendingAction)))
    sessions = list(await session.scalars(select(CitizenSession)))
    gw_changes = await _gateway_booking_changes()

    completed_by_kind: dict[str, int] = {
        "group_permit": sum(
            1 for task in tasks if task.kind == "group_permit" and task.state == "completed"
        ),
        "refund": sum(1 for task in tasks if task.kind == "refund" and task.state == "approved"),
        "park_closure": sum(
            1 for task in tasks if task.kind == "park_closure" and task.state == "resolved"
        ),
        "train_cancelled": sum(
            1 for task in tasks if task.kind == "train_cancelled" and task.state == "resolved"
        ),
    }
    # Subtract closure/cancellation settlements already counted above to avoid double-counting.
    completed_by_kind["rebook"] = max(
        0, gw_changes["rebooks"] - completed_by_kind["train_cancelled"]
    )
    completed_by_kind["reschedule"] = max(
        0, gw_changes["reschedules"] - completed_by_kind["park_closure"]
    )

    by_kind_rows = []
    raw_total_completed = 0
    raw_total_trips = 0
    for kind, label, visits, assumption in VISIT_ASSUMPTIONS:
        count = completed_by_kind.get(kind, 0)
        trips = count * visits
        raw_total_completed += count
        raw_total_trips += trips
        by_kind_rows.append(
            {
                "kind": kind,
                "label": label,
                "visits_per_request": visits,
                "assumption": assumption,
                "completed": suppress(count),
                "trips_avoided": suppress(trips),
            }
        )

    durations_by_kind: dict[str, list[float]] = {}
    for task in tasks:
        if task.closed_at is None or task.state == "expired":
            continue
        minutes = (_aware(task.closed_at) - _aware(task.created_at)).total_seconds() / 60.0
        durations_by_kind.setdefault(task.kind, []).append(max(0.0, minutes))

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

    offered = len(pending_actions)
    confirmed = sum(1 for action in pending_actions if action.status == "confirmed")

    lang_counts = {"si": 0, "ta": 0, "en": 0}
    for chat in sessions:
        lang = chat.language if chat.language in lang_counts else "en"
        lang_counts[lang] += 1
    total_chats = sum(lang_counts.values())
    si_ta_chats = lang_counts["si"] + lang_counts["ta"]

    reminded_tasks = [task for task in tasks if (task.detail or {}).get("reminded_at")]
    reminders_sent = len(reminded_tasks)
    reminders_answered = sum(
        1 for task in reminded_tasks if task.waiting_on != "citizen" and task.state != "expired"
    )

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
            "by_language": {lang: suppress(count) for lang, count in lang_counts.items()},
        },
        "reminders": {
            "sent": suppress(reminders_sent),
            "answered": suppress(reminders_answered),
            "rate": _ratio(reminders_answered, reminders_sent),
        },
    }
